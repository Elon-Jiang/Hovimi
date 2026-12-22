"""Optional local Home Butler collector. No outgoing calls, no HTTP read API."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import stat
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from feedback_fields import valid_email, valid_message

NAMES = (
    "install_ok",
    "install_fail",
    "first_demo",
    "ha_ready",
    "ha_existing",
    "ha_failed",
    "query",
    "action",
    "feedback_open",
)
CATEGORIES = ("install", "ha", "usage", "idea", "other")
MAX_EVENTS, MAX_KEYS, MAX_FEEDBACK = 100000, 50000, 5000
LIMIT = 32768


class Rejected(Exception):
    def __init__(self, status=400):
        self.status = status


def require(condition, code=400):
    if not condition:
        raise Rejected(code)


def today():
    return dt.datetime.now(dt.timezone.utc).date()


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def fields(value, names):
    require(type(value) is dict and set(value) == set(names.split()))


def validate(item, now):
    require(type(item) is dict)
    kind = item.get("kind")
    key = item.get("key")
    require(type(key) is str and re.fullmatch("[a-f0-9]{64}", key))
    if kind == "usage":
        fields(item, "kind key events")
        events = item["events"]
        require(type(events) is list and 1 <= len(events) <= 100)
        for event in events:
            fields(event, "id name day ms")
            require(
                type(event["id"]) is str and re.fullmatch("[a-f0-9]{32}", event["id"])
            )
            require(event["name"] in NAMES)
            require(type(event["ms"]) is int and 0 <= event["ms"] <= 86400000)
            day = event["day"]
            require(
                type(day) is str and re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", day)
            )
            try:
                age = (now - dt.date.fromisoformat(day)).days
            except ValueError:
                raise Rejected() from None
            require(0 <= age < 30)
    elif kind == "feedback":
        fields(item, "kind key category message contact followup")
        msg, email, followup = item["message"], item["contact"], item["followup"]
        require(item["category"] in CATEGORIES)
        require(valid_message(msg))
        require(type(followup) is bool and type(email) is str)
        require(valid_email(email) if followup else email == "")
    else:
        fields(item, "kind key")
        require(kind == "delete")
    return hashlib.sha256(key.encode("ascii")).hexdigest()


def connect(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / "collector.sqlite3"
    for p, check in [(folder, stat.S_ISDIR), (path, stat.S_ISREG)]:
        if p == path and not p.exists() and not p.is_symlink():
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        st = p.lstat()
        if (
            not check(st.st_mode)
            or st.st_uid != os.getuid()
            or st.st_mode & 0o077
            or (p == path and st.st_nlink != 1)
        ):
            raise ValueError(
                "Use a private user-owned directory (0700) and database (0600)"
            )
    db = sqlite3.connect(str(path))
    db.executescript("""
      PRAGMA secure_delete=ON;
      PRAGMA temp_store=MEMORY;
      CREATE TABLE IF NOT EXISTS usage(
        k TEXT, eid TEXT, name TEXT, day TEXT, ms INTEGER,
        PRIMARY KEY(k,eid)) WITHOUT ROWID;
      CREATE TABLE IF NOT EXISTS feedback(
        id INTEGER PRIMARY KEY AUTOINCREMENT, k TEXT UNIQUE, category TEXT,
        message TEXT, contact TEXT, followup INTEGER, state TEXT DEFAULT 'open',
        created_day TEXT);
      CREATE TABLE IF NOT EXISTS deleted(k TEXT PRIMARY KEY) WITHOUT ROWID;
    """)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if "created_day" not in {
            r[1] for r in db.execute("PRAGMA table_info(feedback)")
        }:
            # Older rows have no observable creation day; do not invent a date.
            db.execute("ALTER TABLE feedback ADD COLUMN created_day TEXT")
            db.execute("UPDATE feedback SET contact='' WHERE state='closed'")
    return db


def accept(db, item, now=None):
    now = now or today()
    k = validate(item, now)
    kind = item["kind"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM deleted WHERE k=?", (k,)).fetchone():
            # Acknowledge stale retries without resurrecting data.
            return
        previous = db.execute(
            "SELECT category,message,contact,followup,state FROM feedback WHERE k=?",
            (k,),
        ).fetchone()
        has_usage = bool(db.execute("SELECT 1 FROM usage WHERE k=?", (k,)).fetchone())
        if not previous and not has_usage:
            # Never let a flood of unknown deletes block erasure of existing data.
            # Count the lifetime of each key once, whether active or tombstoned.
            total = db.execute("""SELECT (SELECT count(DISTINCT k) FROM usage)
                        + (SELECT count(*) FROM feedback)
                        + (SELECT count(*) FROM deleted)""").fetchone()[0]
            require(total < MAX_KEYS, 507)
        if kind == "delete":
            db.execute("DELETE FROM usage WHERE k=?", (k,))
            db.execute("DELETE FROM feedback WHERE k=?", (k,))
            db.execute("INSERT INTO deleted VALUES(?)", (k,))
            return
        if kind == "feedback":
            require(not has_usage, 409)
            row = tuple(item[n] for n in ("category", "message", "contact", "followup"))
            if previous:
                if previous[4] == "closed":
                    # A retry cannot re-open a case or put its contact back.
                    row = row[:2] + ("", row[3])
                require(previous[:4] == row, 409)
                return
            require(
                db.execute("SELECT count(*) FROM feedback").fetchone()[0]
                < MAX_FEEDBACK,
                507,
            )
            db.execute(
                "INSERT INTO feedback(k,category,message,contact,followup,created_day) VALUES(?,?,?,?,?,?)",
                (k,) + row + (now.isoformat(),),
            )
        else:
            require(not previous, 409)
            added = 0
            for e in item["events"]:
                identity = (k, e["id"])
                row = (e["name"], e["day"], e["ms"])
                old = db.execute(
                    "SELECT name,day,ms FROM usage WHERE k=? AND eid=?", identity
                ).fetchone()
                if old:
                    require(row == old, 409)
                else:
                    db.execute("INSERT INTO usage VALUES(?,?,?,?,?)", identity + row)
                    added += 1
            if added:
                require(
                    db.execute("SELECT count(*) FROM usage").fetchone()[0]
                    <= MAX_EVENTS,
                    507,
                )


def report(db, now=None):
    """Count mature UTC cohorts only. Demo and HA events do not count as activity."""
    now = now or today()
    counts = {k: 0 for k in NAMES}
    times = {k: [] for k in ("first_demo", "ha_ready", "ha_existing", "ha_failed")}
    installs, active, seen = {}, {}, set()
    for key, name, day, ms in db.execute("SELECT k,name,day,ms FROM usage"):
        counts[name] += 1
        if name in times:
            times[name].append(ms)
        if name in ("install_ok", "install_fail"):
            seen.add(key)
        if name == "install_ok":
            installs[key] = min(installs.get(key, day), day)
        if name in ("query", "action"):
            active.setdefault(key, set()).add(day)
    days = {
        k: {d for d in active.get(k, ()) if d >= start} for k, start in installs.items()
    }
    durations = {}
    for k, vs in times.items():
        vs.sort()
        n = len(vs)
        durations[k] = dict(
            n=n,
            median=(vs[(n - 1) // 2] + vs[n // 2]) / 2 if n else None,
            p95=vs[(95 * n + 99) // 100 - 1] if n else None,
        )
    retention = {}
    for offset in (1, 7):
        denominator = numerator = 0
        for key, day in installs.items():
            due = dt.date.fromisoformat(day) + dt.timedelta(days=offset)
            if due < now:
                denominator += 1
                numerator += int(due.isoformat() in days[key])
        retention["D" + str(offset)] = dict(
            eligible=denominator,
            retained=numerator,
            rate=numerator / denominator if denominator else None,
        )
    cats = dict.fromkeys(CATEGORIES, 0)
    pending = 0
    for category, followup, state in db.execute(
        "SELECT category,followup,state FROM feedback"
    ):
        cats[category] += 1
        pending += int(followup and state == "open")
    return dict(
        as_of_utc=now.isoformat(),
        install_instances=len(seen),
        successful_instances=len(installs),
        install_attempts=counts["install_ok"] + counts["install_fail"],
        events=counts,
        durations_ms=durations,
        activated_instances=sum(bool(s) for s in days.values()),
        active_instance_days=sum(map(len, days.values())),
        retention=retention,
        feedback_categories=cats,
        pending_followup=pending,
    )


def feedback(db, pending=False):
    columns = "id category message contact followup state created_day".split()
    clause = (
        " WHERE followup=1 AND state='open' AND contact<>'' ORDER BY created_day, id"
        if pending
        else " ORDER BY id DESC"
    )
    return [
        dict(zip(columns, row))
        for row in db.execute(
            "SELECT id,category,message,contact,followup,state,created_day FROM feedback"
            + clause
        )
    ]


def mark(db, number, command):
    with db:
        if command == "followup":
            cur = db.execute(
                "UPDATE feedback SET state='followed_up' WHERE id=? AND followup=1 AND state='open'",
                (number,),
            )
        else:
            require(command == "close")
            cur = db.execute(
                "UPDATE feedback SET state='closed',contact='' WHERE id=?", (number,)
            )
        return {"ok": cur.rowcount == 1}


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, *args, **kwargs):
        self.reply(code)

    def reply(self, code):
        body = b'{"ok":true}' if code == 200 else b'{"ok":false}'
        self.close_connection = True
        self.send_response_only(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            require(self.path == "/v1/events", 404)
            require(
                "Transfer-Encoding" not in self.headers
                and "Content-Encoding" not in self.headers
            )
            types = self.headers.get_all("Content-Type", [])
            require(
                len(types) == 1
                and types[0].lower()
                in ("application/json", "application/json; charset=utf-8"),
                415,
            )
            sizes = self.headers.get_all("Content-Length", [])
            require(len(sizes) == 1 and re.fullmatch("[0-9]{1,8}", sizes[0]))
            size = int(sizes[0])
            require(0 < size <= LIMIT, 413)
            raw = self.rfile.read(size)
            require(len(raw) == size)
            accept(
                self.server.db,
                json.loads(raw.decode("utf-8"), object_pairs_hook=unique),
            )
            status = 200
        except Rejected as exc:
            status = exc.status
        except (ValueError, RecursionError, UnicodeError):
            status = 400
        except sqlite3.Error:
            status = 503
        self.reply(status)


class LocalServer(HTTPServer):
    def __init__(self, db, port=8765):
        self.db = db
        super().__init__(("127.0.0.1", port), Receiver)

    def server_bind(self):
        # HTTPServer normally resolves a hostname at bind time.
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()
        self.server_name, self.server_port = self.server_address

    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(4)
        return sock, addr

    def handle_error(self, request, client_address):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, default=Path.home() / ".home-butler-collector"
    )
    parser.add_argument(
        "command",
        choices=["serve", "report", "feedback", "pending", "followup", "close"],
    )
    parser.add_argument("id", nargs="?", type=int)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if (args.command in ("followup", "close")) != (args.id is not None):
        parser.error("provide one local feedback ID for followup or close")
    if not 0 <= args.port <= 65535:
        parser.error("invalid port")
    if args.id is not None and not 1 <= args.id < 2**63:
        parser.error("invalid feedback ID")
    db = connect(args.data_dir)
    try:
        if args.command == "serve":
            with LocalServer(db, args.port) as server:
                print(json.dumps({"listening": server.server_address}), flush=True)
                server.serve_forever()
            return
        if args.command == "report":
            db.execute("BEGIN")
            out = report(db)
        elif args.command in ("feedback", "pending"):
            out = feedback(db, args.command == "pending")
        else:
            out = mark(db, args.id, args.command)
        print(json.dumps(out, ensure_ascii=False))
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
