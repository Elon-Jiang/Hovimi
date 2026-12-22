"""Run with python3 -B tests/onboarding_collector_test.py; uses only temporary synthetic data."""

import contextlib
import datetime as dt
import http.client
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "onboarding"))
import collector as c

ROOT = Path(__file__).resolve().parents[1]

DAY = dt.date(2026, 12, 22)
A, B, F = "1" * 64, "2" * 64, "3" * 64


def event(number, name="install_ok", age=10, ms=123):
    return dict(
        id="%032x" % number,
        name=name,
        day=(DAY - dt.timedelta(days=age)).isoformat(),
        ms=ms,
    )


def usage(*events, key=A):
    return dict(kind="usage", key=key, events=list(events))


def note(**kwargs):
    args = dict(
        kind="feedback",
        key=F,
        category="ha",
        message="Example",
        contact="",
        followup=False,
    )
    args.update(kwargs)
    return args


class TestCollector(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.folder = Path(home.name) / "data"
        self.db = c.connect(self.folder)
        self.addCleanup(self.db.close)

    def send(self, item):
        c.accept(self.db, item, DAY)

    def report(self):
        return c.report(self.db, DAY)

    def cli(self, *args):
        return json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    "-I",
                    str(ROOT / "onboarding/collector.py"),
                    "--data-dir",
                    str(self.folder),
                    *args,
                ],
                cwd=self.folder,
            )
        )

    def test_rates(self):
        batch = usage(
            event(1, "install_fail"),
            event(2),
            event(3, "install_ok", 9),
            event(4, "query", 9),
            event(5, "action", 9),
            event(6, "action", 3),
            event(7, "first_demo"),
            event(8, "ha_ready", 3, 300),
            event(9, "ha_ready", 3, 400),
            event(10, "ha_failed", 3, 999),
        )
        self.send(batch)
        self.send(batch)
        self.send(usage(event(2, age=7), event(7, "first_demo", 6), key=B))
        self.send(usage(event(1, "install_fail"), event(2, "query"), key="4" * 64))
        report = self.report()
        self.assertEqual(report["install_attempts"], 5)
        self.assertEqual(report["install_instances"], 3)
        self.assertEqual(report["successful_instances"], 2)
        self.assertEqual(report["active_instance_days"], 2)
        self.assertEqual(report["activated_instances"], 1)
        self.assertEqual(
            report["retention"]["D1"], dict(eligible=2, retained=1, rate=0.5)
        )
        self.assertEqual(
            report["retention"]["D7"], dict(eligible=1, retained=1, rate=1)
        )
        self.assertEqual(
            report["durations_ms"]["ha_ready"], dict(n=2, median=350, p95=400)
        )
        self.assertEqual(report["durations_ms"]["ha_failed"]["median"], 999)
        self.assertEqual(report["events"]["first_demo"], 2)
        self.assertNotIn(A, json.dumps(report))
        self.assertNotIn(
            A, (self.folder / "collector.sqlite3").read_bytes().decode("latin1")
        )
        self.assertEqual(
            (self.folder / "collector.sqlite3").stat().st_mode & 0o777, 0o600
        )

    def test_delete_retry_atomic(self):
        self.send(usage(event(2)))
        with self.assertRaises(c.Rejected):
            self.send(usage(event(1), event(2, "action")))
        self.assertEqual(self.report()["install_attempts"], 1)
        self.send(dict(kind="delete", key=A))
        self.send(dict(kind="delete", key=A))
        self.send(usage(event(2), event(3)))
        self.send(dict(kind="delete", key=F))
        self.send(note())
        self.assertEqual(c.feedback(self.db), [])
        self.assertEqual(self.report()["install_attempts"], 0)
        self.assertIsNone(self.report()["retention"]["D1"]["rate"])

    def test_feedback_local_only(self):
        msg = note(followup=True, contact="tester@example.org")
        self.send(msg)
        self.send(msg)
        data = self.cli("feedback")
        self.assertEqual(len(data), 1)
        self.assertNotIn("key", data[0])
        self.assertEqual(data[0]["created_day"], DAY.isoformat())
        self.assertEqual(self.cli("report")["pending_followup"], 1)
        self.assertNotIn("tester@", json.dumps(self.cli("report")))
        self.assertTrue(self.cli("followup", "1")["ok"])
        self.send(msg)
        self.assertEqual(self.report()["pending_followup"], 0)
        self.assertTrue(self.cli("close", "1")["ok"])
        self.send(msg)
        self.assertEqual(self.cli("feedback")[0]["state"], "closed")
        self.assertEqual(self.cli("feedback")[0]["contact"], "")
        self.assertEqual(self.cli("pending"), [])
        self.send(dict(kind="delete", key=F))
        self.send(msg)
        self.assertEqual(self.cli("feedback"), [])

    def test_pending_and_migration(self):
        self.db.executescript("""
            DROP TABLE feedback;
            CREATE TABLE feedback(
             id INTEGER PRIMARY KEY AUTOINCREMENT, k TEXT UNIQUE, category TEXT,
             message TEXT, contact TEXT, followup INTEGER, state TEXT DEFAULT 'open');
            INSERT INTO feedback VALUES(1,'first','ha','old','old@example.org',1,'open');
            INSERT INTO feedback VALUES(2,'second','idea','old','closed@example.org',1,'closed');
        """)
        initial = self.cli("feedback")
        self.assertEqual(initial[0]["contact"], "")
        self.assertIsNone(initial[1]["created_day"])
        self.send(note())  # no permission to follow up
        self.send(note(key=A, followup=True, contact="a@example.org"))
        c.accept(
            self.db,
            note(key=B, followup=True, contact="b@example.org"),
            DAY - dt.timedelta(days=1),
        )
        self.assertEqual([r["id"] for r in self.cli("pending")], [1, 5, 4])
        self.assertFalse(self.cli("followup", "3")["ok"])
        self.assertTrue(self.cli("followup", "5")["ok"])
        self.assertTrue(self.cli("close", "1")["ok"])
        self.assertEqual([r["id"] for r in self.cli("pending")], [4])
        self.assertEqual(self.report()["pending_followup"], 1)

    def test_malformed(self):
        for bad in [
            None,
            {},
            usage(),
            usage(*[event(1)] * 101),
            usage(event(1, age=-1)),
            usage(event(1, age=30)),
            usage(event(1, ms=True)),
            usage(event(1, ms=86400001)),
            usage(event(1, "other")),
            usage(dict(event(1), day="2026-02-30")),
            usage(dict(event(1), pii="test")),
            usage(dict(event(1), id="A" * 32)),
            dict(usage(event(1)), name="unused"),
            note(contact="a@a.org"),
            note(followup=True),
            note(message=" "),
            note(message="A" * 501),
            note(followup=0),
            note(followup=True, contact="me@no-dot"),
            note(message="\x00"),
            note(category="private"),
            note(key="A" * 64),
            dict(kind="delete", key=A, extra=False),
        ]:
            with self.subTest(bad=str(bad)[:35]), self.assertRaises(c.Rejected):
                self.send(bad)
        self.send(usage(event(1, age=29, ms=86400000)))
        with self.assertRaises(c.Rejected):
            self.send(note(key=A))
        self.send(note())
        with self.assertRaises(c.Rejected):
            self.send(usage(event(1), key=F))
        with self.assertRaises(c.Rejected):
            self.send(note(message="changed"))

    def test_limits(self):
        with patch.object(c, "MAX_EVENTS", 1), patch.object(c, "MAX_FEEDBACK", 1):
            self.send(usage(event(1)))
            self.send(usage(event(1)))
            with self.assertRaises(c.Rejected):
                self.send(usage(event(2)))
            self.send(note())
            with self.assertRaises(c.Rejected):
                self.send(note(key=B))
        self.assertEqual(self.report()["install_attempts"], 1)
        with patch.object(c, "MAX_KEYS", 2):
            with self.assertRaises(c.Rejected):
                self.send(dict(kind="delete", key=B))
            self.send(dict(kind="delete", key=A))
            self.send(dict(kind="delete", key=F))
            self.assertEqual(self.report()["install_attempts"], 0)
            self.assertEqual(c.feedback(self.db), [])

    def test_http_memory(self):
        # Exercise the same wire parser even when the OS sandbox denies bind().
        class InMemoryRequest:
            def __init__(self, msg):
                self.msg = msg
                self.output = io.BytesIO()

            def makefile(self, *args):
                return io.BytesIO(self.msg)

            def sendall(self, data):
                self.output.write(data)

        for data in (
            usage(event(1, age=0), event(2, "query", age=0)),
            note(),
            dict(kind="delete", key=F),
        ):
            packet = json.dumps(data).encode()
            sock = InMemoryRequest(
                b"POST /v1/events HTTP/1.1\r\nContent-Type: application/json\r\n"
                + b"Content-Length: %d\r\n\r\n" % len(packet)
                + packet
            )
            with patch.object(c, "today", return_value=DAY):
                c.Receiver(sock, ("127.0.0.1", 0), SimpleNamespace(db=self.db))
            headers, body = sock.output.getvalue().split(b"\r\n\r\n", 1)
            self.assertIn(b"200 OK", headers)
            self.assertEqual(body, b'{"ok":true}')
        self.assertEqual(self.report()["activated_instances"], 1)
        self.assertEqual(c.feedback(self.db), [])

    def test_http(self):
        try:
            endpoint = c.LocalServer(self.db, 0)
        except PermissionError:
            self.skipTest("Loopback bind denied. The in-memory HTTP test still runs.")
        with endpoint as server, contextlib.redirect_stderr(io.StringIO()) as log:
            self.assertEqual(server.server_address[0], "127.0.0.1")

            def request(body, code=200, path="/v1/events", mime="application/json"):
                conn = http.client.HTTPConnection(*server.server_address, timeout=3)
                try:
                    conn.request("POST", path, body, {"Content-Type": mime})
                    server.handle_request()
                    res = conn.getresponse()
                    self.assertEqual(res.status, code)
                    self.assertEqual(json.loads(res.read()), dict(ok=code == 200))
                finally:
                    conn.close()

            request(json.dumps(note()))
            request(json.dumps(note()))
            request("{}", 400)
            request('{"a":1,"a":2}', 400)
            request("{}", 415, mime="text/plain")
            request("{}", 404, path="/v1/events?key=" + A)
            request('{"message":' + "x" * (c.LIMIT + 1), 413)
            request(json.dumps(dict(kind="delete", key=F)))
            self.assertEqual(log.getvalue(), "")
            self.assertEqual(c.feedback(self.db), [])


if __name__ == "__main__":
    unittest.main()
