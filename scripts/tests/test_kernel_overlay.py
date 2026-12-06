"""A new same-release kernel must not inherit the old writable module tree."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "meta-onekvm/recipes-core/initrdscripts/initramfs-framework/onekvm-kernel-overlay"


class KernelOverlayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ro, self.rw, self.upper = (self.root / name for name in ("ro", "rw", "upper"))
        (self.ro / "usr/share/onekvm").mkdir(parents=True)
        self.metadata = self.ro / "usr/share/onekvm/kernel-magic"
        self.marker = self.upper / ".onekvm-kernel-magic"
        self.modules = self.upper / "usr/lib/modules/6.18-test"
        self.modules.mkdir(parents=True)
        (self.modules / "old.ko").write_bytes(b"old module")
        (self.upper / "config").write_text("user configuration")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        (self.bin / "sync").write_text("#!/bin/sh\nexit 0\n")
        (self.bin / "sync").chmod(0o755)

    def run_script(self, success=True):
        result = subprocess.run(["sh", str(SCRIPT), str(self.ro), str(self.rw), str(self.upper), "A"],
                                env={**os.environ, "PATH": str(self.bin) + ":" + os.environ["PATH"]},
                                text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertEqual((self.upper / "config").read_text(), "user configuration")
        return result

    def test_same_release_changed_magic_isolates_modules_before_systemd(self):
        self.marker.write_text("sha256:" + "a" * 64 + "\n")
        self.metadata.write_text("sha256:" + "b" * 64 + "\n")
        self.run_script()
        self.assertFalse(self.modules.exists())
        archive = self.rw / ("onekvm-kernel-module-overlays/A/" + "a" * 64 + ".0/modules/6.18-test/old.ko")
        self.assertEqual(archive.read_bytes(), b"old module")
        self.assertEqual(self.marker.read_text(), self.metadata.read_text())
        self.modules.mkdir(parents=True)
        (self.modules / "new.ko").write_bytes(b"new module")
        self.run_script()
        self.assertEqual((self.modules / "new.ko").read_bytes(), b"new module")

    def test_first_magic_quarantines_unlabelled_upper_without_guessing_its_abi(self):
        self.metadata.write_text("sha256:" + "b" * 64 + "\n")
        self.run_script()
        self.assertTrue((self.rw / "onekvm-kernel-module-overlays/A/unknown.0/modules/6.18-test/old.ko").is_file())

    def test_legacy_image_is_unchanged_and_malformed_metadata_fails_closed(self):
        self.run_script()
        self.assertTrue((self.modules / "old.ko").is_file())
        self.metadata.write_text("sha256:../../untrusted\n")
        self.run_script(success=False)
        self.assertTrue((self.modules / "old.ko").is_file())
        self.assertFalse(self.marker.exists())
