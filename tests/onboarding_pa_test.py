"""PA setup flows use real preview commands under an empty HOME, without a network."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "onboarding"))
import pa_adapter as pa


class Assistant(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.env = dict(PATH=os.environ["PATH"], HOME=tmp.name, PYTHONUTF8="1")
        self.state = Path(tmp.name) / ".home-butler-preview" / "setup.json"

    def cli(self, *args, ok=True):
        p = subprocess.run(["sh", "onboarding/hb", *args], cwd=ROOT, env=self.env,
                           capture_output=True, input="", text=True, timeout=15)
        self.assertEqual(p.returncode == 0, ok, (p.stderr, p.stdout))
        return json.loads(p.stdout.splitlines()[-1])

    def test_first_turn_and_switch(self):
        first = self.cli("init","--pa","lingguang","--tools","choices,image_edit,unknown")
        self.assertEqual(first["ha_request"], "skipped")
        self.assertTrue(first["pa"]["observed"]["scratch_io"])
        self.assertEqual(first["guide"]["presentation"], "choices")
        self.assertEqual(set(first["guide"]["choices"]), {"ha", "demo", "integrations"})
        self.assertEqual(first["pa"]["reported"], ["choices","image_edit"])
        self.assertFalse(first["physical"])
        demo = self.cli("bind","demo","--tools","image_edit")
        self.assertEqual(demo["guide"]["action"], "read_demo")
        self.assertIn("after_success", demo["guide"])
        self.assertEqual(self.cli("list")["result"]["devices"][0]["source"],"simulation")
        switched = self.cli("init","--pa","doubao")
        self.assertEqual(switched["guide"]["action"],"read_demo")
        self.assertNotIn("after_success", switched["guide"])
        self.assertEqual(self.cli("guide")["pa"]["provider"],"doubao")
        self.assertEqual(set(json.loads(self.state.read_text())),{"pa_provider","brand","demo_ms"})

    def test_switch_on_guide_only(self):
        self.cli("init","--pa","lingguang","--brand","demo")
        self.cli("guide","visual","--pa","doubao","--tools","image_edit")
        state = self.cli("guide","later")
        self.assertEqual(state["pa"]["provider"], "doubao")
        self.assertEqual(state["pa"]["reported"], [])
        self.assertEqual(self.cli("status")["pairing"]["brand"], "demo")

    def test_host_environment_and_existing_ha(self):
        self.env.update(HOVIMI_PA="doubao", HOVIMI_PA_TOOLS="links")
        first = self.cli("init","--brand","ha")
        self.assertEqual(first["guide"]["presentation"], "link")
        self.assertEqual(first["guide"]["action"], "open_ha")
        self.assertTrue(first["guide"]["requires_owner"])
        s = json.loads(self.state.read_text())
        for stage, expected in [("waiting","wait"),("existing","open_ha"),("failed","recover")]:
            s["ha"] = {"stage":stage,"since":4102444800}
            self.state.write_text(json.dumps(s))
            status = self.cli("status")
            self.assertEqual(status["guide"]["action"],expected)
            self.assertNotIn("127.0.0.1", json.dumps(status))
            self.assertFalse(status["pairing"]["bound"])
            if stage != "existing":
                self.assertNotIn("url",status["guide"])
        self.cli("init","--ha","install",ok=False)
        self.cli("bind","xiaomi",ok=False)
        self.cli("bind","xiaomi","--open",ok=False)
        self.cli("ha","install",ok=False)

    def test_tools_never_grant_consent_or_persist(self):
        self.cli("init","--pa","doubao","--brand","demo")
        for tools, candidate in [
            ("","local_preview"),("image_edit","choose_file"),
            ("image_edit,bytes,draft_upload","bytes"),
            ("image_edit,attachment,draft_upload","attachment")]:
            info = self.cli("guide","visual","--tools",tools)
            self.assertEqual(info["pa"]["visual_candidate"],candidate)
            self.assertFalse(info["pa"]["automatic_upload"])
            if tools:
                self.assertTrue(info["guide"]["requires_owner"])
        self.assertEqual(self.cli("guide","visual")["guide"]["action"],"keep_original")
        for topic, action in [("image_ready","keep_result"),("image_failed","check_result"),("later","pause")]:
            self.assertEqual(self.cli("guide",topic)["guide"]["action"],action)
        self.assertNotIn("draft_upload", self.state.read_text())
        self.assertNotIn("after_success", self.cli("status","--tools","image_edit")["guide"])

    def test_inventory_fails_closed(self):
        def probe(name):
            if name=="bytes":
                raise TimeoutError()
            return True if name=="choices" else "yes"
        self.assertEqual(pa.host_inventory(probe),{"choices"})
        self.assertFalse(pa.file_probe(self.state))
        self.env.update(HOVIMI_PA="unsupported")
        self.assertEqual(self.cli("guide")["pa"]["provider"],"other")


if __name__ == "__main__":
    unittest.main()
