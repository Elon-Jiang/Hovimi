"""Rebuild deterministically and verify a real extracted client with an empty HOME."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

TERMS = {"LICENSE", "COMMERCIAL.md", "NOTICE.md", "SECURITY.md"}
EXPECTED = (
    TERMS
    | {"README.md", "SKILL.md"}
    | {
        "onboarding/" + part
        for part in ("hb", "client.py", "feedback_fields.py", "start.py", "ha.py", "integrations.json", "pair.py", "pa_adapter.py")
    }
    | {
        "skills/home-butler/" + part
        for part in (
            "SKILL.md",
            "agents/openai.yaml",
            "references/owner.md",
            "scripts/engine.py",
            "scripts/hb",
            "scripts/install.sh",
            "scripts/manage.py",
            "scripts/manifest.json",
        )
    }
)


def smoke(blob, rounds=1):
    samples = []
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            names = z.namelist()
            assert len(names) == len(EXPECTED)
            assert set(names) == {"home-butler-preview/" + name for name in EXPECTED}
            for n in names:
                assert (
                    n.startswith("home-butler-preview/")
                    and ".." not in n
                    and not n.endswith(("collector.py", "report.py", "sqlite3"))
                )
            for n in names:
                content = z.read(n).decode("utf-8").casefold()
                for forbidden in ("xiaomi", "miio", "mijia", "miot_devices", "米家", "小米"):
                    assert forbidden not in content, (n, forbidden)
            z.extractall(base)
        for i in range(rounds):
            home = base / ("试用者 " + str(i))
            home.mkdir()

            def call(*args):
                out = subprocess.check_output(
                    ["sh", "onboarding/hb", *args],
                    cwd=base / "home-butler-preview",
                    stdin=subprocess.DEVNULL,
                    timeout=15,
                    env=dict(HOME=str(home), PATH=os.environ["PATH"], PYTHONUTF8="1"),
                )
                return [json.loads(line) for line in out.splitlines()]

            first, last = call("init", "--ha", "skip")
            assert (
                first["lights_on"] == ["书房"]
                and not last["sharing"]
                and last["status"] == "installed"
            )
            assert call("read", '{"device":"demo.study"}')[0]["result"]["values"][
                "power"
            ]
            assert call("watch")[0]["ha"] == "skipped"
            prompt = call("guide", "--pa", "lingguang", "--tools", "choices")[0]
            assert prompt["guide"]["presentation"] == "choices"
            assert call("bind", "demo", "--pa", "doubao")[0]["guide"]["action"] == "read_demo"
            assert call("guide")[0]["pa"]["provider"] == "doubao"
            assert call("integrations")[0]["count"] == 32
            assert call("bind", "gree")[0]["guide"]["url"].endswith("domain=gree")
            assert call("bind", "haier_home")[0]["guide"]["action"] == "manual"
            assert call("bind", "orvibo")[0]["guide"]["action"] == "blocked"
            assert call("uninstall")[0]["removed"]
            samples.append([first["demo_ms"], last["core_ms"]])
    return samples


class Archive(unittest.TestCase):
    def test_package(self):
        folder = Path(__file__).resolve().parents[1] / "onboarding"
        sys.path.insert(0, str(folder.parent))
        from onboarding import build

        with tempfile.TemporaryDirectory() as directory:
            data = build.build(Path(directory)).read_bytes()
            with zipfile.ZipFile(io.BytesIO(data)) as bundle:
                for name in TERMS:
                    self.assertEqual(
                        bundle.read("home-butler-preview/" + name),
                        (folder.parent / name).read_bytes(),
                    )
                guide = bundle.read("home-butler-preview/README.md")
                self.assertIn(b"](LICENSE)", guide)
                self.assertNotIn(b"](../", guide)
            self.assertEqual(
                data, (folder / "dist/home-butler-preview.zip").read_bytes()
            )
            self.assertEqual(
                hashlib.sha256(data).hexdigest(),
                (folder / "dist/SHA256SUMS").read_text().split()[0],
            )
            self.assertEqual(len(smoke(data)), 1)

    def test_license_required(self):
        from unittest.mock import patch

        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root))
        from onboarding import build

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(build, "TERMS", ("MISSING-LICENSE",)):
                with self.assertRaises(FileNotFoundError):
                    build.build(Path(tmp))
            self.assertFalse((Path(tmp) / "home-butler-preview.zip").exists())


if __name__ == "__main__":
    if sys.argv[1:] == ["--stdin"]:
        print(json.dumps(smoke(sys.stdin.buffer.read(), 5)))
    else:
        unittest.main()
