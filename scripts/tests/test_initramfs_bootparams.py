#!/usr/bin/env python3
"""Verify the initramfs parameter contract without external parser commands."""

from pathlib import Path
import subprocess
import unittest


REPO = Path(__file__).resolve().parents[2]
PARSER = REPO / "meta-onekvm/recipes-core/initrdscripts/initramfs-framework/onekvm-bootparams"
DRIVER = r'''
. "$1"
onekvm_parse_bootparams "$2"
shift 2
for name do
    eval 'value=${bootparam_'"$name"'-__unset__}'
    printf '%s\000' "$value"
done
'''


class InitramfsBootparamsTests(unittest.TestCase):
    def parse(self, commandline, *names):
        result = subprocess.run(
            ["/bin/sh", "-c", DRIVER, "bootparams-test", str(PARSER), commandline, *names],
            env={"PATH": "/no-external-commands"}, capture_output=True, check=True,
            timeout=5,
        )
        self.assertEqual(result.stderr, b"")
        return result.stdout.decode().split("\0")[:-1]

    def test_current_nanokvm_boot_parameters(self):
        commandline = (
            "root=/dev/mmcblk0p2 rootfstype=squashfs ro rootwait rauc.slot=A "
            "onekvm.build-id=0.2.0-onekvm-nanokvm-r16 console=ttyS0,115200 "
            "earlycon=sbi loglevel=4 riscv.fwsz=0x80000 systemd.show_status=auto "
            "systemd.tty.term.console=vt220 systemd.tty.rows.console=24 "
            "systemd.tty.columns.console=80 "
            "panic=10 overlayrootrwdev=/dev/mmcblk0p4 overlayrootfsflags=noatime"
        )
        self.assertEqual(
            self.parse(commandline, "root", "rootfstype", "ro", "rootwait", "rauc_slot",
                       "onekvm_build_id", "console", "overlayrootrwdev", "missing"),
            ["/dev/mmcblk0p2", "squashfs", "true", "true", "A",
             "0.2.0-onekvm-nanokvm-r16", "ttyS0,115200", "/dev/mmcblk0p4", "__unset__"],
        )

    def test_multiple_dots_and_hyphens_in_parameter_names(self):
        self.assertEqual(self.parse("rd.luks.uuid=abc one-kvm.boot-mode=recovery",
                                    "rd_luks_uuid", "one_kvm_boot_mode"), ["abc", "recovery"])

    def test_quoted_values_with_spaces(self):
        self.assertEqual(self.parse('label="OneKVM recovery image" next=ready', "label", "next"),
                         ["OneKVM recovery image", "ready"])

    def test_quoted_single_tokens_and_empty_values(self):
        self.assertEqual(self.parse('a="value" b="" c= flag', "a", "b", "c", "flag"),
                         ["value", "", "", "true"])

    def test_values_preserve_equals_and_punctuation(self):
        self.assertEqual(self.parse("root=PARTUUID=4f4b564d-02 flags=rw,noatime path=/a-b/c.d",
                                    "root", "flags", "path"),
                         ["PARTUUID=4f4b564d-02", "rw,noatime", "/a-b/c.d"])

    def test_later_values_replace_earlier_values(self):
        self.assertEqual(self.parse("root=/dev/old root=PARTLABEL=rootfs_b", "root"),
                         ["PARTLABEL=rootfs_b"])

    def test_empty_command_line(self):
        self.assertEqual(self.parse("", "root"), ["__unset__"])


if __name__ == "__main__":
    unittest.main()
