"""NanoKVM bootchooser: slot switches keep uEnv.txt valid and move old boot arguments."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CHOOSER = ROOT / "meta-sipeed/meta-nanokvm/recipes-core/rauc/files/onekvm-nanokvm-bootchooser"
BUILDER = ROOT / "meta-sipeed/meta-nanokvm/recipes-core/images/onekvm-nanokvm-image-builder_1.0.bb"
OLD_ARGS = ("earlycon=sbi loglevel=7 riscv.fwsz=0x80000 systemd.show_status=yes panic=10 "
            "overlayrootrwdev=/dev/mmcblk0p4 overlayrootfsflags=noatime")
SDBOOT = ("mmc dev 0; fatload mmc 0:1 ${uImage_addr} ${bootfile}; if test $? -eq 0; then "
          "setenv bootargs ${reserved_mem} ${root} ${mtdparts} console=${consoledev},${baudrate} "
          "${othbootargs}; bootm ${uImage_addr}#config-sg2002_licheervnano_sd; fi")


def image_args():
    return re.search(r"^othbootargs=(.*)$", BUILDER.read_text(), re.M).group(1)


class NanoKvmBootchooserTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.boot = Path(temp.name)
        (self.boot / "build-id-a").write_text("0.2.0-onekvm-nanokvm-r47\n")
        (self.boot / "build-id-b").write_text("0.3.6-onekvm-nanokvm-r1\n")

    def write_env(self, othbootargs, slot="A"):
        root = "/dev/mmcblk0p2" if slot == "A" else "/dev/mmcblk0p3"
        (self.boot / "uEnv.txt").write_bytes((
            f"boot_slot={slot}\nbootfile={'boot.sd' if slot == 'A' else 'boot-b.itb'}\n"
            f"root=root={root} rootfstype=squashfs ro rootwait rauc.slot={slot} "
            "onekvm.build-id=0.2.0-onekvm-nanokvm-r47\n"
            "rauc_state_A=good\nrauc_state_B=good\n"
            f"othbootargs={othbootargs}\nsdboot={SDBOOT}\n").encode() + b"\0")

    def chooser(self, *args):
        return subprocess.run(["sh", str(CHOOSER), *args], capture_output=True, text=True, check=True,
                              env=dict(os.environ, ONEKVM_BOOT_DIR=str(self.boot)))

    def env(self):
        data = (self.boot / "uEnv.txt").read_bytes()
        self.assertTrue(data.endswith(b"\n\0"))
        return dict(line.split("=", 1) for line in data[:-1].decode().splitlines())

    def test_update_moves_old_console_defaults_to_the_image_defaults(self):
        self.write_env(OLD_ARGS)
        self.chooser("set-primary", "B")
        env = self.env()
        self.assertEqual(env["othbootargs"], image_args())
        self.assertEqual(env["boot_slot"], "B")
        self.assertEqual(env["root"], "root=/dev/mmcblk0p3 rootfstype=squashfs ro rootwait rauc.slot=B "
                                      "onekvm.build-id=0.3.6-onekvm-nanokvm-r1")
        self.assertEqual(env["sdboot"], SDBOOT)
        # Switching back, or a later state change, leaves them unchanged.
        self.chooser("set-primary", "A")
        self.chooser("set-state", "B", "bad")
        self.assertEqual(self.env()["othbootargs"], image_args())
        self.assertEqual(self.chooser("get-primary").stdout, "A\n")

    def test_installer_token_and_extra_arguments_are_kept(self):
        self.write_env(OLD_ARGS + " onekvm.installer=abc123")
        self.chooser("set-primary", "B")
        self.assertEqual(self.env()["othbootargs"], image_args() + " onekvm.installer=abc123")

    def test_changed_or_current_arguments_are_left_alone(self):
        for args in [OLD_ARGS.replace("loglevel=7", "loglevel=8"),
                     OLD_ARGS.replace("systemd.show_status=yes", "systemd.show_status=no"),
                     image_args(),
                     OLD_ARGS.replace("panic=10", "systemd.tty.rows.console=50 panic=10")
                     .replace("loglevel=7", "loglevel=4")]:
            with self.subTest(args=args):
                self.write_env(args)
                self.chooser("set-primary", "B")
                self.assertEqual(self.env()["othbootargs"], args)

    def test_existing_console_size_is_kept_when_moving_defaults(self):
        args = OLD_ARGS.replace("panic=10", "systemd.tty.columns.console=132 panic=10")
        self.write_env(args)
        self.chooser("set-primary", "B")
        self.assertEqual(self.env()["othbootargs"],
                         args.replace("loglevel=7", "loglevel=4")
                         .replace("systemd.show_status=yes", "systemd.show_status=auto"))

    def test_glob_characters_are_not_expanded(self):
        (self.boot / "panic=10").write_text("")
        args = OLD_ARGS.replace("panic=10", "panic=1*")
        self.write_env(args)
        self.chooser("set-primary", "B")
        self.assertIn(" panic=1* ", self.env()["othbootargs"])


if __name__ == "__main__":
    unittest.main()
