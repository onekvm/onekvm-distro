"""Check the actual signing algorithms and trust during key migration."""
from pathlib import Path
import hashlib
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
UID = "OneKVM Development Feed <dev-feed@onekvm.local>"


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


class VerificationKeysTests(unittest.TestCase):
    def test_p256_sha256_signatures_preserve_previous_trust_and_keys(self):
        with tempfile.TemporaryDirectory(prefix="ok-keys-") as tmp:
            root = Path(tmp)
            old = root / "gnupg"
            old.mkdir(mode=0o700)
            run("gpg", "--batch", "--homedir", str(old), "--pinentry-mode", "loopback",
                "--passphrase", "", "--quick-generate-key", UID, "ed25519", "sign", "0")
            rauc = root / "rauc"
            rauc.mkdir()
            old_key, old_cert = rauc / "development.key.pem", rauc / "development.cert.pem"
            run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256",
                "-days", "1", "-subj", "/CN=Legacy/", "-keyout", str(old_key), "-out", str(old_cert))
            before = {p: hashlib.sha256(p.read_bytes()).digest() for p in (old_key, old_cert)}
            script = str(REPO / "scripts/prepare-verification-keys.sh")
            run(script, str(root))
            home = root / "gnupg-p256"
            message = root / "message"
            message.write_text("OneKVM release verification\n")
            sig = root / "message.asc"
            run("gpg", "--batch", "--homedir", str(home), "--armor", "--detach-sign",
                "--output", str(sig), str(message))
            packets = run("gpg", "--list-packets", str(sig))
            self.assertIn(":signature packet: algo 19,", packets)
            self.assertIn("digest algo 8,", packets)
            run("gpg", "--homedir", str(home), "--verify", str(sig), str(message))
            public = root / "feed-public.asc"
            key_packets = run("gpg", "--list-packets", str(public))
            self.assertEqual(key_packets.count(":public key packet:"), 2)
            cert = rauc / "development-p256.cert.pem"
            key = rauc / "development-p256.key.pem"
            details = run("openssl", "x509", "-in", str(cert), "-noout", "-text")
            self.assertIn("ASN1 OID: prime256v1", details)
            self.assertIn("ecdsa-with-SHA256", details)
            saved = {p: p.read_bytes() for p in (key, cert)}
            for signing_key, signing_cert in ((key, cert), (old_key, old_cert)):
                cms = root / "message.cms"
                run("openssl", "cms", "-sign", "-binary", "-in", str(message), "-signer", str(signing_cert),
                    "-inkey", str(signing_key), "-md", "sha256", "-outform", "DER", "-out", str(cms))
                run("openssl", "cms", "-verify", "-binary", "-inform", "DER", "-in", str(cms),
                    "-content", str(message), "-CAfile", str(rauc / "ca.cert.pem"), "-out", "/dev/null")
            run(script, str(root))
            self.assertEqual({p: p.read_bytes() for p in saved}, saved)
            self.assertEqual({p: hashlib.sha256(p.read_bytes()).digest() for p in before}, before)
            # Existing devices used the old global signing mount. A fresh
            # per-machine state must retain those public trust anchors too.
            machine = root / "machine"
            run(script, str(machine), str(root))
            packets = run("gpg", "--list-packets", str(machine / "feed-public.asc"))
            self.assertEqual(packets.count(":public key packet:"), 2)
            run("openssl", "verify", "-CAfile", str(machine / "rauc/ca.cert.pem"), str(old_cert))
            self.assertEqual({p: hashlib.sha256(p.read_bytes()).digest() for p in before}, before)
            run("gpgconf", "--homedir", str(machine / "gnupg-p256"), "--kill", "all")
            run("gpgconf", "--homedir", str(home), "--kill", "all")
            run("gpgconf", "--homedir", str(old), "--kill", "all")

    def test_release_rauc_ca_is_p256_and_coexists_with_dev_ca(self):
        release_ca = REPO / "meta-onekvm/recipes-core/rauc/files/release-rauc-ca.cert.pem"
        self.assertTrue(release_ca.is_file())
        details = run("openssl", "x509", "-in", str(release_ca), "-noout", "-text")
        self.assertIn("ASN1 OID: prime256v1", details)
        self.assertIn("ecdsa-with-SHA256", details)
        self.assertIn("CA:TRUE", details)
        with tempfile.TemporaryDirectory(prefix="ok-rauc-ca-") as tmp:
            root = Path(tmp)
            run(str(REPO / "scripts/prepare-verification-keys.sh"), str(root))
            combined = root / "ca.cert.pem"
            combined.write_text(release_ca.read_text() + (root / "rauc/ca.cert.pem").read_text())
            msg = root / "manifest"
            msg.write_text("OneKVM transition bundle\n")
            cms = root / "dev.cms"
            run("openssl", "cms", "-sign", "-binary", "-in", str(msg),
                "-signer", str(root / "rauc/development-p256.cert.pem"),
                "-inkey", str(root / "rauc/development-p256.key.pem"),
                "-md", "sha256", "-outform", "DER", "-out", str(cms))
            run("openssl", "cms", "-verify", "-binary", "-inform", "DER", "-in", str(cms),
                "-content", str(msg), "-CAfile", str(combined), "-out", "/dev/null")
            run("gpgconf", "--homedir", str(root / "gnupg-p256"), "--kill", "all")
