"""Exercise the bytes consumed by the boot slot without device-mapper privileges."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "meta-onekvm/lib"))
from onekvm import verity


class RootVerityTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.image = Path(work.name) / "slot"
        self.metadata = self.image.with_suffix(".verity")

    @unittest.skipUnless(shutil.which("veritysetup"), "requires cryptsetup-bin")
    def test_assembled_offsets_reproducibility_and_capacity(self):
        # Just past a tree fan-out boundary, with a short final block.
        data = bytes(range(256)) * 2048 + b"end"
        first = None
        for _ in range(2):
            self.image.write_bytes(data)
            verity.protect(self.image, self.metadata, 134 * 4096)
            header, count, digest = self.metadata.read_text().split()
            self.assertEqual((header, count), ("v1", "129"))
            self.assertEqual(self.image.stat().st_size, 134 * 4096)
            actual = self.image.read_bytes()
            self.assertEqual(actual[:len(data)], data)
            if first is not None:
                self.assertEqual(actual, first)
            first = actual
        with self.image.open("r+b") as stream:
            stream.write(b"wrong")
        result = subprocess.run(["veritysetup", "verify", str(self.image), str(self.image),
                                 digest, "--no-superblock", "--salt=-", "--hash=sha256",
                                 "--data-blocks=129", "--hash-offset=528384",
                                 "--data-block-size=4096", "--hash-block-size=4096"],
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.image.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "slot holds"):
            verity.protect(self.image, self.metadata, 133 * 4096)

    @unittest.skipUnless(all(shutil.which(cmd) for cmd in ("dtc", "fdtput", "fdtget")),
                         "requires dtc")
    def test_bind_boot_metadata(self):
        subprocess.run(["dtc", "-I", "dts", "-O", "dtb", "-o", str(self.image)],
                       input=b"/dts-v1/; / { };", check=True)
        value = "v1 129 " + "ab" * 32
        self.metadata.write_text(value + "\n")
        verity.bind_dtb(self.image, self.metadata)
        self.assertEqual(subprocess.check_output(
            ["fdtget", "-t", "s", str(self.image), "/", "onekvm,root-verity"],
            text=True).strip(), value)
        self.metadata.write_text("v1 129 invalid\n")
        with self.assertRaises(ValueError):
            verity.bind_dtb(self.image, self.metadata)


if __name__ == "__main__":
    unittest.main()
