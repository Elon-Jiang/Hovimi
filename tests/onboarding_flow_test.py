"""No real home, credentials or Docker. Only temporary HOME and optional loopback."""

import datetime as dt
import json
import os
import pty
import shutil
import subprocess
import sys
import tempfile
import threading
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
                    # Drain prompts concurrently. macOS PTYs can block on a full
                    # output queue before the CLI has read its last answer.
                    def drain():
                        try:
                            while os.read(master, 4096):
                                pass
                        except OSError:
                            pass  # Linux: EIO once the last slave is closed.
                    reader = threading.Thread(target=drain, daemon=True)
                    reader.start()
                    try:
                        os.write(master, ("\n".join(answers) + "\n").encode())
                        result = p.communicate(timeout=10)[0]
                    except subprocess.TimeoutExpired:
                        p.kill()
                        p.communicate()
                        raise
                    finally:
                        os.close(slave)
                        slave = None
                        reader.join(timeout=1)
            finally:
                os.close(master)
                if slave is not None:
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
        self.assertIn("integrations", result["pairing"]["choices"])
        step = self.cli("bind", "美的")[0]["pairing"]
        self.assertFalse(step["bound"])
        self.assertEqual(step["action"], "choose_route")
        self.assertNotIn("action_url", step)
        self.assertEqual(self.cli("status")[0]["pairing"], step)
        self.cli("bind", "xiaomi", "--open", ok=False)
        self.assertNotIn("action_url", self.cli("bind", "demo")[0]["pairing"])

    def test_first_prompt(self):
        result = self.cli("init", answers=["", "海尔", "1"])
        self.assertEqual(result[-1]["pairing"]["brand"], "haier_home")
        self.assertEqual(result[-1]["guide"]["action"], "manual")
        self.assertFalse(result[-1]["physical"])

    def test_demo_isolated_from_imported_snapshots(self):
        info = self.cli("init", "--pa", "lingguang", "--brand", "demo")[-1]
        self.assertEqual(info["guide"]["command"], "sh onboarding/hb demo-list")
        self.cli("demo-list")
        path = self.home / ".home-butler/state.json"
        state = json.loads(path.read_text())
        state["snapshots"]["file.private"] = dict(
            observed_at=int(time.time()), room="私人房间", kind="switch", values=dict(power=True))
        path.write_text(json.dumps(state))
        self.assertEqual(len(self.cli("list")[0]["result"]["devices"]), 5)
        visible = self.cli("demo-list")[0]["result"]["devices"]
        self.assertEqual(len(visible), 4)
        self.assertTrue(all(d["source"] == "simulation" for d in visible))

    def test_demo_failure_does_not_lose_core_result(self):
        from threading import Event
        entered = Event()
        demo = Event()
        def installer(*args):
            if args == ("check",):
                return {}
            if args == ("demo",):
                self.assertTrue(entered.wait(3))
                demo.set()
                raise ValueError("test failure")
            entered.set()
            self.assertTrue(demo.wait(3))
            return dict(status="installed")
        client.enable("http://127.0.0.1:1")
        with patch.object(start, "installer", installer), patch.object(start, "show") as show, \
                patch.object(start, "flush_later"), patch.object(start, "HB", self.home / "hb"):
            self.assertEqual(start.init("skip", None, brand="gree"), 0)
        self.assertFalse(show.call_args_list[0].kwargs["ok"])
        self.assertEqual(show.call_args.kwargs["status"], "installed")
        saved = json.loads(self.state.read_text())
        self.assertEqual(saved["brand"], "gree")
        self.assertNotIn("demo_ms", saved)
        self.assertEqual([item["name"] for item in saved["share"]["queue"]], ["install_ok"])

    def test_upgrade_old_selection_and_recover(self):
        self.cli("init", "--ha", "skip")
        with client.edit() as s:
            s.update(brand="xiaomi", ha=dict(stage="component_failed", mode="xiaomi"))
        old = self.cli("status")[0]
        self.assertEqual(old["guide"]["action"], "blocked")
        self.assertNotIn("xiaomi", json.dumps(old))
        self.assertEqual(self.cli("bind","gree")[0]["guide"]["action"], "recover")
        self.cli("bind","xiaomi_home", ok=False)
        self.cli("bind", "xiaomi_home", "--open", ok=False, answers=[])
        self.cli("bind", "invalid", ok=False)
        self.assertEqual(self.cli("status")[0]["pairing"]["brand"], "gree")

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
            self.assertEqual(self.cli("bind", "haier")[0]["guide"]["action"], "manual")
            self.assertEqual(self.cli("bind", "orvibo")[0]["guide"]["action"], "blocked")
            pending = self.cli("bind", "格力")[0]["pairing"]
            self.assertEqual(pending["action"], "wait")
            self.assertNotIn("action_url", pending)
        finally:
            (self.home / "finish").touch()
        for _ in range(20):
            status = self.cli("status")[0]
            if status["ha"] == "ready":
                break
            time.sleep(0.05)
        self.assertEqual(status["ha"], "ready")
        self.assertIn("domain=gree", status["pairing"]["action_url"])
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
