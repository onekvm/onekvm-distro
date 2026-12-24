"""Check the on-device shell probe with a synthetic procfs and sysfs."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


PROBE = Path(__file__).resolve().parents[1] / "measure-ktls-tx.sh"
OFFLOAD = "sys/class/misc/onekvm-crypto-offload/"
SPACC = "sys/module/cvitek_spacc/parameters/"


class MeasureKtlsTx(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        # Swap entire fixtures at the boundary, without sleeping or using the host kernel.
        self.write("sleep", '#!/bin/sh\ncd "$KTLS_SYSROOT/.." || exit 1\nmv live old && mv next live\n')
        (self.root / "sleep").chmod(0o755)
        for phase in ("live", "next"):
            (self.root / phase).mkdir()

    def write(self, path, value):
        file = self.root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(str(value) + "\n")

    def measure(self, *args, status=0):
        result = subprocess.run(
            ["sh", str(PROBE), *args],
            env=dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}", KTLS_SYSROOT=str(self.root / "live")),
            capture_output=True, text=True, timeout=3,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout

    def test_sg2002_active_connections_can_decrease(self):
        self.write("live/proc/crypto", "name : ctr(onekvm)\ndriver : ctr-sg2002-tls")
        for phase, active, total, calls in [("live", 3, 4, 100), ("next", 2, 5, 120)]:
            self.write(phase + "/proc/net/tls_stat", f"TlsCurrTxSw\t{active}\nTlsTxSw\t{total}")
            self.write(phase + "/" + OFFLOAD + "ktls_dma_calls", calls)
            self.write(phase + "/" + SPACC + "dma_jobs", calls + 4)
        result = self.measure("3")
        self.assertIn("Registered provider ctr-sg2002-tls", result)
        self.assertRegex(result, r"TlsCurrTxSw\s+3\s+2\s+-1")
        self.assertRegex(result, r"TlsTxSw\s+4\s+5\s+1")
        self.assertRegex(result, r"ktls_dma_calls\s+100\s+120\s+20")
        self.assertRegex(result, r"dma_jobs\s+104\s+124\s+20")
        self.assertNotIn("unavailable", result)

    def test_gcm_provider_and_counter_discontinuity(self):
        self.write("live/proc/crypto", "name : gcm(onekvm)\ndriver : gcm-rv1106-tls")
        self.write("live/" + OFFLOAD + "ktls_dma_calls", 12)
        self.write("next/" + OFFLOAD + "ktls_dma_calls", 1)
        self.write("next/" + OFFLOAD + "ktls_cached_calls", 1)
        out = self.measure()
        self.assertIn("Registered provider gcm-rv1106-tls", out)
        self.assertRegex(out, r"ktls_dma_calls\s+12\s+1\s+reset")
        self.assertRegex(out, r"ktls_cached_calls\s+-\s+1\s+unavailable")

    def test_stock_kernel(self):
        self.write("live/proc/crypto", "name : gcm(aes)\ndriver : generic")
        out = self.measure()
        self.assertIn("No private OneKVM provider registered", out)
        self.assertIn("Kernel TLS counters unavailable", out)
        self.assertIn("OneKVM kTLS DMA counter unavailable", out)

    def test_software_ktls_does_not_imply_dma(self):
        self.write("live/proc/crypto", "name : gcm(aes)\ndriver : generic")
        self.write("live/proc/net/tls_stat", "TlsTxSw 0\nTlsTxRekeyError 0")
        self.write("next/proc/net/tls_stat", "TlsTxSw 1\nTlsTxRekeyError 0")
        out = self.measure()
        self.assertRegex(out, r"TlsTxSw\s+0\s+1\s+1")
        self.assertRegex(out, r"TlsTxRekeyError\s+0\s+0\s+0")
        self.assertIn("OneKVM kTLS DMA counter unavailable", out)
        self.assertNotIn("Kernel TLS counters unavailable", out)

    def test_rx_reports_only_receive_counters(self):
        self.write("live/proc/crypto", "name : gcm(onekvm)\ndriver : gcm-rv1106-tls")
        self.write("live/sys/module/tls/parameters/onekvm_ce_rx", "Y")
        for phase, active, total in [("live", 2, 11), ("next", 1, 12)]:
            self.write(phase + "/proc/net/tls_stat",
                       f"TlsCurrRxSw {active}\nTlsRxSw {total}\nTlsRxRekeyReceived {total}\n"
                       f"TlsRxRekeyOk {total}\nTlsRxRekeyError 0\nTlsDecryptError 0\n"
                       "TlsDecryptRetry 0\nTlsRxNoPadViolation 0\nTlsTxSw 9")
            for name, value in (("dma_calls", total * 8), ("cached_calls", total * 6),
                                ("sw_calls", 0), ("badmsg", 3), ("errors", 0)):
                self.write(phase + "/" + OFFLOAD + "ktls_rx_" + name, value)
            self.write(phase + "/" + OFFLOAD + "ktls_dma_calls", total)
        out = self.measure("--rx", "3")
        self.assertIn("Registered provider gcm-rv1106-tls", out)
        self.assertIn("new kTLS RX contexts: Y", out)
        self.assertRegex(out, r"TlsCurrRxSw\s+2\s+1\s+-1")
        for name in ("TlsRxSw", "TlsRxRekeyReceived", "TlsRxRekeyOk"):
            self.assertRegex(out, name + r"\s+11\s+12\s+1")
        self.assertRegex(out, r"ktls_rx_dma_calls\s+88\s+96\s+8")
        self.assertRegex(out, r"ktls_rx_cached_calls\s+66\s+72\s+6")
        self.assertRegex(out, r"ktls_rx_badmsg\s+3\s+3\s+0")
        for name in ("TlsRxRekeyError", "TlsDecryptError", "TlsDecryptRetry",
                     "TlsRxNoPadViolation", "ktls_rx_sw_calls", "ktls_rx_errors"):
            self.assertRegex(out, name + r"\s+0\s+0\s+0")
        self.assertNotIn("ktls_dma_calls", out)
        self.assertNotIn("TlsTxSw", out)
        self.assertNotIn("unavailable", out)

    def test_rx_does_not_infer_hardware_from_tx_or_software(self):
        self.write("live/proc/crypto", "name : gcm(onekvm)\ndriver : gcm-rv1106-tls")
        for phase, total in [("live", 1), ("next", 2)]:
            self.write(phase + "/proc/net/tls_stat", f"TlsRxSw {total}")
            self.write(phase + "/" + OFFLOAD + "ktls_dma_calls", total)
        out = self.measure("--rx")
        self.assertRegex(out, r"TlsRxSw\s+1\s+2\s+1")
        self.assertIn("OneKVM kTLS RX DMA counter unavailable", out)
        self.assertNotIn("new kTLS RX contexts", out)

    def test_rx_surfaces_authentication_failures_and_resets(self):
        self.write("live/sys/module/tls/parameters/onekvm_ce_rx", "N")
        for phase, total, bad in [("live", 17, 0), ("next", 3, 1)]:
            self.write(phase + "/proc/net/tls_stat", f"TlsDecryptError {bad}")
            self.write(phase + "/" + OFFLOAD + "ktls_rx_dma_calls", total)
            self.write(phase + "/" + OFFLOAD + "ktls_rx_badmsg", bad)
        out = self.measure("--rx")
        self.assertIn("new kTLS RX contexts: N", out)
        self.assertRegex(out, r"ktls_rx_dma_calls\s+17\s+3\s+reset")
        self.assertRegex(out, r"ktls_rx_badmsg\s+0\s+1\s+1")
        self.assertRegex(out, r"TlsDecryptError\s+0\s+1\s+1")

    def test_invalid_interval(self):
        for args in [("",), ("0",), ("-2",), ("1s",), ("2", "3"), ("--rx", "0"),
                     ("--rx", "--rx"), ("--rx", "1", "2")]:
            self.measure(*args, status=2)


if __name__ == "__main__":
    unittest.main()
