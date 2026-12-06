"""NanoKVM Go and PicoKVM bootchooser: trial boots, U-Boot's fallback and slot health."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "meta-onekvm-bsp/recipes-core/rauc/files/onekvm-fat-bootchooser"


class GoBootchooserTests(unittest.TestCase):
    board = "NanoKVM Go"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        # rauc-conf fills in the board name as the recipe's sed does.
        self.script = Path(temp.name) / "bootchooser"
        self.script.write_text(TEMPLATE.read_text().replace("@BOARD@", self.board))
        self.boot = Path(temp.name) / "boot"
        self.boot.mkdir()
        self.cmdline = Path(temp.name) / "cmdline"
        for name in ("boot-a.itb", "boot-b.itb"):
            (self.boot / name).write_bytes(b"fit")
        (self.boot / "boot-slot").write_text("A\n")
        self.booted = None
        self.uboot()

    def chooser(self, *args, check=True):
        return subprocess.run(["sh", str(self.script), *args], capture_output=True, text=True, check=check,
                              env=dict(os.environ, ONEKVM_BOOT_DIR=str(self.boot),
                                       ONEKVM_CMDLINE=str(self.cmdline)))

    def get(self, *args):
        return self.chooser(*args).stdout.strip()

    def tries(self):
        path = self.boot / "boot-trial/tries"
        return path.read_text() if path.exists() else None

    def uboot(self):
        """Do what onekvm_go_boot and onekvm_picokvm_boot in U-Boot do with boot-slot and boot-trial/tries."""
        slot = (self.boot / "boot-slot").read_text()[0]
        tries = self.tries()
        if tries is not None:
            count = int(tries[0]) if len(tries) <= 2 and tries[0].isdigit() and tries[1:] in ("", "\n") else 0
            if count:
                (self.boot / "boot-trial/tries").write_text(f"{count - 1}\n")
            else:
                slot = "B" if slot == "A" else "A"
        self.booted = slot
        self.cmdline.write_text(f"console=ttyS3 rauc.slot={slot} onekvm.build-id=x\n")
        return slot

    def install(self, slot):
        """RAUC: mark the target bad, write it, then activate it."""
        self.chooser("set-state", slot, "bad")
        self.chooser("set-primary", slot)

    def test_installed_slot_boots_on_trial_and_is_confirmed_by_health(self):
        self.install("B")
        self.assertEqual(self.tries(), "3\n")
        self.assertEqual((self.boot / "boot-slot").read_text(), "B\n")
        self.assertEqual(self.get("get-primary"), "B")
        self.assertEqual(self.uboot(), "B")
        self.assertEqual(self.tries(), "2\n")
        self.chooser("set-state", "B", "good")
        self.assertIsNone(self.tries())
        self.assertEqual(self.get("get-primary"), "B")
        self.assertEqual((self.get("get-state", "A"), self.get("get-state", "B")), ("good", "good"))
        # Later boots write nothing to the FAT.
        before = sorted(p.name for p in (self.boot / "boot-trial").iterdir())
        self.assertEqual(self.uboot(), "B")
        self.chooser("set-state", "B", "good")
        self.assertEqual(sorted(p.name for p in (self.boot / "boot-trial").iterdir()), before)

    def test_slot_that_never_confirms_falls_back_after_three_attempts(self):
        self.install("B")
        self.assertEqual([self.uboot() for _ in range(3)], ["B", "B", "B"])
        self.assertEqual(self.tries(), "0\n")
        self.assertEqual(self.get("get-primary"), "A")
        self.assertEqual(self.get("get-state", "B"), "bad")
        self.assertEqual(self.uboot(), "A")
        # Health on the fallback rejects the trial slot for good.
        self.chooser("set-state", "A", "good")
        self.assertIsNone(self.tries())
        self.assertEqual((self.boot / "boot-slot").read_text(), "A\n")
        self.assertEqual(self.get("get-state", "B"), "bad")
        self.assertEqual(self.uboot(), "A")

    def test_failed_health_switches_back_at_once(self):
        self.install("B")
        self.uboot()
        self.chooser("set-state", "B", "bad")
        self.assertIsNone(self.tries())
        self.assertEqual(self.get("get-primary"), "A")
        self.assertEqual(self.get("get-state", "B"), "bad")
        self.assertEqual(self.uboot(), "A")

    def test_no_good_fallback_keeps_the_running_slot(self):
        self.install("B")
        self.uboot()
        self.chooser("set-state", "B", "bad")
        self.uboot()
        result = self.chooser("set-state", "A", "bad", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.get("get-primary"), "A")

    def test_activating_the_running_slot_ends_a_trial(self):
        self.install("B")
        self.chooser("set-primary", "A")
        self.assertIsNone(self.tries())
        self.assertEqual(self.get("get-primary"), "A")

    def test_refuses_a_slot_without_a_boot_image(self):
        (self.boot / "boot-b.itb").unlink()
        self.assertNotEqual(self.chooser("set-primary", "B", check=False).returncode, 0)
        self.assertEqual(self.get("get-primary"), "A")
        self.assertIsNone(self.tries())

    def test_unreadable_count_counts_as_no_attempts_left(self):
        self.install("B")
        (self.boot / "boot-trial/tries").write_text("x\n")
        self.assertEqual(self.get("get-primary"), "A")
        self.assertEqual(self.uboot(), "A")

    def test_reports_the_booted_slot(self):
        self.assertEqual(self.get("get-current"), "A")
        self.cmdline.write_text("console=ttyS3\n")
        self.assertNotEqual(self.chooser("get-current", check=False).returncode, 0)

    def test_messages_name_the_board(self):
        result = self.chooser("get-state", "C", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), f"invalid {self.board} slot: C")
        self.assertNotIn("@BOARD@", self.script.read_text())


class PicoKVMBootchooserTests(GoBootchooserTests):
    board = "PicoKVM"


class BootchooserRecipeTests(unittest.TestCase):
    def test_both_boards_install_the_shared_script(self):
        for path, name, board in (
                ("meta-sipeed/meta-nanokvm-go", "go-bootchooser", "NanoKVM Go"),
                ("meta-luckfox/meta-picokvm", "picokvm-bootchooser", "PicoKVM")):
            with self.subTest(board=board):
                append = (ROOT / path / "recipes-core/rauc/rauc-conf.bbappend").read_text()
                self.assertIn(f'= "${{libexecdir}}/onekvm/{name}"', append)
                self.assertIn(f'= "{board}"', append)
                # The machine layer carries no copy of its own.
                self.assertFalse(list((ROOT / path / "recipes-core/rauc/files").glob("*bootchooser*")))
        conf = (ROOT / "meta-luckfox/meta-picokvm/recipes-core/rauc/files/system-picokvm.conf").read_text()
        self.assertIn("bootloader-custom-backend=/usr/libexec/onekvm/picokvm-bootchooser", conf)


if __name__ == "__main__":
    unittest.main()
