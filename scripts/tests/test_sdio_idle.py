#!/usr/bin/env python3
"""Run the installed policy against sysfs fixtures; never touch hardware."""
import os
import pathlib
import subprocess
import tempfile
import threading
import time
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / 'meta-sipeed/meta-nanokvm/recipes-onekvm/device/files/sdio-idle/onekvm-sdio-idle'

class Policy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.sys = self.root / 'sys'
        self.device = self.sys / 'bus/platform/devices/4320000.wifi-sd'
        self.driver = self.sys / 'bus/platform/drivers/cvi'
        self.driver.mkdir(parents=True)
        for name in ['bind', 'unbind']:
            (self.driver / name).touch()
        node = self.device / 'of_node'
        node.mkdir(parents=True)
        (node / 'compatible').write_bytes(b'cvitek,cv181x-sdio\0')
        for name in ['no-mmc', 'no-sd']:
            (node / name).touch()
        (self.device / 'driver').symlink_to(self.driver)
        self.state = self.root / 'state'
        self.uptime = self.root / 'uptime'
        self.uptime.write_text('120.00 120.00\n')

    def run_policy(self, mode='auto'):
        return subprocess.run(['sh', str(SCRIPT), mode], check=True,
            env=dict(os.environ, ONEKVM_SDIO_SYSFS=str(self.sys), ONEKVM_SDIO_STATE=str(self.state),
                     ONEKVM_SDIO_UPTIME=str(self.uptime)),
            capture_output=True, timeout=15)

    def test_empty_optional_host_is_parked_once(self):
        self.uptime.write_text('30.00 30.00\n')
        self.run_policy()
        self.assertEqual((self.driver / 'unbind').read_text(), '')
        self.uptime.write_text('120.00 120.00\n')
        self.run_policy()
        self.assertEqual((self.driver / 'unbind').read_text(), self.device.name)
        self.assertTrue((self.state / 'paused').exists())
        (self.device / 'driver').unlink()  # Model the kernel's unbind result.
        (self.driver / 'unbind').write_text('unchanged')
        self.run_policy()
        self.assertEqual((self.driver / 'unbind').read_text(), 'unchanged')

    def test_card_is_preserved_without_requiring_a_network_interface(self):
        (self.device / 'mmc_host/mmc1/mmc1:0001').mkdir(parents=True)
        self.run_policy()
        self.assertEqual((self.driver / 'unbind').read_text(), '')
        self.assertFalse((self.state / 'paused').exists())

    def test_wrong_device_or_storage_capable_controller_is_untouched(self):
        (self.device / 'of_node/no-sd').unlink()
        self.run_policy()
        self.assertEqual((self.driver / 'unbind').read_text(), '')
        (self.device / 'of_node/no-sd').touch()
        (self.device / 'of_node/compatible').write_text('other-controller')
        self.run_policy()
        self.assertEqual((self.driver / 'unbind').read_text(), '')

    def test_resume_only_restores_our_parked_host(self):
        (self.device / 'driver').unlink()
        self.run_policy('resume')
        self.assertEqual((self.driver / 'bind').read_text(), '')
        self.state.mkdir(exist_ok=True)
        (self.state / 'paused').touch()
        self.run_policy('resume')
        self.assertEqual((self.driver / 'bind').read_text(), self.device.name)
        self.assertFalse((self.state / 'paused').exists())

    def test_retry_preserves_a_late_enumerating_card(self):
        (self.device / 'driver').unlink()
        self.state.mkdir()
        (self.state / 'paused').touch()
        def enumerate_card():
            while not (self.driver / 'bind').read_text():
                time.sleep(.01)
            (self.device / 'driver').symlink_to(self.driver)
            (self.device / 'mmc_host/mmc2/mmc2:0001').mkdir(parents=True)
        worker = threading.Thread(target=enumerate_card, daemon=True)
        worker.start()
        self.run_policy('retry')
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual((self.driver / 'unbind').read_text(), '')

if __name__ == '__main__':
    unittest.main()
