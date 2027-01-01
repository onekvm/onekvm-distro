import os
from pathlib import Path
import pty
import subprocess
import tempfile
import unittest


PROFILE = (Path(__file__).resolve().parents[2] / "meta-onekvm/recipes-core/base-files"
           "/files/20-onekvm-login-status.sh")


class LoginStatusTests(unittest.TestCase):
    def login(self, uid=0, filesystem="f2fs", installed=True, interactive=True, tty=True):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mounts = root / "mountinfo"
            mounts.write_text(f"28 27 179:4 /storage /mnt/storage rw - {filesystem} /dev/mmcblk0p4 ro\n")
            command = root / "kvmfs"
            if installed:
                command.write_text("#!/bin/sh\necho unexpected invocation\n")
                command.chmod(0o755)
            profile = PROFILE.read_text().replace("/usr/bin/kvmfs", str(command))
            profile = profile.replace("/proc/self/mountinfo", str(mounts))
            script = f"id() {{ echo {uid}; }}\n" + profile
            args = ["sh", "-ic" if interactive else "-c", script]
            if not tty:
                return subprocess.check_output(args, stderr=subprocess.DEVNULL, text=True)
            master, slave = pty.openpty()
            try:
                subprocess.run(args, stdout=slave, stderr=subprocess.DEVNULL, check=True)
                # A PTY can split the login output across multiple reads.
                os.write(slave, b"\0")
                output = bytearray()
                while not output.endswith(b"\0"):
                    output.extend(os.read(master, 4096))
                return output[:-1].decode()
            finally:
                os.close(slave)
                os.close(master)

    def test_storage_hint_follows_memory(self):
        lines = self.login().splitlines()
        memory = next(i for i, line in enumerate(lines) if line.startswith("  Memory:"))
        hint = "rootfs is read-only when idle. Run 'kvmfs rw' to edit, 'kvmfs auto' when done."
        self.assertLess(len(hint), 80)
        self.assertEqual(lines[memory + 1:], ["", f"\033[38;2;255;214;153m{hint}\033[0m"])
        self.assertNotIn("unexpected invocation", lines)

    def test_only_on_supported_root_terminals(self):
        for options in (dict(uid=1000), dict(installed=False), dict(filesystem="ext4")):
            output = self.login(**options)
            self.assertTrue(output.splitlines()[-1].startswith("  Memory:"))
            self.assertNotIn("kvmfs", output)
        self.assertEqual(self.login(interactive=False), "")
        self.assertEqual(self.login(tty=False), "")
