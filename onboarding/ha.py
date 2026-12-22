"""Optional, local HA bootstrap. No account creation, credentials or device calls."""

import http.client
import json
import os
import re
import socket
import stat
import subprocess
import threading
import time
from pathlib import Path

IMAGE = "ghcr.io/home-assistant/home-assistant@sha256:fa89e5dd48140095bf5294949a4c8fdf5fd1bcf25bd2ef5b94638a68a140bbae"
NAME = "home-butler-ha"
VOLUME = NAME + "-config"
LABEL = "org.homebutler.onboarding"
OWNER = "ha-local-v1"
BIND = {"8123/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8123"}]}
URL = "http://127.0.0.1:8123"


class _Stop(Exception):
    pass


def _get(path):
    # No proxy, ambient cookies, credentials, or automatic redirects.
    conn = http.client.HTTPConnection("127.0.0.1", 8123, timeout=2)
    timer = None
    try:
        conn.connect()
        sock = conn.sock

        def expire():
            # Bound the whole response, including a peer trickling bytes.
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        timer = threading.Timer(3, expire)
        timer.daemon = True
        timer.start()
        conn.request("GET", path, headers={"Connection": "close"})
        with conn.getresponse() as response:
            if response.status in (301, 302, 303, 307, 308):
                return response.status, response.getheader("Location", ""), b""
            return response.status, "", response.read(131072)
    finally:
        if timer:
            timer.cancel()
        conn.close()


def _probe():
    try:
        status, location, body = _get("/")
        if location in ("/onboarding.html", URL + "/onboarding.html"):
            status, _, body = _get("/onboarding.html")
    except ConnectionRefusedError:
        return "free"
    except (OSError, http.client.HTTPException):
        return "busy"
    if status in (502, 503, 504):
        return "busy"
    page = body.lower()
    if status == 200 and (
        b"<home-assistant" in page
        or b"<ha-onboarding" in page
        or (b"home assistant" in page and b"/frontend_latest/" in page)
    ):
        return "ha"
    return "other"


def _command(args, env, timeout, missing=False):
    try:
        p = subprocess.run(
            ["docker", *args],
            env=env,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError:
        raise _Stop("unavailable")
    if p.returncode:
        err = p.stderr.lower()
        if missing and re.search(r"no such (?:object|container|volume|image)\b", err):
            return None
        if "already in use" in err or "already allocated" in err or "conflict" in err:
            raise _Stop("conflict")
        if "cannot connect" in err or "daemon running" in err:
            raise _Stop("unavailable")
        raise _Stop("failed")
    return p.stdout.strip()


def _identity(endpoint):
    if not endpoint.startswith("unix:///") or any(
        c in endpoint for c in ("?", "#", "%")
    ):
        raise _Stop("unavailable")
    path = Path(endpoint[7:])
    if endpoint != "unix://" + str(path):
        raise _Stop("unavailable")
    home = Path.home()
    allowed = {
        Path("/var/run/docker.sock"),
        Path("/run/docker.sock"),
        Path("/run/user") / str(os.getuid()) / "docker.sock",
        home / ".docker/run/docker.sock",
        home / ".docker/desktop/docker.sock",
    }
    if path not in allowed and not (
        path.parent.parent == home / ".colima"
        and path.name == "docker.sock"
        and re.fullmatch(r"[\w.-]+", path.parent.name)
        and path.parent.name != ".."
    ):
        raise _Stop("unavailable")
    try:
        info = path.stat()
    except OSError:
        raise _Stop("unavailable")
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid not in (0, os.getuid()):
        raise _Stop("unavailable")
    return info.st_dev, info.st_ino


def _local_docker():
    env = os.environ.copy()
    host = env.pop("DOCKER_HOST", "")
    ctx = env.pop("DOCKER_CONTEXT", "")
    for key in (
        "DOCKER_TLS",
        "DOCKER_TLS_VERIFY",
        "DOCKER_CERT_PATH",
        "DOCKER_DEFAULT_PLATFORM",
    ):
        env.pop(key, None)
    if host and (ctx or not host.startswith("unix:///")):
        raise _Stop("unavailable")
    if not host:
        host = _command(
            [
                "context",
                "inspect",
                "--format",
                "{{.Endpoints.docker.Host}}",
                "--",
                *([ctx] if ctx else []),
            ],
            env,
            8,
        )
    identity = _identity(host)
    deadline = time.monotonic() + 360

    def run(*args, timeout=12, missing=False):
        if _identity(host) != identity:
            raise _Stop("conflict")
        budget = min(timeout, deadline - time.monotonic())
        if budget <= 0:
            raise _Stop("timeout")
        return _command(["--host", host, *args], env, budget, missing=missing)

    return run


def _volume(run):
    raw = run("volume", "inspect", VOLUME, missing=True)
    if raw is None:
        return False
    data = json.loads(raw)[0]
    if (
        data["Name"] != VOLUME
        or data.get("Driver") != "local"
        or data.get("Options")
        or (data.get("Labels") or {}).get(LABEL) != OWNER
    ):
        raise _Stop("conflict")
    return True


def _container(run):
    # Select only deployment metadata, never the container environment or logs.
    fields = (
        ".Id",
        ".Config.Image",
        ".Config.Labels",
        ".HostConfig.PortBindings",
        ".HostConfig.NetworkMode",
        ".HostConfig.Privileged",
        ".Mounts",
        ".State.Status",
    )
    fmt = "[" + ",".join("{{json " + field + "}}" for field in fields) + "]"
    raw = run("container", "inspect", "--format", fmt, NAME, missing=True)
    if raw is None:
        return None, None
    cid, image, labels, ports, network, privileged, mounts, status = json.loads(raw)
    if (
        not re.fullmatch("[a-f0-9]{64}", cid)
        or image != IMAGE
        or (labels or {}).get(LABEL) != OWNER
        or ports != BIND
        or network != "bridge"
        or privileged
        or len(mounts) != 1
        or mounts[0].get("Type") != "volume"
        or mounts[0].get("Name") != VOLUME
        or mounts[0].get("Destination") != "/config"
        or not mounts[0].get("RW")
        or status not in ("running", "created", "exited")
    ):
        raise _Stop("conflict")
    return cid, status


def _verify(run, cid):
    if not _volume(run):
        raise _Stop("conflict")
    users = run(
        "container",
        "ls",
        "--all",
        "--quiet",
        "--no-trunc",
        "--filter",
        "volume=" + VOLUME,
    )
    if users != (cid or ""):
        raise _Stop("conflict")


def _free():
    # The daemon's final bind is authoritative if another process races this check.
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 8123))
    except OSError:
        raise _Stop("conflict")


def _install(run, emit, probe, xiaomi=False):
    fresh = False
    cid, state = _container(run)
    if state != "running":
        if probe != "free":
            return "conflict"
        _free()
    if not cid:
        present = _volume(run)
        fresh = not present
        if present:
            _verify(run, None)
        if run("image", "inspect", "--format", "{{.Id}}", IMAGE, missing=True) is None:
            emit("pulling")
            run("pull", "--quiet", IMAGE, timeout=240)
        emit("starting")
        _free()
        if not present:
            run(
                "volume",
                "create",
                "--driver",
                "local",
                "--label",
                LABEL + "=" + OWNER,
                VOLUME,
            )
        _verify(run, None)
        created = run(
            "container",
            "create",
            "--name",
            NAME,
            "--label",
            LABEL + "=" + OWNER,
            "--network",
            "bridge",
            "--publish",
            "127.0.0.1:8123:8123",
            "--mount",
            "type=volume,source=" + VOLUME + ",target=/config",
            "--pull=never",
            IMAGE,
            timeout=30,
        )
        cid, state = _container(run)
        if not cid or cid != created:
            return "conflict"
    elif state != "running":
        emit("starting")
    _verify(run, cid)
    if fresh and xiaomi:
        import pair
        emit("component")
        try:
            pair.install(run, cid)
        except Exception:
            return "component_failed"
        _verify(run, cid)
    if state != "running":
        _free()
        run("container", "start", cid, timeout=30)
    emit("waiting")
    deadline = time.monotonic() + 100
    while time.monotonic() < deadline:
        result = _probe()
        if result == "ha":
            if _container(run) != (cid, "running"):
                return "conflict"
            _verify(run, cid)
            return "ready"
        if result == "other":
            return "conflict"
        time.sleep(1)
    return "timeout"


def prepare(mode, emit):
    """Check loopback first. Installation modes require prior local consent."""
    emit("checking")
    if mode not in ("install", "existing", "xiaomi"):
        return "failed"
    try:
        probe = _probe()
        if probe == "ha":
            return "existing"
        if probe == "other":
            return "conflict"
        if mode == "existing":
            return "unavailable" if probe == "free" else "conflict"
        if mode == "xiaomi":
            return _install(_local_docker(), emit, probe, xiaomi=True)
        return _install(_local_docker(), emit, probe)
    except _Stop as exc:
        return str(exc)
    except (TimeoutError, subprocess.TimeoutExpired):
        return "timeout"
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return "failed"
