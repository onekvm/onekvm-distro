"""Low-memory udev: every coldplug pass waits until udevd has processed its events.

udevd stops as soon as onekvm-udev-coldplug.service exits. Without --settle a
dropped network event leaves the link pending in networkd, with no address.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
ASSIGNMENT = re.compile(r'^ONEKVM_UDEV_COLDPLUG_ARGS(?::[\w-]+)?\s*=\s*"([^"]*)"', re.M)


class UdevColdplugSettleTests(unittest.TestCase):
    def test_every_coldplug_pass_settles(self):
        found = {}
        paths = [*ROOT.glob("meta-*/recipes-core/systemd/*"),
                 *ROOT.glob("meta-*/meta-*/recipes-core/systemd/*")]
        for path in sorted(paths):
            if path.suffix not in (".inc", ".bbappend"):
                continue
            for args in ASSIGNMENT.findall(path.read_text()):
                found.setdefault(str(path.relative_to(ROOT)), []).append(args)
        self.assertIn("meta-onekvm-bsp/recipes-core/systemd/systemd-low-memory-boot.inc", found)
        for path, values in found.items():
            for args in values:
                with self.subTest(path=path, args=args):
                    self.assertIn("--settle", args.split())


if __name__ == "__main__":
    unittest.main()
