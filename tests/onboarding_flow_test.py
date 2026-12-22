"""No real home, credentials or Docker. Only temporary HOME and optional loopback."""

import datetime as dt
import json
import os
import pty
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "onboarding"))
import client
import start

ROOT = Path(__file__).resolve().parents[1]


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.home = base / "体验 用户"
        self.home.mkdir()
        self.env = dict(HOME=str(self.home), PATH=os.environ["PATH"], PYTHONUTF8="1")
        self.base = base
        self.hb = ROOT / "onboarding/hb"
        self.server = ROOT / "onboarding/collector.py"
        self.db = self.base / "server"
        self.state = self.home / ".home-butler-preview" / "setup.json"
        local = patch.object(client, "HOME", self.state.parent)
        local.start()
        self.addCleanup(local.stop)

    def cli(self, *args, ok=True, text=None, answers=None):
        if answers is None:
            p = subprocess.run(
                ["sh", str(self.hb), *args],
                text=True,
                input=text or "",
                env=self.env,
                capture_output=True,
                timeout=10,
            )
            result = p.stdout
        else:
            master, slave = pty.openpty()
            try:
                with subprocess.Popen(
                    ["sh", str(self.hb), *args],
                    stdin=slave,
                    stderr=slave,
                    stdout=subprocess.PIPE,
                    env=self.env,
                    text=True,
                ) as p:
                    os.write(master, ("\n".join(answers) + "\n").encode())
                    result = p.communicate(timeout=10)[0]
            finally:
                os.close(master)
                os.close(slave)
        self.assertEqual(p.returncode == 0, ok, result)
        return [json.loads(line) for line in result.splitlines()]

    def dbcmd(self, *args):
        return json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    str(self.server),
                    "--data-dir",
                    str(self.db),
                    *args,
                ],
                env=self.env,
            )
        )

    def test_no_consent_no_tracking(self):
        first, last = self.cli("init", "--ha", "skip")
        self.assertEqual(first["lights_on"], ["书房"])
        self.assertFalse(last["sharing"])
        self.assertEqual(self.cli("init", "--ha", "skip")[-1]["status"], "unchanged")
        self.cli("list")
        self.cli("read", '{"device":"missing"}', ok=False)
        self.assertEqual(set(json.loads(self.state.read_text())), {"demo_ms"})
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.cli("init", "--ha", "install", ok=False)[0]["ok"], False)
        self.assertFalse(self.cli("feedback", "http://127.0.0.1:1", ok=False)[0]["ok"])
        self.cli("uninstall")
        self.assertFalse((self.home / ".home-butler/hb").exists())

    def test_withdraw_offline_retry_and_consent_switch(self):
        client.enable("http://127.0.0.1:1")
        with client.edit() as s:
            client.record(s, "first_demo", 150)
            s["ha"] = dict(generation=start.generation(s), stage="waiting")
            s["receipts"] = {"other": {"url": "http://127.0.0.1:1", "key": "a" * 64}}
        with patch.object(client, "post", return_value=False):
            pending = client.stop()
            self.assertEqual(len(pending), 1)
            self.assertEqual(client.stop(), pending)
        with patch.object(client, "post", return_value=True):
            self.assertFalse(client.stop())
        client.enable("http://127.0.0.1:2")
        with client.edit() as s:
            start.finish_ha(s, "ready", 12)
            self.assertFalse(s["share"]["queue"])
            self.assertIn("other", s["receipts"])

    def test_input_and_queue(self):
        for url in (
            "http://example.org",
            "http://127.0.0.1@domain.test",
            "https://remote.test/query?param=abc",
        ):
            with self.assertRaises(ValueError):
                client.enable(url)
        client.enable("http://127.0.0.1:1")
        with client.edit() as s:
            client.record(s, "query")
            self.assertFalse(client.record(s, "query"))
            with self.assertRaises(ValueError):
                client.record(s, "unknown")
            with patch.object(
                client, "today", return_value=client.today() + dt.timedelta(days=1)
            ):
                self.assertTrue(client.record(s, "query"))
            for _ in range(130):
                client.record(s, "ha_failed")
            self.assertEqual(len(s["share"]["queue"]), 100)
        with patch.object(client, "post", return_value=False):
            self.assertFalse(client.sync())
        with patch.object(client, "post", return_value=True):
            self.assertTrue(client.sync())

    def test_brand_selection(self):
        result = self.cli("init", "--ha", "skip")[-1]
        self.assertIn("xiaomi", result["pairing"]["choices"])
        step = self.cli("bind", "xiaomi")[0]["pairing"]
        self.assertFalse(step["bound"])
        self.assertTrue(step["action_url"].startswith("https://my.home-assistant.io/"))
        self.assertEqual(self.cli("status")[0]["pairing"], step)
        self.cli("bind", "xiaomi", "--open", ok=False)
        self.assertNotIn("action_url", self.cli("bind", "demo")[0]["pairing"])

    def test_first_prompt(self):
        result = self.cli("init", answers=["", "1"])
        self.assertEqual(result[-1]["pairing"]["brand"], "xiaomi")
        self.assertFalse(result[-1]["physical"])

    def test_install_failure(self):
        client.enable("http://127.0.0.1:1")
        bad = self.home / ".home-butler"
        bad.mkdir(mode=0o700)
        (bad / "unrelated").write_text("leave")
        self.cli("init", "--ha", "skip", ok=False)
        self.assertEqual((bad / "unrelated").read_text(), "leave")
        self.assertEqual(
            [i["name"] for i in json.loads(self.state.read_text())["share"]["queue"]],
            ["first_demo", "install_fail"],
        )

    def test_slow_ha_returns_before_ready(self):
        # Use the real process launcher but replace only the Docker boundary in a temp copy.
        app = self.base / "app"
        shutil.copytree(
            ROOT / "onboarding",
            app / "onboarding",
            ignore=shutil.ignore_patterns("__pycache__", "*.sqlite3"),
        )
        shutil.copytree(
            ROOT / "skills/home-butler",
            app / "skills/home-butler",
            ignore=shutil.ignore_patterns(".ruff_cache"),
        )
        self.hb = app / "onboarding/hb"
        (self.hb.parent / "ha.py").write_text("""import time
from pathlib import Path
def prepare(mode, emit):
    assert mode=='install'
    emit('pulling')
    for _ in range(200):
        if (Path.home()/'finish').exists(): return 'ready'
        time.sleep(.05)
    return 'timeout'
""")
        try:
            first, last = self.cli("init", "--ha", "install", answers=["1"])
            self.assertLess(first["demo_ms"], 5000)
            self.assertTrue(last["core_installed"])
            self.assertIn(last["ha"], start.BUSY)
            self.assertTrue(self.cli("list")[0]["ok"])
            self.assertEqual(
                self.cli("ha", "existing")[0]["ha_request"],
                "busy_retry_after_completion",
            )
            self.assertEqual(self.cli("status")[0]["ha"], "pulling")
            self.assertNotIn("action_url", self.cli("bind", "xiaomi")[0]["pairing"])
        finally:
            (self.home / "finish").touch()
        for _ in range(20):
            status = self.cli("status")[0]
            if status["ha"] == "ready":
                break
            time.sleep(0.05)
        self.assertEqual(status["ha"], "ready")
        self.assertIn("domain=xiaomi_home", status["pairing"]["action_url"])
        self.assertFalse(status["physical"])

    def test_consent_mcp_feedback_delete(self):
        with subprocess.Popen(
            [
                sys.executable,
                "-B",
                str(self.server),
                "--data-dir",
                str(self.db),
                "serve",
                "--port",
                "0",
            ],
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as proc:
            try:
                address = proc.stdout.readline()
                if not address:
                    reason = proc.stderr.read()
                    if "Operation not permitted" in reason:
                        self.skipTest("loopback unavailable")
                    self.fail(reason)
                url = "http://127.0.0.1:" + str(json.loads(address)["listening"][1])
                self.cli("init", "--ha", "skip", "--share", url, answers=["YES"])
                self.cli("init", "--ha", "skip")
                self.cli("doctor")
                self.cli("read", '{"device":"demo.missing"}', ok=False)
                self.cli("stats", "sync")
                report = self.dbcmd("report")
                self.assertEqual(report["events"]["install_ok"], 1)
                self.assertEqual(report["events"]["first_demo"], 1)
                self.assertEqual(report["activated_instances"], 0)
                request = dict(
                    jsonrpc="2.0",
                    id=5,
                    method="tools/call",
                    params={"name": "hb_list", "arguments": {}},
                )
                self.assertFalse(
                    self.cli("mcp", text=json.dumps(request) + "\n")[0]["result"][
                        "isError"
                    ]
                )
                self.cli("list")
                self.cli("stats", "sync")
                self.assertEqual(self.dbcmd("report")["events"]["query"], 1)
                self.assertEqual(self.dbcmd("report")["activated_instances"], 1)
                cancelled = self.cli("feedback", answers=["idea", "取消这个", "", ""])[
                    0
                ]
                self.assertTrue(cancelled["cancelled"])
                self.assertEqual(self.dbcmd("feedback"), [])
                a = self.cli("feedback", answers=["idea", "示例反馈", "", "SEND"])[0]
                b = self.cli(
                    "feedback",
                    answers=["usage", "有个测试建议", "YES", "qa@example.test", "SEND"],
                )[0]
                self.assertTrue(a["sent"] and b["sent"])
                rows = self.dbcmd("pending")
                self.assertEqual([r["contact"] for r in rows], ["qa@example.test"])
                aggregate = json.dumps(self.dbcmd("report"), ensure_ascii=False)
                for private in (
                    "demo.study",
                    "qa@example.test",
                    "有个测试建议",
                    "书房",
                ):
                    self.assertNotIn(private, aggregate)
                    self.assertNotIn(private, self.state.read_text())
                self.dbcmd("followup", str(rows[0]["id"]))
                self.assertEqual(self.dbcmd("pending"), [])
                self.cli("stats", "off")
                self.assertEqual(self.dbcmd("report")["successful_instances"], 0)
                self.assertEqual(len(self.dbcmd("feedback")), 2)
                self.cli("withdraw", a["receipt"])
                self.cli("withdraw", b["receipt"])
                self.assertFalse(self.dbcmd("feedback"))
            finally:
                proc.terminate()
                proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
