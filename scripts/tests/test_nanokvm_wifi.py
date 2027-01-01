import os
from pathlib import Path
import subprocess
import tempfile
import unittest


FILES = (Path(__file__).resolve().parents[2] / "meta-sipeed/meta-nanokvm"
         "/recipes-onekvm/device/files/optional-modules")
LOADER = FILES / "onekvm-nanokvm-wifi"


class NanoKvmWifi(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.card = (self.root / "bus/platform/devices/4320000.wifi-sd"
                     "/mmc_host/mmc2/mmc2:0001")
        self.log = self.root / "calls"
        self.log.touch()
        for name, script in {
            "modprobe": 'echo "$@" >> "$LOG"\n[ "$1" != "$FAIL" ]',
            "sleep": 'echo wait >> "$LOG"',
        }.items():
            tool = self.root / name
            tool.write_text("#!/bin/sh\n" + script + "\n")
            tool.chmod(0o755)

    def radio(self, modalias, number=1, ready=True):
        function = self.card / f"mmc2:0001:{number}"
        function.mkdir(parents=True, exist_ok=True)
        (function / "modalias").write_text(modalias + "\n")
        if ready:
            phy = function / "ieee80211/phy0"
            phy.mkdir(parents=True)
            station = self.root / "class/net/wlan0"
            station.mkdir(parents=True)
            (station / "phy80211").symlink_to(phy)

    def load(self, *, fail="", success=True):
        self.log.write_text("")
        env = dict(os.environ, LOG=str(self.log), ONEKVM_WIFI_SYSFS=str(self.root),
                   FAIL=fail, PATH=f"{self.root}:/usr/bin:/bin")
        result = subprocess.run(["/bin/sh", LOADER], env=env, capture_output=True,
                                text=True, timeout=3)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return self.log.read_text().splitlines()

    def test_no_card_or_unknown_device(self):
        self.assertEqual(self.load(), [])
        self.radio("sdio:c07vFFFFd0001", ready=False)
        self.radio("sdio:c02v024CdB733", number=2, ready=False)
        self.assertEqual(self.load(), [])

    def test_realtek_only_once_for_multifunction_card(self):
        self.radio("sdio:c07v024CdB73A")
        self.radio("sdio:c07v024CdB733", number=2, ready=False)
        self.assertEqual(self.load(), ["8733bs"])

    def test_aic_bsp_first_and_stop_on_failure(self):
        self.radio("sdio:c07vC8A1d0082")
        self.assertEqual(self.load(), ["aic8800_bsp", "aic8800_fdrv"])
        self.assertEqual(self.load(fail="aic8800_bsp", success=False), ["aic8800_bsp"])

    def test_external_phy_does_not_hide_firmware_timeout(self):
        self.radio("sdio:c07v024CdB733", ready=False)
        (self.root / "class/net/wlan0/phy80211").mkdir(parents=True)
        self.assertEqual(self.load(success=False), ["8733bs"] + ["wait"] * 10)

    def test_core_waits_without_requiring_wifi(self):
        unit = "onekvm-device-nanokvm-wifi.service"
        drop_in = (FILES / "45-nanokvm-wifi.conf").read_text()
        self.assertIn("Wants=" + unit, drop_in)
        self.assertIn("After=" + unit, drop_in)
        self.assertNotIn("Requires=", drop_in)
        self.assertIn("After=onekvm-machine-nanokvm-detect.service", (FILES / unit).read_text())


if __name__ == "__main__":
    unittest.main()
