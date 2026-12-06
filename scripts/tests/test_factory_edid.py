from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
MACHINE = ROOT / "meta-onekvm-bsp/recipes-onekvm/onekvm-machine"
INC = MACHINE / "onekvm-machine-files.inc"
EDID_DIR = MACHINE / "machine/edid"
EDID = EDID_DIR / "1080p60.edid.bin"


def blocks(data):
    return [data[i:i + 128] for i in range(0, len(data), 128)]


def cta_data_blocks(cta):
    pos, end = 4, cta[2]
    while pos < end:
        tag, length = cta[pos] >> 5, cta[pos] & 0x1F
        yield tag, cta[pos + 1:pos + 1 + length]
        pos += 1 + length


class FactoryEdidTests(unittest.TestCase):
    def setUp(self):
        self.data = EDID.read_bytes()
        self.base, self.cta = blocks(self.data)

    def test_blocks_are_valid(self):
        self.assertEqual(len(self.data), 256)
        self.assertEqual(self.base[:8], bytes([0, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0]))
        self.assertEqual(self.base[126], 1)
        for block in (self.base, self.cta):
            self.assertEqual(sum(block) % 256, 0)

    def test_hdmi_sink_uses_edid_1_3(self):
        self.assertEqual((self.base[18], self.base[19]), (1, 3))
        self.assertEqual(self.base[8:12], bytes([0x3D, 0x76, 0x0C, 0x63]))

    def test_preferred_mode_is_1080p60(self):
        dtd = self.base[54:72]
        clock_khz = (dtd[0] | dtd[1] << 8) * 10
        width = dtd[2] | (dtd[4] >> 4) << 8
        height = dtd[5] | (dtd[7] >> 4) << 8
        self.assertEqual((width, height, clock_khz), (1920, 1080, 148500))
        self.assertEqual(self.cta[3] & 0x0F, 1)

    def test_nothing_needs_more_than_1080p60(self):
        svds = {}
        for tag, payload in cta_data_blocks(self.cta):
            if tag == 2:
                svds = {svd & 0x7F for svd in payload}
        # 1080p60, 720p60 and the mandatory 640x480p60.
        self.assertEqual(svds, {16, 4, 1})
        self.assertEqual(self.cta[2], 4 + sum(1 + len(p) for _, p in cta_data_blocks(self.cta)))
        self.assertTrue(all(byte == 0 for byte in self.cta[self.cta[2]:127]))
        ranges = self.base[90:108]
        self.assertEqual(ranges[3], 0xFD)
        self.assertEqual(ranges[9] * 10, 150)

    def test_advertises_two_channel_lpcm(self):
        audio = [p for tag, p in cta_data_blocks(self.cta) if tag == 1]
        self.assertEqual(audio, [bytes([0x09, 0x04, 0x07])])
        self.assertTrue(self.cta[3] & 0x40)


class FactoryEdidPackagingTests(unittest.TestCase):
    def test_shared_machine_files_install_both_presets(self):
        manifests = sorted(EDID_DIR.glob("*.list"))
        self.assertEqual(len(manifests), 4)
        for manifest in manifests:
            entries = {name: source for source, name in
                       (line.split() for line in manifest.read_text().splitlines())}
            for name in ("factory.edid.bin", "1080p60.edid.bin"):
                self.assertEqual(entries.get(name), EDID.name, manifest)

    def test_every_machine_package_uses_the_shared_files(self):
        recipes = sorted(ROOT.glob("meta-*/**/onekvm-machine-*.bb"))
        self.assertEqual(len(recipes), 4)
        machines = set()
        for recipe in recipes:
            text = recipe.read_text()
            self.assertIn("require recipes-onekvm/onekvm-machine/onekvm-machine-files.inc", text, recipe)
            machine = re.search(r'^ONEKVM_EDID_MACHINE = "(\w+)"$', text, re.MULTILINE)
            self.assertIsNotNone(machine, recipe)
            self.assertNotIn("${datadir}/onekvm/edid/presets", text, recipe)
            machines.add(machine[1])
        self.assertEqual(machines, {path.stem for path in EDID_DIR.glob("*.list")})

    def test_no_other_recipe_ships_a_factory_edid(self):
        # Two packages owning one path makes opkg refuse the upgrade.
        offenders = []
        for recipe in ROOT.glob("meta-*/**/*.b*"):
            if recipe.suffix in (".bb", ".bbappend") and re.search(r"(factory|1080p60)\.edid\.bin", recipe.read_text()):
                offenders.append(str(recipe.relative_to(ROOT)))
        for inc in ROOT.glob("meta-*/**/*.inc"):
            if inc != INC and re.search(r"(factory|1080p60)\.edid\.bin", inc.read_text()):
                offenders.append(str(inc.relative_to(ROOT)))
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
