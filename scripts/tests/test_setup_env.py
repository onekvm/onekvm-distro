"""Host unit tests for tools/setup_env.sh."""

import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "tools/setup_env.sh"


def write_stub(directory, name, body):
    path = directory / name
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class SetupEnvTests(unittest.TestCase):
    def make_fake_path(self, tmp, *, omit=(), docker_ok=True, podman_ok=False, image_present=True):
        bindir = Path(tmp) / "bin"
        bindir.mkdir()
        # Symlink core utilities needed by bash/script plumbing
        for util in ("awk", "bash", "cat", "df", "dirname", "head", "id", "printf", "sed", "uname"):
            for prefix in ("/usr/bin", "/bin"):
                cand = Path(prefix) / util
                if cand.exists():
                    (bindir / util).symlink_to(cand)
                    break
        for tool in ("git", "make", "python3", "gpg", "openssl", "flock", "rsync"):
            if tool not in omit:
                write_stub(bindir, tool, "exit 0")
        if "docker" not in omit:
            rc_info = 0 if docker_ok else 1
            rc_insp = 0 if image_present else 1
            write_stub(
                bindir,
                "docker",
                f'case "$1" in info) exit {rc_info};; image) exit {rc_insp};; pull) exit 0;; esac; exit 0',
            )
        if "podman" not in omit:
            rc_info = 0 if podman_ok else 1
            rc_insp = 0 if image_present else 1
            write_stub(
                bindir,
                "podman",
                f'case "$1" in info) exit {rc_info};; image) exit {rc_insp};; pull) exit 0;; esac; exit 0',
            )
        return str(bindir)

    def test_syntax_and_help(self):
        syn = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(syn.returncode, 0, syn.stderr)
        hlp = subprocess.run(["bash", str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(hlp.returncode, 0, hlp.stderr)
        self.assertIn("bash tools/setup_env.sh", hlp.stdout)

    def test_check_succeeds_with_docker_or_podman(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_path = self.make_fake_path(tmp, omit=("podman",), docker_ok=True)
            res = subprocess.run(
                ["bash", str(SCRIPT), "--check"],
                env={"PATH": fake_path, "HOME": tmp},
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("Container engine ready: docker", res.stdout)
            self.assertIn("Build environment is ready.", res.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            fake_path = self.make_fake_path(tmp, docker_ok=False, podman_ok=True)
            res = subprocess.run(
                ["bash", str(SCRIPT), "--check"],
                env={"PATH": fake_path, "HOME": tmp},
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("Container engine ready: podman", res.stdout)

    def test_check_fails_when_required_tool_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_path = self.make_fake_path(tmp, omit=("gpg", "podman"))
            res = subprocess.run(
                ["bash", str(SCRIPT), "--check"],
                env={"PATH": fake_path, "HOME": tmp},
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("Missing required tool: gpg", res.stderr)

    def test_check_fails_when_engine_not_usable(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_path = self.make_fake_path(tmp, omit=("podman",), docker_ok=False)
            res = subprocess.run(
                ["bash", str(SCRIPT), "--check"],
                env={"PATH": fake_path, "HOME": tmp},
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("not usable by the current user", res.stderr)

    def test_invalid_options_rejected(self):
        res = subprocess.run(
            ["bash", str(SCRIPT), "--engine", "lxc"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 2)
        res2 = subprocess.run(
            ["bash", str(SCRIPT), "--machine", "bad/name"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res2.returncode, 2)

    def test_non_check_mode_respects_no_pull_no_machine_and_conf(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_path = self.make_fake_path(tmp, omit=("podman",), docker_ok=True, image_present=False)
            res = subprocess.run(
                ["bash", str(SCRIPT), "--no-pull", "--no-machine", "--conf", "build.go.conf"],
                env={"PATH": fake_path, "HOME": tmp},
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("Skipping kas image pull (--no-pull)", res.stdout)
            self.assertIn("make CONF=build.go.conf build image", res.stdout)


if __name__ == "__main__":
    unittest.main()
