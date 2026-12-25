"""Interpret hardware, kernel-only and inconclusive OneKVM transfer samples."""
import argparse
from contextlib import redirect_stdout
import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch


PATH = Path(__file__).resolve().parents[1] / "check-ktls-tx.py"
SPEC = importlib.util.spec_from_file_location("ktls_tx", PATH)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)
AES = "TLS_AES_128_GCM_SHA256"
CHACHA = "TLS_CHACHA20_POLY1305_SHA256"
OK = """stamp one 123
Registered provider ctr-sg2002-tls
Start a new transfer now. Measuring for 6 s.
Counter Before After Delta
TlsCurrTxSw 0 0 0
TlsTxSw 4 5 1
TlsTxDevice 0 0 0
ktls_dma_calls 7 9 2
ktls_errors 1 1 0
stamp one 123
"""


class CheckKtlsTx(unittest.TestCase):
    def test_one_connection_with_engine(self):
        for driver in ("ctr-sg2002-tls", "gcm-rv1106-tls"):
            for cipher in (AES, "ECDHE-ECDSA-AES128-GCM-SHA256"):
                self.assertEqual(probe.verdict(OK.replace("ctr-sg2002-tls", driver), cipher)[0], "hardware")

    def test_no_ktls_or_old_libraries(self):
        old = "stamp a 0\nKernel TLS counters unavailable\nOneKVM kTLS DMA counter unavailable\nstamp a 0\n"
        self.assertEqual(probe.verdict(old, CHACHA)[0], "unavailable")
        sw = OK.replace("4 5 1", "4 4 0").replace("7 9 2", "7 7 0")
        for cipher in (AES, CHACHA):
            self.assertEqual(probe.verdict(sw, cipher)[0], "userspace")

    def test_kernel_without_engine(self):
        for text in (OK.replace("7 9 2", "7 7 0"), OK.replace("Registered provider ", ""),
                     OK.replace("ktls_dma_calls 7 9 2", ""), OK.replace("ktls_errors 1 1 0", "")):
            self.assertEqual(probe.verdict(text, AES)[0], "kernel-only")

    def test_incomplete_or_mixed_traffic(self):
        for original, new in (("4 5 1", "4 6 2"), ("4 5 1", "4 4 0"), ("0 0 0", "1 1 0"),
                              ("0 0 0", "0 1 1"), ("7 9 2", "7 3 reset"), ("7 9 2", "- 9 unavailable"),
                              ("7 9 2", "7 9 1"), ("stamp one", "stamp two"), ("stamp one 123", "")):
            self.assertEqual(probe.verdict(OK.replace(original, new, 1), AES)[0], "ambiguous")
        self.assertEqual(probe.verdict(OK, CHACHA)[0], "ambiguous")
        self.assertEqual(probe.verdict(OK + "TlsTxDevice 0 1 1\n", AES)[0], "ambiguous")

    def test_request_inside_window_and_reject_slow_sample(self):
        args = argparse.Namespace(device="unit", ssh_config=None)
        run = MagicMock()
        run.wait.return_value = 0
        with patch.object(probe.subprocess, "Popen") as start, patch.object(probe, "request_page") as fetch:
            start.return_value.__enter__.return_value = run
            fetch.return_value = ("TLSv1.3", AES, 1024)
            run.stdout = io.StringIO(OK)
            with redirect_stdout(io.StringIO()) as log, patch.object(probe.time, "monotonic", side_effect=[0, 2]):
                self.assertEqual(probe.check(args), 0)
            fetch.assert_called_once_with(args)
            self.assertIn("StrictHostKeyChecking=yes", start.call_args.args[0])
            self.assertIn("hardware", log.getvalue())
            self.assertNotIn("stamp one", log.getvalue())
            run.stdout = io.StringIO(OK)
            with redirect_stdout(io.StringIO()), patch.object(probe.time, "monotonic", side_effect=[0, 8]):
                with self.assertRaisesRegex(ValueError, "within the sample"):
                    probe.check(args)

    def test_new_errors(self):
        for text in ("dma_timeouts 0 1 1", "ctr_inplace 3 4 1", "TlsTxRekeyError 0 1 1"):
            self.assertEqual(probe.verdict(OK + text + "\n", AES)[0], "error")
        self.assertEqual(probe.verdict(OK.replace("1 1 0", "1 2 1"), AES)[0], "error")


if __name__ == "__main__":
    unittest.main()
