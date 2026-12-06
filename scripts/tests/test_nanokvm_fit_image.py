#!/usr/bin/env python3
"""Check boot-image framing, payload integrity and the bootloader load window."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "meta-sipeed/meta-nanokvm/recipes-bsp/boot/onekvm-nanokvm-boot-image/oe-nanokvm-fit-image.sh"
TOOLS = {name: os.environ.get(variable) or shutil.which(name) for name, variable in [
    ("lz4", "LZ4_BIN"), ("mkimage", "MKIMAGE"),
    ("dumpimage", "DUMPIMAGE"), ("dtc", "DTC"),
]}


@unittest.skipUnless(all(TOOLS.values()), "requires lz4, mkimage, dumpimage and dtc")
class NanoKVMFitTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.kernel = self.root / "Image"
        self.kernel.write_bytes(bytes(range(256)) * 8192)
        self.ramdisk = self.root / "initramfs.cpio.lz4"
        self.ramdisk_bytes = b"synthetic initramfs payload\n" * 4096
        self.ramdisk.write_bytes(self.run_tool("lz4", "-12", "-l", "-c", input=self.ramdisk_bytes).stdout)
        self.dtb = self.root / "board.dtb"
        self.run_tool("dtc", "-I", "dts", "-O", "dtb", "-o", str(self.dtb),
                      input=b'/dts-v1/; / { compatible = "onekvm,test"; };\n')
        self.env = {**os.environ, **{
            variable: TOOLS[name] for name, variable in [
                ("lz4", "LZ4_BIN"), ("mkimage", "MKIMAGE"),
                ("dumpimage", "DUMPIMAGE"), ("dtc", "DTC"),
            ]
        }}

    def run_tool(self, name, *args, **kwargs):
        return subprocess.run([TOOLS[name], *args], capture_output=True,
                              check=True, timeout=30, **kwargs)

    def build(self, slot):
        output = self.root / f"boot-{slot}.itb"
        result = subprocess.run([
            "sh", str(SCRIPT), str(output), str(self.kernel), str(self.ramdisk),
            str(self.dtb), slot, f"4f4b564d-0{2 if slot == 'A' else 3}", "test-build",
        ], env=self.env, capture_output=True, text=True, timeout=45)
        return output, result

    def test_both_slots_preserve_payloads_and_use_decoder_specific_lz4(self):
        for slot in ["A", "B"]:
            with self.subTest(slot=slot):
                output, result = self.build(slot)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                listing = Path(str(output) + ".list").read_text()
                self.assertIn("lz4 compressed", listing)
                self.assertIn("Load Address: 0x80200000", listing)
                self.assertIn(f"slot {slot}", listing)
                extracted = []
                for index in range(3):
                    path = self.root / f"extracted-{slot}-{index}"
                    self.run_tool("dumpimage", "-T", "flat_dt", "-p", str(index),
                                  "-o", str(path), str(output))
                    extracted.append(path.read_bytes())
                self.assertEqual(extracted[0][:4], bytes.fromhex("04224d18"))
                self.assertEqual(extracted[1][:4], bytes.fromhex("02214c18"))
                self.assertEqual(self.run_tool("lz4", "-d", "-c", input=extracted[0]).stdout,
                                 self.kernel.read_bytes())
                self.assertEqual(self.run_tool("lz4", "-d", "-c", input=extracted[1]).stdout,
                                 self.ramdisk_bytes)
                self.assertEqual(extracted[2], self.dtb.read_bytes())

    def test_incompressible_payload_exceeding_boot_window_is_rejected(self):
        self.kernel.write_bytes(os.urandom(16 * 1024 * 1024))
        _, result = self.build("A")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FIT exceeds the 16 MiB", result.stderr)


if __name__ == "__main__":
    unittest.main()
