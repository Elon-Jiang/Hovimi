"""Optional diagnostics. Never serialize agent arguments, devices or Core state."""

import datetime as dt
import fcntl
import http.client
import json
import os
import re
import secrets
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from feedback_fields import valid_email, valid_message

HOME = Path.home() / ".home-butler-preview"
EVENTS = {
    "install_ok",
    "install_fail",
    "first_demo",
    "ha_ready",
    "ha_existing",
    "ha_failed",
    "query",
    "action",
    "feedback_open",
}
LIMIT = 100


def today():
    return dt.datetime.now(dt.timezone.utc).date()


def origin(value):
    if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(?::[0-9]{1,5})?/?", value):
        raise ValueError("请填写完整的统计服务根地址，不要附加路径或凭据")
    u = urlsplit(value)
    if (
        not u.hostname
        or u.port == 0
        or (u.scheme != "https" and u.hostname != "127.0.0.1")
    ):
        raise ValueError("仅接受 HTTPS 或本地 http://127.0.0.1")
    return value.rstrip("/")


@contextmanager
def edit():
    """Lock only local reads/atomic updates, never hold this lock during I/O to servers."""
    if not HOME.is_absolute() or HOME.parent == Path("/"):
        raise ValueError("invalid_home")
    HOME.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(HOME, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("private_directory_required")
        fcntl.flock(fd, fcntl.LOCK_EX)
        path = HOME / "setup.json"
        old = b"{}"
        if path.exists() or path.is_symlink():
            s = path.lstat()
            if (
                not stat.S_ISREG(s.st_mode)
                or s.st_uid != os.getuid()
                or s.st_mode & 0o077
                or s.st_nlink != 1
            ):
                raise ValueError("unsafe_setup_file")
            old = path.read_bytes()
        data = json.loads(old)
        yield data
        out = json.dumps(data, sort_keys=True).encode()
        if out != old:
            with tempfile.NamedTemporaryFile(dir=HOME, delete=False) as f:
                tmp = f.name
                try:
                    f.write(out)
                    f.flush()
                    os.fsync(f.fileno())
                    os.replace(tmp, path)
                finally:
                    if os.path.exists(tmp):
                        os.unlink(tmp)
    finally:
        os.close(fd)


def post(url, payload):
    u = urlsplit(origin(url))
    cls = (
        http.client.HTTPSConnection
        if u.scheme == "https"
        else http.client.HTTPConnection
    )
    conn = cls(u.hostname, u.port, timeout=3)
    try:
        conn.request(
            "POST",
            "/v1/events",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )
        res = conn.getresponse()
        return res.status == 200 and json.loads(res.read(1024)).get("ok") is True
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def enable(url):
    url = origin(url)
    with edit() as s:
        if s.get("share"):
            if s["share"]["url"] != url:
                raise ValueError("先停止旧服务的统计，再更换地址")
            return
        s["share"] = dict(
            key=secrets.token_hex(32),
            generation=secrets.token_hex(8),
            url=url,
            queue=[],
            days={},
        )


def record(s, name, ms=0):
    share = s.get("share")
    if not share:
        return False
    if name not in EVENTS:
        raise ValueError("unsupported_event")
    day = today().isoformat()
    if name in ("query", "action", "feedback_open"):
        if share["days"].get(name) == day:
            return False
        share["days"][name] = day
    event = dict(
        id=secrets.token_hex(16), name=name, day=day, ms=max(0, min(int(ms), 86400000))
    )
    share["queue"] = (share["queue"] + [event])[-LIMIT:]
    return True


def sync():
    """Each attempt uses the same event ids. A failed send never rolls back a Core action."""
    with edit() as s:
        share = s.get("share")
        if not share:
            return True
        cutoff = (today() - dt.timedelta(days=29)).isoformat()
        batch = share["queue"] = [
            e for e in share["queue"] if cutoff <= e["day"] <= today().isoformat()
        ]
    if not batch:
        return True
    if not post(share["url"], dict(kind="usage", key=share["key"], events=batch)):
        return False
    ids = {e["id"] for e in batch}
    with edit() as s:
        now = s.get("share")
        if now and now["key"] == share["key"]:
            now["queue"] = [e for e in now["queue"] if e["id"] not in ids]
    return True


def submit(url, category, message, contact=""):
    if category not in ("install", "ha", "usage", "idea", "other"):
        raise ValueError("invalid_category")
    if not valid_message(message):
        raise ValueError("反馈需为 1 至 500 字")
    if contact and not valid_email(contact):
        raise ValueError("invalid_email")
    url = origin(url)
    ref, key = secrets.token_hex(6), secrets.token_hex(32)
    # Save the deletion receipt before dispatch, even if a timeout obscures delivery.
    with edit() as s:
        s.setdefault("receipts", {})[ref] = dict(key=key, url=url)
    ok = post(
        url,
        dict(
            kind="feedback",
            key=key,
            category=category,
            message=message,
            contact=contact,
            followup=bool(contact),
        ),
    )
    return ref, ok


def withdraw(ref):
    with edit() as s:
        receipt = s.get("receipts", {}).get(ref)
        if not receipt:
            raise ValueError("未找到本机撤回凭据")
        receipt["pending"] = True
    if not post(receipt["url"], dict(kind="delete", key=receipt["key"])):
        return ref
    with edit() as s:
        s["receipts"].pop(ref, None)
    return None


def stop():
    # Keep usage and individual feedback receipts separate, even after failed deletes.
    with edit() as s:
        share = s.pop("share", None)
        entries = s.setdefault("receipts", {})
        if share:
            entries[secrets.token_hex(6)] = dict(
                url=share["url"], key=share["key"], pending=True, kind="usage"
            )
        refs = [ref for ref, r in entries.items() if r.get("kind") == "usage"]
    return [ref for ref in refs if withdraw(ref)]
