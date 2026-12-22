"""Build a deterministic allowlisted skill archive, without any household files."""

import json, hashlib, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "skills" / "home-butler"
ARCHIVE = HERE / "home-butler.zip"
RUNTIME = ("engine.py", "hb", "manage.py")
FILES = (
    "SKILL.md",
    "agents/openai.yaml",
    "references/owner.md",
    "scripts/install.sh",
    "scripts/manifest.json",
    *("scripts/" + n for n in RUNTIME),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    d = SOURCE / "scripts"
    m = dict(
        product="home-butler/standalone-v1",
        version="0.1.0",
        files={n: sha((d / n).read_bytes()) for n in RUNTIME},
    )
    (d / "manifest.json").write_text(json.dumps(m, indent=2) + "\n")
    with zipfile.ZipFile(ARCHIVE, "w") as z:
        for name in FILES:
            p = SOURCE / name
            if p.is_symlink() or not p.resolve().is_relative_to(SOURCE):
                raise ValueError(name)
            meta = zipfile.ZipInfo("home-butler/" + name)
            meta.external_attr = (
                0o100755 if name in ("scripts/hb", "scripts/install.sh") else 0o100644
            ) << 16
            z.writestr(meta, p.read_bytes())
    (HERE / "SHA256SUMS").write_text(
        sha(ARCHIVE.read_bytes()) + "  " + ARCHIVE.name + "\n"
    )


if __name__ == "__main__":
    build()
