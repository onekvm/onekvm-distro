"""Package icons stay small in builds and in published feeds."""
import base64
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "meta-onekvm/lib"))
from onekvm.extension import onekvm_extension_icon_problem

SPEC = importlib.util.spec_from_file_location("enrich", ROOT / "enrich-extension-icons.py")
enrich = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(enrich)


def png(width, height, size=64):
    header = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + width.to_bytes(4, "big") + height.to_bytes(4, "big")
    return header + b"\0" * max(0, size - len(header))


def webp_lossless(width, height):
    bits = (width - 1) | (height - 1) << 14
    return b"RIFF\0\0\0\0WEBPVP8L\0\0\0\0\x2f" + bits.to_bytes(4, "little")


class IconLimits(unittest.TestCase):
    def test_feed_accepts_small_icons_only(self):
        self.assertTrue(enrich.icon_fits(".png", png(96, 96)))
        self.assertFalse(enrich.icon_fits(".png", png(256, 256)))
        self.assertFalse(enrich.icon_fits(".png", png(64, 64, enrich.MAX_ICON_BYTES + 1)))
        self.assertTrue(enrich.icon_fits(".webp", webp_lossless(128, 64)))
        self.assertFalse(enrich.icon_fits(".webp", webp_lossless(129, 64)))
        self.assertTrue(enrich.icon_fits(".svg", b"<svg/>"))
        self.assertFalse(enrich.icon_fits(".svg", b" " * (enrich.MAX_ICON_BYTES + 1)))

    def test_feed_drops_oversized_published_icons(self):
        small = "data:image/png;base64," + base64.b64encode(png(64, 64)).decode()
        large = "data:image/png;base64," + base64.b64encode(png(291, 291)).decode()
        self.assertTrue(enrich.icon_field_fits(small))
        self.assertFalse(enrich.icon_field_fits(large))
        self.assertFalse(enrich.icon_field_fits("data:text/plain;base64,AAAA"))

    def test_build_names_the_broken_limit(self):
        problem = onekvm_extension_icon_problem
        with tempfile.TemporaryDirectory() as tmp:
            def write(name, content):
                path = os.path.join(tmp, name)
                Path(path).write_bytes(content)
                return path

            self.assertEqual(problem(write("ok.png", png(96, 96))), "")
            self.assertEqual(problem(write("ok.svg", b"<svg/>")), "")
            self.assertIn("291x291 px", problem(write("big.png", png(291, 291))))
            self.assertIn("16 KiB", problem(write("heavy.png", png(64, 64, 16 * 1024 + 1))))
            self.assertIn("not a readable", problem(write("fake.png", b"<svg/>")))
            self.assertIn("129x64 px", problem(write("wide.webp", webp_lossless(129, 64))))


if __name__ == "__main__":
    unittest.main()
