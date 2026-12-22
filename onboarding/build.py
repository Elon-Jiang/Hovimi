"""Build the opt-in preview without changing the pinned offline distribution."""

import hashlib
import io
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
OFFLINE = ROOT / "benchmarks/standalone/home-butler.zip"
PIN = "c8e5cd772ab1d3188b01de4f875719bd6314d1b750f0b57b04e81f08454af2d8"
CLIENT = ("start.py", "client.py", "feedback_fields.py", "hb", "ha.py", "integrations.json", "pair.py", "pa_adapter.py")
TERMS = ("LICENSE", "COMMERCIAL.md", "NOTICE.md", "SECURITY.md")


def build(folder):
    if hashlib.sha256(OFFLINE.read_bytes()).hexdigest() != PIN:
        raise ValueError("Review the offline Core release before changing the pin")
    files = {"README.md": BASE / "PREVIEW.md", "SKILL.md": BASE / "SKILL.md"}
    files.update({name: ROOT / name for name in TERMS})
    files.update({"onboarding/" + x: BASE / x for x in CLIENT})
    with zipfile.ZipFile(OFFLINE) as old:
        for name in old.namelist():
            source = ROOT / "skills" / name
            if old.read(name) != source.read_bytes():
                raise ValueError("Offline Core changed, update and retest separately")
            files["skills/" + name] = source
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / "home-butler-preview.zip"
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        for name, path in sorted(files.items()):
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise ValueError(name)
            entry = zipfile.ZipInfo("home-butler-preview/" + name)
            entry.external_attr = (
                0o100755 if path.name in ("hb", "install.sh") else 0o100644
            ) << 16
            content = path.read_bytes()
            if name == "README.md":
                # The guide moves up one directory in the downloadable client.
                content = content.replace(b"](../", b"](")
            if name in TERMS and not content.strip():
                raise ValueError("Empty release document: " + name)
            bundle.writestr(entry, content, compress_type=zipfile.ZIP_STORED)
    target.write_bytes(archive.getvalue())
    checksum = hashlib.sha256(archive.getvalue()).hexdigest()
    (folder / "SHA256SUMS").write_text(checksum + "  " + target.name + "\n")
    return target


if __name__ == "__main__":
    print(build(BASE / "dist"))
