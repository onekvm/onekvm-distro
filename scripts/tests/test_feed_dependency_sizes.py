"""Feed enrichment must cover the same dependency types opkg installs."""
import importlib.util
import io
import tempfile
import tarfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "enrich", Path(__file__).resolve().parents[1] / "enrich-extension-icons.py"
)
enrich = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(enrich)


class DependencySizes(unittest.TestCase):
    def test_closure_includes_recommendations_libraries_alternatives_and_providers(self):
        records = [
            {"Package": "onekvm-extension-wireguard", "Recommends": "wireguard-tools, kernel-module-wireguard"},
            {"Package": "wireguard-tools", "Depends": "bash, libextra | other"},
            {"Package": "modules", "Provides": "kernel-module-wireguard", "Depends": "libextra"},
            {"Package": "libextra", "Depends": "wireguard-tools"},
            {"Package": "other"}, {"Package": "bash"}, {"Package": "unrelated"},
        ]
        names = enrich.needed_packages(records)
        self.assertTrue({"wireguard-tools", "modules", "libextra", "other", "bash"} <= names)
        self.assertNotIn("unrelated", names)

    def test_published_unpacked_size_comes_from_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = io.BytesIO()
            with tarfile.open(fileobj=payload, mode="w:gz") as archive:
                entry = tarfile.TarInfo("usr/bin/tool")
                entry.size = 8192
                archive.addfile(entry, io.BytesIO(b"x" * entry.size))
            data = payload.getvalue()
            header = f"{'data.tar.gz/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode()
            (root / "tool.ipk").write_bytes(b"!<arch>\n" + header + data + (b"\n" if len(data) % 2 else b""))
            fields = [{"Package": "tool", "Filename": "tool.ipk", "Size": "100"}]
            self.assertEqual(enrich.enrich_directory(root, fields, {"tool"}), 1)
            self.assertEqual(enrich.parse_packages((root / "Packages").read_text())[0]["Installed-Size"], "8192")


if __name__ == "__main__":
    unittest.main()
