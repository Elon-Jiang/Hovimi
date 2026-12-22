"""Run with python3 -B tests/onboarding_ha_test.py. All I/O is mocked."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "onboarding"))
import pair
from onboarding import ha

CID = "a" * 64
LOCAL = "unix:///var/run/docker.sock"


class HA(unittest.TestCase):
    def mocked(self, target, attr, **kwargs):
        p = patch.object(target, attr, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def setUp(self):
        self.process = self.mocked(
            ha.subprocess, "run", side_effect=AssertionError("real Docker")
        )
        self.http = self.mocked(
            ha.http.client, "HTTPConnection", side_effect=AssertionError("real HTTP")
        )
        self.mocked(ha.socket, "socket", side_effect=AssertionError("real socket"))
        self.free = self.mocked(ha, "_free")
        self.mocked(ha.time, "sleep")
        self.get = self.mocked(ha, "_get", side_effect=ConnectionRefusedError())
        self.stages = []
        self.cmds = []
        self.cid = self.state = self.volume = None
        self.ports = ha.BIND
        self.owner = ha.OWNER
        self.users = None
        self.cached = False

    def docker(self, *args, **kwargs):
        self.cmds.append(args)
        pair = args[:2]
        if pair == ("container", "inspect"):
            if not self.cid:
                return None
            mount = dict(Type="volume", Name=ha.VOLUME, Destination="/config", RW=True)
            return json.dumps(
                [
                    self.cid,
                    ha.IMAGE,
                    {ha.LABEL: self.owner},
                    self.ports,
                    "bridge",
                    False,
                    [mount],
                    self.state,
                ]
            )
        if pair == ("volume", "inspect"):
            if self.volume is None:
                return None
            return json.dumps(
                [dict(Name=ha.VOLUME, Driver="local", Labels={ha.LABEL: self.volume})]
            )
        if pair == ("volume", "create"):
            self.volume = ha.OWNER
            return ha.VOLUME
        if pair == ("container", "ls"):
            return self.users if self.users is not None else self.cid or ""
        if pair == ("image", "inspect"):
            return "sha256:x" if self.cached else None
        if args[0] == "pull":
            self.assertEqual(args[-1], ha.IMAGE)
            return ""
        if pair == ("container", "create"):
            self.assertIn("127.0.0.1:8123:8123", args)
            self.assertIn("--pull=never", args)
            self.assertIn("type=volume,source=" + ha.VOLUME + ",target=/config", args)
            self.assertEqual(args[-1], ha.IMAGE)
            self.cid, self.state = CID, "created"
            return CID
        if pair == ("container", "start"):
            self.assertEqual(args[-1], CID)
            self.state = "running"
            return CID
        self.fail(args)

    def setup_docker(self):
        self.mocked(ha, "_local_docker", return_value=self.docker)

    def prepare(self, mode="install"):
        return ha.prepare(mode, self.stages.append)

    def test_existing_never_installs(self):
        self.assertEqual(self.prepare("existing"), "unavailable")
        self.assertEqual(self.prepare("auto"), "failed")
        self.get.side_effect = [(200, "", b"<home-assistant></home-assistant>")] * 2
        self.assertEqual(self.prepare("existing"), "existing")
        self.assertEqual(self.prepare("install"), "existing")
        self.process.assert_not_called()
        self.free.assert_not_called()

    def test_external_redirect_or_other_product(self):
        for response in [
            (302, "https://example.org/onboarding.html", b""),
            (200, "", b"<title>Home Assistant tutorial</title>"),
        ]:
            self.get.side_effect = [response]
            self.assertEqual(self.prepare(), "conflict")
        self.process.assert_not_called()

    def test_install_then_wait(self):
        self.setup_docker()
        self.get.side_effect = [
            ConnectionRefusedError(),
            ConnectionResetError(),
            (503, "", b"Starting"),
            (302, "/onboarding.html", b""),
            (200, "", b"<ha-onboarding>"),
        ]
        self.assertEqual(self.prepare(), "ready")
        self.assertEqual(self.stages, ["checking", "pulling", "starting", "waiting"])
        self.assertEqual(self.get.call_args.args, ("/onboarding.html",))

    def test_cached_and_resuming(self):
        self.setup_docker()
        self.cached = True
        self.get.side_effect = [
            ConnectionRefusedError(),
            (200, "", b"<home-assistant>"),
        ] * 2
        self.assertEqual(self.prepare(), "ready")
        self.state = "exited"
        self.assertEqual(self.prepare(), "ready")
        self.assertNotIn("pulling", self.stages)
        self.assertEqual(
            sum(cmd[:2] == ("container", "create") for cmd in self.cmds), 1
        )

    def test_new_volume_only(self):
        self.setup_docker()
        self.get.side_effect = [ConnectionRefusedError(), (200, "", b"<home-assistant>"),
                                (200, "", b"<home-assistant>")]
        with patch.object(pair, "install") as install:
            self.assertEqual(self.prepare("xiaomi"), "ready")
            self.assertEqual(self.prepare("xiaomi"), "existing")
            install.assert_called_once_with(self.docker, CID)
            self.assertLess(self.stages.index("component"), self.stages.index("waiting"))

    def test_bad_component(self):
        import io
        self.setup_docker()
        with patch.object(pair.urllib.request, "urlopen", return_value=io.BytesIO(b"bad")):
            self.assertEqual(self.prepare("xiaomi"), "component_failed")
        self.assertEqual(self.state, "created")

    def test_login_target(self):
        url = ("https://account.xiaomi.com/oauth2/authorize?response_type=code&"
               "client_id=demo&state=demo&redirect_uri=http%3A%2F%2Fhomeassistant.local"
               "%3A8123%2Fapi%2Fwebhook%2Ftest")
        self.assertTrue(pair.official(url))
        for bad in (url.replace("xiaomi.com", "xiaomi.com.example.org"),
                    url.replace("homeassistant.local", "other.local"),
                    url.replace("state=", "absent="), url.replace("https:", "http:")):
            self.assertFalse(pair.official(bad))

    def test_port_reserved(self):
        self.setup_docker()
        self.free.side_effect = ha._Stop("conflict")
        self.assertEqual(self.prepare(), "conflict")
        self.assertEqual(len(self.cmds), 1)

    def test_reject_name_and_volume_collisions(self):
        self.setup_docker()
        self.volume = "foreign"
        self.assertEqual(self.prepare(), "conflict")
        self.volume = ha.OWNER
        self.users = "b" * 64
        self.assertEqual(self.prepare(), "conflict")
        self.users = None
        self.cid, self.state, self.owner = CID, "exited", "foreign"
        self.assertEqual(self.prepare(), "conflict")
        self.owner, self.ports = ha.OWNER, {}
        self.assertEqual(self.prepare(), "conflict")
        self.assertTrue(all(cmd[1] in ("ls", "inspect") for cmd in self.cmds))

    def test_timeout_leaves_resources_alone(self):
        self.setup_docker()
        self.mocked(ha.time, "monotonic", side_effect=[0, 1, 102])
        self.assertEqual(self.prepare(), "timeout")
        self.assertEqual(self.state, "running")
        self.assertEqual(self.volume, ha.OWNER)

    def test_refuse_remote(self):
        for value in [
            "ssh://example.org",
            "tcp://127.0.0.1:2375",
            "unix:///tmp/not-docker.sock",
        ]:
            with patch.dict(ha.os.environ, {"DOCKER_HOST": value}, clear=True):
                self.assertEqual(self.prepare(), "unavailable")
            with (
                patch.dict(ha.os.environ, {}, clear=True),
                patch.object(ha, "_command", return_value=value),
            ):
                self.assertEqual(self.prepare(), "unavailable")
        self.process.assert_not_called()

    def test_pin_context_and_socket(self):
        with patch.dict(ha.os.environ, {"DOCKER_CONTEXT": "colima"}, clear=True):
            cmd = self.mocked(ha, "_command", side_effect=[LOCAL, "success"])
            self.mocked(ha, "_identity", side_effect=[(1, 2), (1, 2), (1, 3)])
            run = ha._local_docker()
            self.assertEqual(run("info"), "success")
            self.assertEqual(cmd.call_args.args[0][:2], ["--host", LOCAL])
            self.assertNotIn("DOCKER_CONTEXT", cmd.call_args.args[1])
            with self.assertRaisesRegex(ha._Stop, "conflict"):
                run("info")

    def test_no_create_on_unknown_error(self):
        with patch.dict(ha.os.environ, {"DOCKER_HOST": LOCAL}, clear=True):
            self.mocked(ha, "_identity", return_value=(1, 2))
            self.process.side_effect = None
            self.process.return_value = subprocess.CompletedProcess(
                args=[], returncode=1, stdout="", stderr="permission denied"
            )
            self.assertEqual(self.prepare(), "failed")
            self.assertEqual(self.process.call_count, 1)

    def test_docker_command_sequence_without_context_switch(self):
        def respond(args, **kwargs):
            self.assertEqual(args[:3], ["docker", "--host", LOCAL])
            self.assertGreater(kwargs["timeout"], 0)
            result = self.docker(*args[3:])
            if result is None:
                return subprocess.CompletedProcess(
                    args,
                    1,
                    "",
                    "Error response from daemon: No such " + args[3] + ": absent",
                )
            return subprocess.CompletedProcess(args, 0, result, "")

        self.process.side_effect = respond
        self.mocked(ha, "_identity", return_value=(1, 2))
        self.get.side_effect = [
            ConnectionRefusedError(),
            (200, "", b"<home-assistant>"),
        ]
        with patch.dict(ha.os.environ, {"DOCKER_HOST": LOCAL}, clear=True):
            self.assertEqual(self.prepare(), "ready")

    def test_error_handling(self):
        with patch.dict(ha.os.environ, {}, clear=True):
            for exc, expected in (
                (FileNotFoundError(), "unavailable"),
                (subprocess.TimeoutExpired("docker", 10), "timeout"),
            ):
                self.process.side_effect = exc
                self.assertEqual(self.prepare(), expected)


if __name__ == "__main__":
    unittest.main()
