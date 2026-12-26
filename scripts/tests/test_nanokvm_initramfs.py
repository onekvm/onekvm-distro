#!/usr/bin/env python3
"""Exercise the NanoKVM initramfs guard, including a cpio-only rebuild."""

from pathlib import Path
import re
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
APPEND = REPO / "meta-sipeed/meta-nanokvm/recipes-core/images/onekvm-initramfs.bbappend"
REQUIRED = ("init", "init.d/15-nanokvm-firstboot", "init.d/20-recovery")


class NanoKVMInitramfsTests(unittest.TestCase):
    def setUp(self):
        self.recipe = APPEND.read_text()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "image root"
        (self.root / "init.d").mkdir(parents=True)
        self.populate()

    def populate(self):
        for name in REQUIRED:
            path = self.root / name
            if path.is_dir():
                path.rmdir()
            path.write_text("#!/bin/sh\n")
            path.chmod(0o755)

    def test_rootfs_is_checked_and_retained_for_repacking(self):
        self.assertIn('RM_WORK_EXCLUDE:append:onekvm-nanokvm = " ${PN}"', self.recipe)
        self.assertRegex(self.recipe, r'ROOTFS_POSTPROCESS_COMMAND:append:onekvm-nanokvm'
                         r'\s*=\s*"[^"]*\bonekvm_check_nano_init\s*;')

    def repack(self):
        # Run the actual preamble. BitBake expands IMAGE_ROOTFS before execution.
        guard = re.search(r"^onekvm_check_nano_init\(\) \{.*?^\}", self.recipe, re.M | re.S)
        hook = re.search(r"^IMAGE_CMD:cpio:prepend:onekvm-nanokvm\(\) \{(.*?)^\}",
                         self.recipe, re.M | re.S)
        self.assertIsNotNone(guard)
        self.assertIsNotNone(hook)
        driver = 'bbfatal() { echo "$*" >&2; exit 42; }\n' + guard[0] + "\n" + hook[1]
        return subprocess.run(
            ["/bin/sh", "-ec", driver], env={"IMAGE_ROOTFS": str(self.root)},
            capture_output=True, text=True, timeout=5,
        )

    def test_complete_rootfs(self):
        result = self.repack()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_cleaned_rootfs(self):
        self.root.rename(self.root.with_name("previous"))
        result = self.repack()
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertIn("/init", result.stderr)

    def test_bad_entry_stops_repack(self):
        for name in REQUIRED:
            path = self.root / name
            for defect in ("missing", "directory", "empty", "not executable"):
                with self.subTest(name=name, defect=defect):
                    self.populate()
                    path.unlink()
                    if defect == "directory":
                        path.mkdir()
                    elif defect == "empty":
                        path.touch()
                        path.chmod(0o755)
                    elif defect == "not executable":
                        path.write_text("#!/bin/sh\n")
                        path.chmod(0o644)
                    result = self.repack()
                    self.assertEqual(result.returncode, 42, result.stderr)
                    self.assertIn("/" + name, result.stderr)


if __name__ == "__main__":
    unittest.main()
