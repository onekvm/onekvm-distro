import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest


SCRIPT = (Path(__file__).resolve().parents[2] / "meta-sipeed/meta-nanokvm/recipes-onekvm"
          "/device/files/boot-tuning/prepare-onekvm-device-nanokvm-config")


class TimesyncTests(unittest.TestCase):
    def test_read_only_keeps_clock_in_runtime_until_writable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = SCRIPT.with_name("onekvm-timesync-clock").read_text()
            for path, name in (
                ("/run/onekvm-timesync-clock", "run"),
                ("/var/lib/systemd/timesync/clock", "saved"),
                ("/mnt/storage/onekvm/userdata-write-policy", "policy"),
                ("/usr/share/onekvm/userdata-write-protocol", "protocol"),
                ("/usr/bin/onekvm-extension-host", "host"),
            ):
                script = script.replace(path, str(root / name))
            save = root / "save"
            save.write_text(script)
            save.chmod(0o755)
            (root / "run").mkdir()
            (root / "run/clock").touch()
            (root / "protocol").touch()
            (root / "policy").write_text("ro\n")
            subprocess.run([save, "save"], check=True)
            self.assertFalse((root / "saved").exists())
            (root / "policy").write_text("auto\n")
            host = root / "host"
            host.write_text('#!/bin/sh\n[ "$1" = storage-with-write ] || exit 1\nshift\nexec "$@"\n')
            host.chmod(0o755)
            subprocess.run([save, "save"], check=True)
            self.assertEqual((root / "saved").stat().st_mtime_ns, (root / "run/clock").stat().st_mtime_ns)
            host.unlink()
            subprocess.run([save, "save"], check=True)
            # Recheck the timestamps after obtaining the write lease. A newer
            # stamp may have been saved by another writer while we waited.
            saved = root / "saved"
            newer = saved.stat().st_mtime_ns + 2_000_000_000
            os.utime(saved, ns=(newer, newer))
            subprocess.run([save, "save-window"], check=True)
            self.assertEqual(saved.stat().st_mtime_ns, newer)
            (root / "run/clock").unlink()
            subprocess.run([save, "save-window"], check=True)
            self.assertEqual(saved.stat().st_mtime_ns, newer)


class SystemStateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        self.script = root / "state"
        script = SCRIPT.with_name("onekvm-system-state").read_text()
        for original, local in (
            ("/run/onekvm-system-state", "run"),
            ("/var/lib/systemd", "disk"),
            ("/mnt/storage/onekvm/userdata-write-policy", "policy"),
            ("/usr/share/onekvm/userdata-write-protocol", "protocol"),
            ("/usr/bin/onekvm-extension-host", "host"),
        ):
            script = script.replace(original, str(root / local))
        # Exercise the state transitions without changing test runner credentials.
        script = script.replace("install -d -m0755 -o \"$owner\" -g \"$owner\"", "mkdir -p")
        script = script.replace('/usr/bin/setpriv --reuid="$owner" --regid="$owner" --clear-groups ', '')
        self.script.write_text(script)
        self.script.chmod(0o755)
        (root / "protocol").touch()
        (root / "host").write_text("""#!/bin/sh
set -eu
test "$1" = storage-with-write
shift
test "$ALLOW" = yes || exit 73
exec "$@"
""")
        (root / "host").chmod(0o755)

    def invoke(self, action, kind, allow="yes"):
        return subprocess.run([self.script, action, kind],
                              env=dict(os.environ, ALLOW=allow)).returncode

    def test_restore_and_save(self):
        for kind, path in [("network", "network/dhcp-server-lease/usb0"), ("rfkill", "rfkill/wlan")]:
            with self.subTest(kind=kind):
                disk = self.root / "disk" / path
                live = self.root / "run" / path
                disk.parent.mkdir(parents=True)
                disk.write_text("old")
                self.assertEqual(self.invoke("prepare", kind), 0)
                self.assertEqual(live.read_text(), "old")
                live.write_text("new")
                self.assertEqual(self.invoke("save", kind, "no"), 73)
                self.assertEqual(disk.read_text(), "old")
                (self.root / "policy").write_text("ro\n")
                self.assertEqual(self.invoke("save", kind, "no"), 0)
                self.assertEqual(disk.read_text(), "old")
                (self.root / "policy").write_text("auto\n")
                self.assertEqual(self.invoke("save", kind), 0)
                self.assertEqual(disk.read_text(), "new")
                stamp = disk.stat().st_ino
                self.assertEqual(self.invoke("save", kind), 0)
                self.assertEqual(disk.stat().st_ino, stamp)
                live.unlink()
                self.assertEqual(self.invoke("save", kind), 0)
                self.assertEqual(disk.exists(), kind == "rfkill")

    def test_untrusted_entries_and_invalid_kind(self):
        self.assertNotEqual(self.invoke("prepare", "../other"), 0)
        self.assertEqual(self.invoke("prepare", "network"), 0)
        target = self.root / "run/network/dhcp-server-lease/usb0"
        target.symlink_to(self.script)
        self.assertEqual(self.invoke("save", "network"), 0)
        self.assertFalse((self.root / "disk/network/dhcp-server-lease/usb0").exists())

    def test_refuse_redirected_state_root(self):
        alternate = self.root / "alternate"
        alternate.mkdir()
        (self.root / "disk").mkdir()
        (self.root / "disk/network").symlink_to(alternate)
        self.assertNotEqual(self.invoke("prepare", "network"), 0)
        self.assertNotEqual(self.invoke("save", "network"), 0)
        self.assertEqual(list(alternate.iterdir()), [])


class DropbearKeyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.marker = root / "protocol"
        self.directory = root / "host keys"
        self.key = self.directory / "dropbear_rsa_host_key"
        self.generator = root / "generate"
        script = SCRIPT.with_name("onekvm-dropbearkey").read_text()
        script = script.replace("/usr/share/onekvm/userdata-write-protocol", str(self.marker))
        script = script.replace("/usr/bin/onekvm-extension-host", str(root / "host"))
        script = script.replace("/usr/sbin/dropbearkey", str(root / "keygen"))
        self.generator.write_text(script)
        (root / "host").write_text("""#!/bin/sh
set -eu
test "$1" = storage-with-write
shift
test ! -e "$DROPBEAR_RSAKEY_DIR"
test "$ALLOW" = yes || exit 73
export LEASE=held
exec "$@"
""")
        (root / "keygen").write_text("""#!/bin/sh
set -eu
test "$1" = -t && test "$2" = rsa && test "$3" = -f || exit 1
printf '%s\\n' "$LEASE" "$5" "$6" > "$4"
""")
        for name in ("generate", "host", "keygen"):
            (root / name).chmod(0o755)

    def generate(self, allow):
        return subprocess.run(
            [self.generator, "generate", "-s", "3072"],
            env=dict(os.environ, DROPBEAR_RSAKEY_DIR=str(self.directory), ALLOW=allow, LEASE="none"),
        ).returncode

    def test_key_directory_and_key_require_the_same_write_window(self):
        self.marker.touch()
        self.assertEqual(self.generate("no"), 73)
        self.assertFalse(self.directory.exists())
        self.assertEqual(self.generate("yes"), 0)
        self.assertEqual(self.key.read_text().splitlines(), ["held", "-s", "3072"])

    def test_legacy_images_need_no_broker(self):
        self.assertEqual(self.generate("no"), 0)
        self.assertEqual(self.key.read_text().splitlines(), ["none", "-s", "3072"])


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
