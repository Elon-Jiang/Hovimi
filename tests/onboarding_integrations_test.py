"""Regression matrix. No Docker, browser, account, or network is needed."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "onboarding"))
import ha
import pair
import start


class Registry(unittest.TestCase):
    def test_release_inventory(self):
        info = pair.directory()
        self.assertEqual((info["count"], info["brands"]), (32, 30))
        entries = info["entries"]
        self.assertEqual(len({r["id"] for r in entries}), 32)
        self.assertEqual(Counter(x["policy"] for x in entries),
                         {"ha_config": 13, "manual": 13, "blocked": 6})
        self.assertTrue(ha.IMAGE.endswith("@" + pair.catalog()["ha_digest"]))
        for r in entries:
            self.assertEqual(pair.resolve(r["id"]), r["id"])
            self.assertTrue(r["sources"])
            if r["policy"] == "ha_config":
                self.assertEqual(r["type"], "内置")
                self.assertEqual(r["id"], r["route"])
                self.assertNotIn(r["review"], {"限用途", "待查"})

    def test_stage_and_ownership_matrix(self):
        for entry in pair.rows():
            key = entry["id"]
            for stage in start.LABELS:
                for mobile in (True, False):
                    with self.subTest(key=key, stage=stage, mobile=mobile):
                        step = pair.guide(key, stage, start.BUSY, mobile)
                        self.assertFalse(step["bound"] or step["automatic_install"])
                        if mobile:
                            self.assertNotIn("127.0.0.1", json.dumps(step))
                        if entry["policy"] != "ha_config":
                            self.assertEqual(step["action"], entry["policy"])
                            self.assertNotIn("action_url", step)
                        elif stage in start.BUSY:
                            self.assertEqual(step["action"], "wait")
                        elif stage in pair.READY or stage == "skipped":
                            self.assertEqual(step["action_url"], pair.config_url(
                                key, not mobile and stage in pair.READY))
                        else:
                            self.assertEqual(step["action"], "recover")
                            self.assertNotIn("action_url", step)

    def test_stale_or_missing_directory_fails_closed(self):
        self.addCleanup(pair.catalog.cache_clear)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "list.json"
            for blob in (None, b"{}", pair.CATALOG.read_bytes().replace(b'"manual"', b'"ha_config"')):
                if blob:
                    path.write_bytes(blob)
                with patch.object(pair, "CATALOG", path):
                    pair.catalog.cache_clear()
                    self.assertRaises(ValueError, pair.directory)
                    self.assertEqual(pair.guide("gree", "ready", set())["action"], "blocked")
                    self.assertEqual(pair.guide("demo", "ready", set())["action"], "read_demo")
                    self.assertRaises(ValueError, pair.launch, "gree")

    def test_alias_and_restrictions(self):
        for term in ("米家", "xiaomi", "小米", "mijia", "miio", "xiaomi_home", "xiaomi_ble", "xiaomi_aqara", "xiaomi_miio"):
            self.assertEqual(pair.search(term), [])
            self.assertRaises(ValueError, pair.resolve, term)
            self.assertRaises(ValueError, pair.config_url, term, True)
            self.assertEqual(pair.guide(term, "ready", set())["action"], "blocked")
        self.assertEqual(pair.resolve("绿米"), "matter")
        for term in ("云鲸", "美的"):
            choice = pair.guide(pair.resolve(term), "ready", set())
            self.assertEqual(choice["action"], "choose_route")
            self.assertNotIn("action_url", choice)
        self.assertEqual(pair.resolve("海尔"), "haier_home")
        self.assertEqual(pair.resolve("格力"), "gree")
        for term in ("", "http://unknown", "gree&domain=x", "not_a_brand", "gre"):
            self.assertRaises(ValueError, pair.resolve, term)
        for key in ("xiaomi_home", "haier_home", "huawei", "orvibo", "skyworth"):
            self.assertNotIn("action_url", pair.guide(key, "existing", set()))
        self.assertIn("gree", {r["id"] for r in pair.search("空调")})
        self.assertGreaterEqual(len(pair.search("扫地机")), 5)
        self.assertRaises(ValueError, pair.resolve, "摄像头")
        self.assertEqual(pair.directory("未收录品牌")["count"], 0)

    def test_browser_only_for_config_with_live_probe(self):
        with patch.object(ha, "_probe", return_value="free") as probe, patch.object(
                pair.webbrowser, "open", return_value=True) as browser:
            for name in ("xiaomi", "haier_home", "xiaomi_home", "orvibo", "unknown"):
                self.assertRaises(ValueError, pair.launch, name)
            probe.assert_not_called()
            self.assertRaises(ValueError, pair.launch, "gree")
            browser.assert_not_called()
            probe.return_value = "ha"
            self.assertTrue(pair.launch("gree"))
            browser.assert_called_once_with(pair.LOCAL + "/config/integrations/dashboard/add?domain=gree")

    def test_read_only_planning(self):
        with tempfile.TemporaryDirectory() as tmp:
            def call(*args):
                return json.loads(subprocess.check_output(
                    ["sh", "onboarding/hb", *args], cwd=ROOT,
                    env=dict(PATH=os.environ["PATH"], HOME=tmp, PYTHONUTF8="1"),
                    stdin=subprocess.DEVNULL, timeout=10))
            self.assertEqual(call("integrations", "米家")["brands"], 0)
            result = call("plan", "格力", "gree", "haier", "orvibo", "unknown", "小米")
            self.assertEqual([s["action"] for s in result["steps"]],
                             ["open_ha", "manual", "blocked", "blocked", "blocked"])
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
