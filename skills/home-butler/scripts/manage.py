"""Local single-user install. No installer or runtime package downloads."""

import sys, os, stat, json, hashlib, tempfile, fcntl
from pathlib import Path
from contextlib import contextmanager

BASE = Path(__file__).resolve().parent
ROOT = Path.home() / ".home-butler"
FILES = ("engine.py", "hb", "manage.py")
TAG = "home-butler/standalone-v1"
VERSION = "0.1.0"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check(path, directory=False):
    s = path.lstat()
    good = (
        stat.S_ISDIR(s.st_mode)
        if directory
        else stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    )
    require(
        good and s.st_uid == os.getuid() and not s.st_mode & 0o077,
        "unsafe local path or permissions",
    )


def write(path, content, mode=0o600):
    if path.exists() or path.is_symlink():
        check(path)
    fd, tmp = tempfile.mkstemp(dir=ROOT)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            os.fchmod(f.fileno(), mode)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def bundle(src):
    p = src / "manifest.json"
    if src == ROOT:
        check(p)
    require(not p.is_symlink() and p.is_file(), "manifest missing")
    m = json.loads(p.read_text(encoding="utf-8"))
    require(
        m["product"] == TAG and set(m["files"]) == set(FILES), "unexpected manifest"
    )
    for name in FILES:
        file = src / name
        if src == ROOT:
            check(file)
        require(
            file.is_file()
            and not file.is_symlink()
            and digest(file.read_bytes()) == m["files"][name],
            "package checksum mismatch",
        )
    return m


@contextmanager
def locked():
    check(ROOT, True)
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def owned():
    marker = ROOT / ".owner"
    check(marker)
    require(marker.read_bytes() == TAG.encode(), "unmanaged installation")


def manage(op):
    require(
        sys.version_info >= (3, 9) and sys.platform in ("darwin", "linux"),
        "requires macOS/Linux and Python 3.9+",
    )
    require(Path.home().is_absolute() and Path.home() != Path("/"), "invalid home")
    require(
        op in ("install", "check", "uninstall", "upgrade", "run"),
        "unknown installer operation",
    )
    if op in ("install", "upgrade", "check"):
        m = bundle(BASE)
        require(m["version"] == VERSION, "version mismatch")
        if op == "check":
            return dict(
                ok=True,
                version=VERSION,
                requires="python>=3.9",
                network=False,
                installed=(ROOT / "hb").is_file(),
            )
    if op == "install":
        ROOT.mkdir(mode=0o700, exist_ok=True)
    with locked():
        if op == "install" and not any(ROOT.iterdir()):
            write(ROOT / ".owner", TAG.encode())
        owned()
        present = any(
            (ROOT / n).exists() or (ROOT / n).is_symlink()
            for n in FILES + ("manifest.json",)
        )
        if present:
            current = bundle(ROOT)
        if op == "uninstall":
            if present:
                for n in FILES + ("manifest.json",):
                    (ROOT / n).unlink()
            return dict(ok=True, removed=present, data_retained=True)
        if op == "run":
            require(
                present and BASE == ROOT.resolve() and current["version"] == VERSION,
                "invalid installed version",
            )
            return
        if not present or m != current:
            require(
                not present or op == "upgrade",
                "different release; review and use upgrade",
            )
            if present:
                require(
                    tuple(map(int, m["version"].split(".")))
                    > tuple(map(int, current["version"].split("."))),
                    "downgrade or conflicting release",
                )
            for n in FILES + ("manifest.json",):
                write(ROOT / n, (BASE / n).read_bytes(), 0o700 if n == "hb" else 0o600)
            bundle(ROOT)
            status = "upgraded" if present else "installed"
        else:
            status = "unchanged"
        return dict(
            ok=True, status=status, version=VERSION, physical=False, network=False
        )


def main():
    os.umask(0o077)
    op = sys.argv[1] if len(sys.argv) > 1 else "install"
    require(op == "run" or len(sys.argv) <= 2, "unexpected installer arguments")
    if op == "demo":
        import runpy

        require(bundle(BASE)["version"] == VERSION, "version mismatch")
        engine = runpy.run_path(str(BASE / "engine.py"))
        devices = engine["dispatch"](engine["demo"](), "list", {})["devices"]
        lights = [
            d["room"] for d in devices if d["kind"] == "light" and d["values"]["power"]
        ]
        print(
            json.dumps(
                dict(
                    ok=True,
                    source="simulation",
                    persistent=False,
                    physical=False,
                    lights_on=lights,
                    devices=devices,
                ),
                ensure_ascii=False,
            )
        )
        return 0
    info = manage(op)
    if op == "run":
        # Only load the verified runtime, never import modules from the working directory.
        import runpy

        ns = runpy.run_path(str(ROOT / "engine.py"))
        return ns["main"](sys.argv[2:])
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as e:
        print(
            json.dumps(
                dict(
                    ok=False,
                    error=str(e) if type(e) is ValueError else type(e).__name__,
                )
            )
        )
        sys.exit(2)
