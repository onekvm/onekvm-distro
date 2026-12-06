"""Check the generated EDID catalogues and their advertised timings."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_factory_edid import EDID_DIR, cta_data_blocks

sys.path.insert(0, str(EDID_DIR))
from edid_modes import RESERVED_PRODUCTS, RESOLUTIONS, catalogue


SPECIAL_MODES = {
    "sg200x": {"720p90": (1280, 720, 90), "1440p30": (2560, 1440, 30),
               "1620p30": (2880, 1620, 30)},
    "pro": {"720p60": (1280, 720, 60), "1080p120": (1920, 1080, 120),
            "1440p30": (2560, 1440, 30), "1440p60": (2560, 1440, 60),
            "2160p30": (3840, 2160, 30)},
    "picokvm": {},
    "go": {"720p60": (1280, 720, 60)},
}
RECEIVER_LIMITS = {
    "sg200x": (1, 1, 2880, 1620, 165000),
    "pro": (1, 1, 3840, 2160, 297000),
    # The TC358743 bridge feeds a 1920x1080 encoder on four CSI lanes.
    "picokvm": (640, 350, 1920, 1080, 165000),
    "go": (1280, 720, 1280, 720, 74250),
}
HIGH_REFRESH = {"sg200x", "pro"}
FACTORY_NAMES = {"1080p60.edid.bin", "factory.edid.bin"}
CTA_CLOCK_KHZ = {1: 25175, 4: 74250, 16: 148500, 63: 297000, 95: 297000}


def timing_fields(dtd):
    clock = int.from_bytes(dtd[:2], "little") * 10
    width, height = dtd[2] | (dtd[4] >> 4) << 8, dtd[5] | (dtd[7] >> 4) << 8
    hblank, vblank = dtd[3] | (dtd[4] & 15) << 8, dtd[6] | (dtd[7] & 15) << 8
    refresh = clock * 1000 / ((width + hblank) * (height + vblank))
    return clock, width, height, hblank, vblank, refresh


def manifest_entries(manifest):
    return [line.split() for line in manifest.read_text().splitlines()]


class EdidPresetTests(unittest.TestCase):
    def test_generator_recreates_all_presets_and_lists(self):
        referenced = set()
        for machine in SPECIAL_MODES:
            with self.subTest(machine=machine), tempfile.TemporaryDirectory() as tmp:
                subprocess.run([sys.executable, "-B", EDID_DIR / "generate-edid.py",
                                "--machine", machine, "--output", tmp], check=True)
                destination = Path(tmp)
                manifest = EDID_DIR / f"{machine}.list"
                sources = {source for source, _ in manifest_entries(manifest)}
                generated = {str(path.relative_to(destination))
                             for path in destination.rglob("*") if path.is_file()}
                self.assertEqual(generated, {manifest.name, *sources})
                for source in generated:
                    self.assertEqual((destination / source).read_bytes(),
                                     (EDID_DIR / source).read_bytes(), source)
                referenced.update(sources)

        stored = {str(path.relative_to(EDID_DIR)) for path in EDID_DIR.rglob("*.edid.bin")}
        self.assertEqual(referenced, stored)
        self.assertEqual(len(stored), len({(EDID_DIR / source).read_bytes() for source in stored}))

    def test_install_lists_select_expected_presets(self):
        lists = {}
        for machine, specials in SPECIAL_MODES.items():
            with self.subTest(machine=machine):
                entries = manifest_entries(EDID_DIR / f"{machine}.list")
                names = [name for _, name in entries]
                expected = FACTORY_NAMES | {f"{name}.edid.bin" for name in specials}
                if machine != "go":
                    expected.update(f"{w}x{h}p60.edid.bin" for w, h, _ in catalogue(machine))
                if machine in HIGH_REFRESH:
                    expected.add("1920x1080p90.edid.bin")
                self.assertEqual(names, sorted(expected))
                if machine in HIGH_REFRESH:
                    for aspect, sizes in RESOLUTIONS.items():
                        self.assertTrue(any(f"{w}x{h}p60.edid.bin" in names for w, h in sizes), aspect)
                lists[machine] = {name: source for source, name in entries}

        self.assertEqual(lists["pro"]["1440p30.edid.bin"], "pro/1440p30.edid.bin")
        self.assertEqual(lists["sg200x"]["1440p30.edid.bin"], "sg200x/1440p30.edid.bin")
        self.assertEqual(lists["pro"]["720p60.edid.bin"], lists["go"]["720p60.edid.bin"])

    def test_checksums_product_ids_and_preferred_modes(self):
        for machine, specials in SPECIAL_MODES.items():
            products = set()
            low_w, low_h, high_w, high_h, max_clock = RECEIVER_LIMITS[machine]
            for source, name in manifest_entries(EDID_DIR / f"{machine}.list"):
                if name in FACTORY_NAMES:
                    continue
                with self.subTest(machine=machine, preset=name):
                    data = (EDID_DIR / source).read_bytes()
                    self.assertEqual(len(data), 256)
                    self.assertEqual(data[:8], bytes.fromhex("00ffffffffffff00"))
                    self.assertEqual(data[126], 1)
                    self.assertEqual(data[128:130], b"\x02\x03")
                    self.assertEqual(data[131] & 0x8f, 0x80)
                    self.assertEqual(sum(data[:128]) % 256, 0)
                    self.assertEqual(sum(data[128:]) % 256, 0)
                    product = int.from_bytes(data[10:12], "little")
                    self.assertNotIn(product, RESERVED_PRODUCTS | products)
                    products.add(product)
                    self.check_tmds(data)

                    dtd = data[54:72]
                    clock, width, height, hblank, vblank, refresh = timing_fields(dtd)
                    mode = name.removesuffix(".edid.bin")
                    if mode in specials:
                        exp_w, exp_h, exp_refresh = specials[mode]
                        self.assertEqual((width, height), (exp_w, exp_h))
                        self.assertLess(abs(refresh - exp_refresh), 0.1)
                    else:
                        exp_refresh = 90 if machine in HIGH_REFRESH and clock == 222750 else 60
                        self.assertEqual(name, f"{width}x{height}p{exp_refresh}.edid.bin")
                        self.assertLess(abs(refresh - exp_refresh), 1)
                    self.assertTrue(low_w <= width <= high_w and low_h <= height <= high_h)
                    self.assertEqual((width % 2, height % 2), (0, 0))
                    hfront = dtd[8] | (dtd[11] >> 6) << 8
                    hsync = dtd[9] | ((dtd[11] >> 4) & 3) << 8
                    vfront = dtd[10] >> 4 | ((dtd[11] >> 2) & 3) << 4
                    vsync = (dtd[10] & 15) | (dtd[11] & 3) << 4
                    self.assertLessEqual(hfront + hsync, hblank)
                    self.assertLessEqual(vfront + vsync, vblank)
                    if name == "1920x1080p90.edid.bin":
                        self.assertAlmostEqual(refresh, 90, places=3)
                        self.assertEqual(clock, 222750)
                        self.assertGreaterEqual(data[96], 90)
                        self.assertGreaterEqual(data[99] * 10000, clock)
                        self.assertEqual(data[132:136], bytes((0x43, 16, 4, 1)))
                    else:
                        self.assertLessEqual(clock, max_clock)
                    if machine == "picokvm":
                        self.assertLessEqual(width * height * 60 * 16 * 110 // 100, 4 * 594_000_000)

    def check_tmds(self, data):
        cta = data[128:]
        end = cta[2]
        clocks = [int.from_bytes(data[i:i + 2], "little") * 10 for i in range(54, 126, 18)]
        clocks.extend(int.from_bytes(cta[i:i + 2], "little") * 10 for i in range(end, 109, 18))
        limits = []
        for tag, payload in cta_data_blocks(cta):
            if tag == 2:
                clocks.extend(CTA_CLOCK_KHZ[vic & 127] for vic in payload)
            elif tag == 3 and payload[:3] == bytes.fromhex("030c00"):
                self.assertGreaterEqual(len(payload), 7)
                limits.append(payload[6] * 5000)
        self.assertTrue(limits)
        for limit in limits:
            self.assertGreaterEqual(limit, max(clocks))


if __name__ == "__main__":
    unittest.main()
