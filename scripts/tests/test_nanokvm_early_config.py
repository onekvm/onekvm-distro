import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest


SCRIPT = (Path(__file__).resolve().parents[2] / "meta-sipeed/meta-nanokvm/recipes-onekvm"
          "/device/files/boot-tuning/prepare-onekvm-device-nanokvm-config")


class EarlyConfigTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.etc = root / "etc/onekvm"
        self.etc.mkdir(parents=True)
        storage = root / "storage"
        self.config = storage / "config"
        self.marker = storage / ".etc-migrated"
        self.extensions = self.config / "extensions"
        self.script = SCRIPT.read_text().replace("/mnt/storage/onekvm", str(storage)).replace(
            "/etc/onekvm", str(self.etc))

    def boot(self):
        subprocess.run(["sh", "-eu", "-c", self.script], check=True)

    def test_first_boot_repair_and_unchanged_boot(self):
        (self.etc / "settings").write_text("saved")
        self.boot()
        self.assertTrue(self.marker.is_file())
        self.assertEqual(self.etc.readlink(), self.config)
        self.assertEqual((self.config / "settings").read_text(), "saved")
        self.assertEqual(stat.S_IMODE(self.extensions.stat().st_mode), 0o700)

        self.etc.unlink()
        self.etc.symlink_to("dangling")
        self.extensions.chmod(0o2750)
        self.boot()
        self.assertEqual(self.etc.readlink(), self.config)
        self.assertEqual((self.config / "settings").read_text(), "saved")
        self.assertEqual(stat.S_IMODE(self.extensions.stat().st_mode), 0o700)

        paths = (self.etc, self.marker, self.config, self.extensions)
        stamps = [p.lstat().st_ctime_ns for p in paths]
        self.boot()
        self.assertEqual([p.lstat().st_ctime_ns for p in paths], stamps)

    def test_existing_link_without_marker(self):
        self.config.mkdir(parents=True)
        self.etc.rmdir()
        self.etc.symlink_to(os.path.relpath(self.config, self.etc.parent))
        before = self.etc.lstat().st_ctime_ns
        self.boot()
        self.assertEqual(self.etc.lstat().st_ctime_ns, before)
        self.assertTrue(self.marker.is_file())
        self.assertEqual(stat.S_IMODE(self.extensions.stat().st_mode), 0o700)


if __name__ == "__main__":
    unittest.main()
