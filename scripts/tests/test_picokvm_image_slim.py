from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]
PICOKVM = ROOT / "meta-luckfox/meta-picokvm"


def assignment_words(path, variable):
    match = re.search(rf'^{re.escape(variable)}\s*=\s*"([^"]*)"', path.read_text(), re.M)
    if match is None:
        raise AssertionError(f"Missing assignment: {variable}")
    return set(match.group(1).replace("\\\n", " ").split())


class PicoKVMTimezoneTests(unittest.TestCase):
    def test_all_standard_timezone_packages_remain_explicit_dependencies(self):
        path = PICOKVM / "recipes-core/packagegroups/packagegroup-onekvm.bbappend"
        additions = assignment_words(path, "RDEPENDS:${PN}:append:onekvm-picokvm")
        regions = {
            "core", "africa", "americas", "antarctica", "arctic", "asia",
            "atlantic", "australia", "europe", "misc", "pacific",
        }
        self.assertEqual(
            {name for name in additions if name.startswith("tzdata")},
            {f"tzdata-{region}" for region in regions},
        )
        self.assertIn("tzdata", assignment_words(path, "RDEPENDS:${PN}:remove:onekvm-picokvm"))

    def test_shared_profile_keeps_the_full_timezone_default(self):
        path = ROOT / "meta-onekvm-bsp/recipes-core/packagegroups/packagegroup-onekvm.bbappend"
        self.assertIn("tzdata", assignment_words(path, "RDEPENDS:${PN}:append:onekvm-low-memory"))


class PicoKVMOptionalToolsTests(unittest.TestCase):
    def test_optional_tools_are_filtered_only_for_picokvm_images(self):
        path = PICOKVM / "recipes-core/images/onekvm-image.inc"
        blocked = assignment_words(path, "BAD_RECOMMENDATIONS:append:onekvm-picokvm")
        self.assertTrue({
            "gpgme-tool", "util-linux-chcpu", "util-linux-chmem",
            "util-linux-coresched", "util-linux-lsmem",
            "util-linux-readprofile", "util-linux-rfkill",
        }.issubset(blocked))
        self.assertTrue({
            "gpgme", "gnupg-gpg", "systemd-container", "util-linux-mount",
            "util-linux-flock", "util-linux-losetup", "util-linux-mkswap",
            "util-linux-zramctl", "onekvm-device-screen-display",
            "onekvm-l10n-zh", "onekvm-l10n-zh-tw",
        }.isdisjoint(blocked))
        self.assertNotIn("NO_RECOMMENDATIONS", path.read_text())

    def test_sd_image_loads_the_picokvm_policy(self):
        path = PICOKVM / "recipes-core/images/onekvm-picokvm-image.bb"
        self.assertIn("require recipes-core/images/onekvm-image.inc", path.read_text())
        self.assertIn("require recipes-core/images/onekvm-low-memory-image.inc", path.read_text())



class PicoKVMRootSlotTests(unittest.TestCase):
    def test_slot_root_is_read_only_below_the_userdata_overlay(self):
        image = (PICOKVM / "recipes-core/images/onekvm-picokvm-image.bb").read_text()
        self.assertIn('IMAGE_FSTYPES = "squashfs"', image)
        self.assertIn("inherit onekvm-device-root", image)
        self.assertNotIn("ONEKVM_ROOT_OVERLAY", image)
        self.assertNotIn("IMAGE_ROOTFS_SIZE", image)
        root = (ROOT / "meta-onekvm-bsp/classes/onekvm-device-root.bbclass").read_text()
        self.assertIn('ONEKVM_ROOT_OVERLAY ?= "1"', root)
        self.assertIn("overlay / overlay rw 0 0", root)
        sd = (PICOKVM / "recipes-core/images/onekvm-picokvm-sd_1.0.bb").read_text()
        self.assertIn("onekvm-picokvm-image-${MACHINE}.rootfs.squashfs", sd)
        self.assertNotIn("rootfs.ext4", sd)

    def test_initramfs_carries_the_shared_overlay_refresh(self):
        init = (ROOT / "meta-onekvm-bsp/recipes-core/initramfs/onekvm-board-init.inc").read_text()
        self.assertIn("require recipes-core/initramfs/onekvm-board-init.inc",
                      (PICOKVM / "recipes-onekvm/onekvm-machine-picokvm/onekvm-picokvm-init_1.0.bb").read_text())
        for script in ("initramfs-kernel-overlay", "initramfs-image-overlay"):
            self.assertIn(f"${{nonarch_libdir}}/onekvm/{script}", init)
        self.assertIn("attr", assignment_words(
            PICOKVM / "recipes-onekvm/onekvm-machine-picokvm/onekvm-picokvm-init_1.0.bb", "RDEPENDS:${PN}"))

if __name__ == "__main__":
    unittest.main()
