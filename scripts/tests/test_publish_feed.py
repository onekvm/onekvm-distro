"""Check the real feed index and signature with separated CPU-arch and target trees."""

from pathlib import Path
import hashlib
import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
INDEXER = REPO / ".oe/build/tmp/sysroots-components/x86_64/opkg-utils-native/usr/bin/opkg-make-index"


def package(directory, name, depends="", version="1.0", arch="all"):
    directory.mkdir(parents=True, exist_ok=True)
    control = f"Package: {name}\nVersion: {version}\nArchitecture: {arch}\nMaintainer: Test\nDescription: Feed fixture\n"
    if depends:
        control += f"Depends: {depends}\n"
    members = [("debian-binary", b"2.0\n")]
    for archive_name, files in [("control.tar.gz", {"control": control.encode()}), ("data.tar.gz", {})]:
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for path, data in files.items():
                entry = tarfile.TarInfo(path)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
        members.append((archive_name, buffer.getvalue()))
    with (directory / f"{name}_{version}_{arch}.ipk").open("wb") as output:
        output.write(b"!<arch>\n")
        for mname, data in members:
            output.write(f"{mname + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
            output.write(data)
            if len(data) % 2:
                output.write(b"\n")


@unittest.skipUnless(INDEXER.exists(), "requires an OE indexer")
class PublishFeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = tempfile.TemporaryDirectory(prefix="ok-feed-keys-")
        subprocess.run([str(REPO / "scripts/prepare-verification-keys.sh"), cls.keys.name],
                       check=True, capture_output=True)
        cls.signing = Path(cls.keys.name) / "gnupg-p256"

    @classmethod
    def tearDownClass(cls):
        subprocess.run(["gpgconf", "--homedir", str(cls.signing), "--kill", "all"], check=True)
        cls.keys.cleanup()

    def feed_env(self, root, machine="onekvm-nanokvm-pro", product="nanokvm-pro", arch="aarch64_cortex-a53"):
        ipk_root = root / "ipk"
        package(ipk_root / "all", "onekvm-feed-metadata")
        env_file = root / "machine.env"
        env_file.write_text(f"ONEKVM_MACHINE={machine}\n")
        env = os.environ.copy()
        env.update(
            ENV_FILE=str(env_file), DEPLOY_DIR_IPK=str(ipk_root),
            FEED_ROOT=str(root / "feed"), FEED_PRODUCT=product, FEED_ARCH=arch,
            FEED_VERSION="0.2.0", GPG_HOME=str(self.signing),
            PATH=f"{INDEXER.parent}:{env.get('PATH', '')}",
        )
        return ipk_root, env

    def test_partial_build_preserves_packages_and_newer_versions(self):
        with tempfile.TemporaryDirectory(prefix="feed-retain-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipk_root, env = self.feed_env(root)
            arch_dir = ipk_root / "aarch64_cortex-a53"
            package(arch_dir, "iperf3", arch="aarch64_cortex-a53")
            package(arch_dir, "packagegroup-onekvm-cli-tools", version="1.0-r10", arch="aarch64_cortex-a53")
            command = [str(REPO / "scripts/publish-feed.sh"), "stage"]
            subprocess.run(command, env=env, check=True, capture_output=True)
            (arch_dir / "iperf3_1.0_aarch64_cortex-a53.ipk").unlink()
            (arch_dir / "packagegroup-onekvm-cli-tools_1.0-r10_aarch64_cortex-a53.ipk").unlink()
            package(arch_dir, "packagegroup-onekvm-cli-tools", version="1.0-r9", arch="aarch64_cortex-a53")
            subprocess.run(command, env=env, check=True, capture_output=True)
            index = (root / "feed/packages/aarch64_cortex-a53/main/Packages").read_text()
            self.assertIn("Package: iperf3\n", index)
            self.assertIn("Version: 1.0-r10\n", index)
            self.assertNotIn("Version: 1.0-r9\n", index)
            self.assertTrue((root / "feed/packages/aarch64_cortex-a53/main/iperf3_1.0_aarch64_cortex-a53.ipk").is_file())

    def test_transition_rejects_removals_and_downgrades(self):
        with tempfile.TemporaryDirectory(prefix="feed-transition-test-") as tmp:
            root = Path(tmp)
            for side in ("before", "after"):
                (root / side / "packages/aarch64_cortex-a53/main").mkdir(parents=True)
            (root / "before/packages/aarch64_cortex-a53/main/Packages").write_text(
                "Package: iperf3\nVersion: 3.21-r0\nArchitecture: aarch64_cortex-a53\n\n"
                "Package: cli-tools\nVersion: 1.0-r10\nArchitecture: aarch64_cortex-a53\n\n")
            (root / "after/packages/aarch64_cortex-a53/main/Packages").write_text(
                "Package: cli-tools\nVersion: 1.0-r9\nArchitecture: aarch64_cortex-a53\n\n")
            result = subprocess.run([
                "python3", str(REPO / "scripts/check-feed-transition.py"),
                str(root / "before"), str(root / "after"),
                "--opkg-lib", str(INDEXER.parent),
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("removed: packages/aarch64_cortex-a53/main/iperf3/aarch64_cortex-a53", result.stderr)
            self.assertIn("downgraded: packages/aarch64_cortex-a53/main/cli-tools/aarch64_cortex-a53 1.0-r10 -> 1.0-r9", result.stderr)

    def test_system_packages_are_removed_from_deploy_history_and_destination(self):
        with tempfile.TemporaryDirectory(prefix="feed-system-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipk_root, env = self.feed_env(root)
            arch_dir = ipk_root / "aarch64_cortex-a53"
            system = ["onekvm-core", "onekvm-cli", "onekvm-ui", "onekvm-extension-host",
                      "onekvm-persistence", "onekvm-device-screen-display", "onekvm-video-soph-mmf",
                      "onekvm-watchdog", "onekvm-recovery", "systemd-conf", "opkg", "u-boot",
                      "onekvm-extension-nanokvm-oled-dbus"]
            optional = ["onekvm-extension-ocr", "onekvm-samba-runtime", "tailscale",
                        "onekvm-kernel-module-tun", "systemd-container", "musl-dev"]
            history = root / "feed/packages/aarch64_cortex-a53/main"
            history.mkdir(parents=True)
            for name in system + optional:
                package(arch_dir, name, arch="aarch64_cortex-a53")
                package(history, name, version="0.9", arch="aarch64_cortex-a53")
            dest = root / "dest/preview/0.2.0/packages/aarch64_cortex-a53/main"
            dest.mkdir(parents=True)
            (dest / "Packages").write_text("Package: onekvm-core\nVersion: 9\nArchitecture: aarch64_cortex-a53\n\n")
            (history / "Packages").write_text((dest / "Packages").read_text())
            env["FEED_DEST"] = str(root / "dest")
            command = [str(REPO / "scripts/publish-feed.sh"), "publish"]
            for _ in range(2):
                result = subprocess.run(command, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                published = root / "dest/preview/0.2.0"
                indexes = "".join(p.read_text() for p in published.rglob("Packages"))
                for name in system:
                    self.assertNotIn(f"Package: {name}\n", indexes)
                    self.assertFalse(list(published.rglob(f"{name}_*.ipk")))
                for name in optional:
                    self.assertIn(f"Package: {name}\n", indexes)

    def test_withdrawn_cloud_and_pcm_rdp_policy(self):
        with tempfile.TemporaryDirectory(prefix="feed-policy-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipk_root, env = self.feed_env(root)
            arch_dir = ipk_root / "aarch64_cortex-a53"
            package(arch_dir, "onekvm-extension-cloud", arch="aarch64_cortex-a53")
            package(arch_dir, "onekvm-extension-cloudflare-tunnel", arch="aarch64_cortex-a53")
            package(arch_dir, "onekvm-extension-rdp", version="0.1.1-r0", arch="aarch64_cortex-a53")
            package(arch_dir, "onekvm-extension-rdp", version="0.1.2-r0", arch="aarch64_cortex-a53")
            env["FEED_DEST"] = str(root / "dest")
            result = subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            ext_dir = root / "dest/preview/0.2.0/packages/aarch64_cortex-a53/extensions"
            index = (ext_dir / "Packages").read_text()
            self.assertNotIn("Package: onekvm-extension-cloud\n", index)
            self.assertIn("Package: onekvm-extension-cloudflare-tunnel\n", index)
            self.assertIn("Version: 0.1.2-r0\n", index)
            self.assertFalse((ext_dir / "onekvm-extension-rdp_0.1.1-r0_aarch64_cortex-a53.ipk").exists())

    def test_shared_arch_and_isolated_targets_coexist_on_publish(self):
        with tempfile.TemporaryDirectory(prefix="feed-shared-arch-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            dest = root / "dest"
            # Publish NanoKVM Pro (aarch64_cortex-a53)
            ipk_pro, env_pro = self.feed_env(root / "pro", "onekvm-nanokvm-pro", "nanokvm-pro", "aarch64_cortex-a53")
            package(ipk_pro / "aarch64_cortex-a53", "tailscale", version="1.106.4-r0.onekvm1", arch="aarch64_cortex-a53")
            package(ipk_pro / "onekvm_nanokvm_pro", "onekvm-kernel-module-tun", version="1.0", arch="onekvm_nanokvm_pro")
            env_pro["FEED_DEST"] = str(dest)
            env_pro["FEED_ROOT"] = str(root / "shared-stage")
            subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"], env=env_pro, check=True, capture_output=True)

            # Publish NanoKVM Go (same aarch64_cortex-a53, different target)
            ipk_go, env_go = self.feed_env(root / "go", "onekvm-nanokvm-go", "nanokvm-go", "aarch64_cortex-a53")
            package(ipk_go / "onekvm_nanokvm_go", "onekvm-kernel-module-tun", version="1.0", arch="onekvm_nanokvm_go")
            env_go["FEED_DEST"] = str(dest)
            env_go["FEED_ROOT"] = str(root / "shared-stage")
            subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"], env=env_go, check=True, capture_output=True)

            # Publish NanoKVM (riscv64_c906) — must NOT delete aarch64 or Pro/Go targets
            ipk_rv, env_rv = self.feed_env(root / "rv", "onekvm-nanokvm", "nanokvm", "riscv64_c906")
            package(ipk_rv / "riscv64_c906", "tailscale", version="1.106.4-r0.onekvm1", arch="riscv64_c906")
            package(ipk_rv / "onekvm_nanokvm", "onekvm-extension-nanokvm-oled", version="1.0", arch="onekvm_nanokvm")
            env_rv["FEED_DEST"] = str(dest)
            env_rv["FEED_ROOT"] = str(root / "shared-stage")
            subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"], env=env_rv, check=True, capture_output=True)

            pub = dest / "preview/0.2.0"
            self.assertIn("Package: tailscale\n", (pub / "packages/aarch64_cortex-a53/main/Packages").read_text())
            self.assertIn("Package: tailscale\n", (pub / "packages/riscv64_c906/main/Packages").read_text())
            self.assertTrue((pub / "targets/nanokvm-pro/channel.json").is_file())
            self.assertTrue((pub / "targets/nanokvm-go/channel.json").is_file())
            self.assertTrue((pub / "targets/nanokvm/onekvm-extension-nanokvm-oled_1.0_onekvm_nanokvm.ipk").is_file())

    def test_release_key_and_channel_publish_paths(self):
        with tempfile.TemporaryDirectory(prefix="feed-release-key-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipk_root, env = self.feed_env(root)
            release_gpg = root / "signing/release-p256"
            release_gpg.mkdir(parents=True, mode=0o700)
            uid = "OneKVM Release Feed <release@onekvm.org>"
            subprocess.run([
                "gpg", "--batch", "--homedir", str(release_gpg),
                "--pinentry-mode", "loopback", "--passphrase", "",
                "--quick-generate-key", uid, "nistp256", "sign", "0",
            ], check=True, capture_output=True)
            try:
                env.pop("GPG_HOME", None)
                env.pop("SIGNING_DIR", None)
                env.pop("ONEKVM_KAS_STATE_REL", None)
                env.update(OE_DIR=str(root), FEED_DEST=str(root / "dest"))
                for channel, rel in [("preview", "preview/0.2.0"), ("stable", "0.2.0")]:
                    with self.subTest(channel=channel):
                        env["ONEKVM_RELEASE_CHANNEL"] = channel
                        env["FEED_ROOT"] = str(root / "feeds" / channel / "0.2.0")
                        result = subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"],
                                                env=env, capture_output=True, text=True, timeout=30)
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        published = root / "dest" / rel
                        index = published / "packages/all/Packages"
                        self.assertTrue(index.is_file())
                        subprocess.run(["gpg", "--homedir", str(release_gpg), "--verify",
                                        str(index) + ".asc", str(index)], check=True, capture_output=True)
                        metadata = json.loads((published / "targets/nanokvm-pro/channel.json").read_text())
                        self.assertEqual(metadata["base_url"], f"https://pkg.onekvm.org/{rel}")
                        self.assertEqual(metadata["arch"], "aarch64_cortex-a53")
            finally:
                subprocess.run(["gpgconf", "--homedir", str(release_gpg), "--kill", "all"], check=False)


if __name__ == "__main__":
    unittest.main()
