import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest


INDEXER = Path(__file__).resolve().parents[1] / "x86/make-opkg-index.py"


class MakeOpkgIndexTests(unittest.TestCase):
    def package(self, feed, name, compression, control_path):
        control = f"Package: {name}\nVersion: 1\nDescription: First line\n second line\n"
        data = control.encode()
        archive_path = feed / f"control.tar.{compression}"
        with tarfile.open(archive_path, "w" if compression == "zst" else f"w:{compression}") as archive:
            member = tarfile.TarInfo(control_path)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        if compression == "zst":
            archive_path.write_bytes(subprocess.check_output(["zstd", "-qc", archive_path]))
        package = feed / f"{name}_1_all.ipk"
        version = feed / "debian-binary"
        version.write_text("2.0\n")
        subprocess.run(["ar", "rc", package, version, archive_path], check=True)
        return (
            f"{control}Filename: {package.name}\nSize: {package.stat().st_size}\n"
            f"SHA256sum: {hashlib.sha256(package.read_bytes()).hexdigest()}\n\n"
        )

    def test_index_orders_ipks_and_includes_opkg_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            feed = Path(temp)
            last = self.package(feed, "zeta", "gz", "./control")
            first = self.package(feed, "alpha", "xz", "control")
            output = feed / "Packages"
            subprocess.run([sys.executable, INDEXER, feed, output], check=True)
            self.assertEqual(output.read_text(), first + last)

    @unittest.skipUnless(shutil.which("zstd"), "requires zstd")
    def test_zstd_control_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            feed = Path(temp)
            expected = self.package(feed, "compressed", "zst", "./control")
            output = feed / "Packages"
            subprocess.run([sys.executable, INDEXER, feed, output], check=True)
            self.assertEqual(output.read_text(), expected)
