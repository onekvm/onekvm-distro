"""Check the real feed index and signature with a small development closure."""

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


def package(directory, name, depends="", version="1.0"):
    control = f"Package: {name}\nVersion: {version}\nArchitecture: all\nMaintainer: Test\nDescription: Feed fixture\n"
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
    with (directory / f"{name}_{version}_all.ipk").open("wb") as output:
        output.write(b"!<arch>\n")
        for name, data in members:
            output.write(f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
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

    def feed_env(self, root):
        ipks = root / "ipk/all"
        ipks.mkdir(parents=True)
        package(ipks, "onekvm-feed-metadata")
        env_file = root / "machine.env"
        env_file.write_text("ONEKVM_MACHINE=onekvm-nanokvm-pro\n")
        env = os.environ.copy()
        env.update(
            ENV_FILE=str(env_file), DEPLOY_DIR_IPK=str(ipks.parent),
            FEED_ROOT=str(root / "feed"), FEED_PRODUCT="nanokvm-pro",
            FEED_VERSION="0.2.0", GPG_HOME=str(self.signing),
            PATH=f"{INDEXER.parent}:{env.get('PATH', '')}",
        )
        return ipks, env

    def test_partial_build_preserves_packages_and_newer_versions(self):
        with tempfile.TemporaryDirectory(prefix="feed-retain-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks, env = self.feed_env(root)
            package(ipks, "iperf3")
            package(ipks, "packagegroup-onekvm-cli-tools", version="1.0-r10")
            command = [str(REPO / "scripts/publish-feed.sh"), "stage"]
            subprocess.run(command, env=env, check=True, capture_output=True)
            (ipks / "iperf3_1.0_all.ipk").unlink()
            (ipks / "packagegroup-onekvm-cli-tools_1.0-r10_all.ipk").unlink()
            package(ipks, "packagegroup-onekvm-cli-tools", version="1.0-r9")
            subprocess.run(command, env=env, check=True, capture_output=True)
            index = (root / "feed/main/Packages").read_text()
            self.assertIn("Package: iperf3\n", index)
            self.assertIn("Version: 1.0-r10\n", index)
            self.assertNotIn("Version: 1.0-r9\n", index)
            self.assertTrue((root / "feed/main/iperf3_1.0_all.ipk").is_file())

    def test_transition_rejects_removals_and_downgrades(self):
        with tempfile.TemporaryDirectory(prefix="feed-transition-test-") as tmp:
            root = Path(tmp)
            for side in ("before", "after"):
                (root / side / "main").mkdir(parents=True)
            (root / "before/main/Packages").write_text(
                "Package: iperf3\nVersion: 3.21-r0\nArchitecture: all\n\n"
                "Package: cli-tools\nVersion: 1.0-r10\nArchitecture: all\n\n")
            (root / "after/main/Packages").write_text(
                "Package: cli-tools\nVersion: 1.0-r9\nArchitecture: all\n\n")
            result = subprocess.run([
                "python3", str(REPO / "scripts/check-feed-transition.py"),
                str(root / "before"), str(root / "after"),
                "--opkg-lib", str(INDEXER.parent),
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("removed: main/iperf3/all", result.stderr)
            self.assertIn("downgraded: main/cli-tools/all 1.0-r10 -> 1.0-r9", result.stderr)

    def test_system_packages_are_removed_from_deploy_history_and_destination(self):
        with tempfile.TemporaryDirectory(prefix="feed-system-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks, env = self.feed_env(root)
            system = ["onekvm-core", "onekvm-cli", "onekvm-ui", "onekvm-extension-host",
                      "onekvm-persistence", "onekvm-device-screen-display", "onekvm-video-soph-mmf",
                      "onekvm-watchdog", "onekvm-recovery", "systemd-conf", "opkg", "u-boot"]
            optional = ["onekvm-extension-ocr", "onekvm-samba-runtime", "tailscale",
                        "onekvm-kernel-module-tun", "systemd-container", "musl-dev"]
            history = root / "feed/main"
            history.mkdir(parents=True)
            for name in system + optional:
                package(ipks, name)
                package(history, name, version="0.9")
            # Exercise retirement of an already published package as well.
            dest = root / "dest/preview/nanokvm-pro/0.2.0/main"
            dest.mkdir(parents=True)
            (dest / "Packages").write_text("Package: onekvm-core\nVersion: 9\nArchitecture: all\n\n")
            (history / "Packages").write_text((dest / "Packages").read_text())
            env["FEED_DEST"] = str(root / "dest")
            command = [str(REPO / "scripts/publish-feed.sh"), "publish"]
            for _ in range(2):  # Retained history cannot reintroduce system packages.
                result = subprocess.run(command, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                published = root / "dest/preview/nanokvm-pro/0.2.0"
                indexes = "".join(p.read_text() for p in published.glob("*/Packages"))
                for name in system:
                    self.assertNotIn(f"Package: {name}\n", indexes)
                    self.assertFalse(list(published.glob(f"*/{name}_*.ipk")))
                for name in optional:
                    self.assertIn(f"Package: {name}\n", indexes)

    def test_transition_rejects_system_packages_even_on_first_publication(self):
        with tempfile.TemporaryDirectory(prefix="feed-policy-test-") as tmp:
            root = Path(tmp)
            (root / "after/main").mkdir(parents=True)
            (root / "after/main/Packages").write_text(
                "Package: onekvm-core\nVersion: 1\nArchitecture: all\n\n")
            result = subprocess.run([
                "python3", str(REPO / "scripts/check-feed-transition.py"),
                str(root / "before"), str(root / "after"),
                "--opkg-lib", str(INDEXER.parent),
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("system-image-only package", result.stderr)

    def test_withdrawn_cloud_is_removed_without_removing_other_cloud_integrations(self):
        with tempfile.TemporaryDirectory(prefix="feed-withdraw-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks, env = self.feed_env(root)
            withdrawn = "onekvm-extension-cloud"
            retained = ["onekvm-extension-cloud-jetkvm", "onekvm-extension-cloudflare-tunnel"]
            history = root / "feed/onekvm-extensions"
            dest = root / "dest/preview/nanokvm-pro/0.2.0/onekvm-extensions"
            history.mkdir(parents=True)
            dest.mkdir(parents=True)
            for name in [withdrawn] + retained:
                package(ipks, name)
                package(history, name, version="0.9")
            old_index = f"Package: {withdrawn}\nVersion: 0.9\nArchitecture: all\n\n"
            (history / "Packages").write_text(old_index)
            (dest / "Packages").write_text(old_index)
            package(dest, withdrawn, version="0.9")
            env["FEED_DEST"] = str(root / "dest")
            for _ in range(2):
                result = subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"],
                                        env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                index = dest / "Packages"
                self.assertNotIn(f"Package: {withdrawn}\n", index.read_text())
                self.assertFalse(list(dest.glob(f"{withdrawn}_*.ipk")))
                self.assertFalse(list(history.glob(f"{withdrawn}_*.ipk")))
                for name in retained:
                    self.assertIn(f"Package: {name}\n", index.read_text())
                    self.assertTrue((dest / f"{name}_1.0_all.ipk").exists())
                subprocess.run(["gpg", "--homedir", str(self.signing), "--verify",
                                str(index) + ".asc", str(index)], check=True, capture_output=True)

    def test_transition_rejects_withdrawn_package_on_first_publication(self):
        with tempfile.TemporaryDirectory(prefix="feed-withdraw-policy-test-") as tmp:
            root = Path(tmp)
            index = root / "after/onekvm-extensions/Packages"
            index.parent.mkdir(parents=True)
            index.write_text("Package: onekvm-extension-cloud\nVersion: 1\nArchitecture: all\n\n")
            result = subprocess.run([
                "python3", str(REPO / "scripts/check-feed-transition.py"),
                str(root / "before"), str(root / "after"),
                "--opkg-lib", str(INDEXER.parent),
            ], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("withdrawn package in extension feed", result.stderr)

    def test_withdrawn_ffmpeg_packages_are_removed_from_history_and_destination(self):
        with tempfile.TemporaryDirectory(prefix="feed-ffmpeg-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks, env = self.feed_env(root)
            withdrawn = ["ffmpeg", "ffmpeg-dev", "libavcodec62", "libavformat62",
                         "libswresample6", "libswscale9"]
            retained = ["libavahi-client3", "libopus0"]
            history = root / "feed/main"
            dest = root / "dest/preview/nanokvm-pro/0.2.0/main"
            history.mkdir(parents=True)
            dest.mkdir(parents=True)
            for name in withdrawn + retained:
                package(ipks, name)
                package(history, name, version="0.9")
            (dest / "Packages").write_text("".join(
                f"Package: {name}\nVersion: 0.9\nArchitecture: all\n\n" for name in withdrawn
            ))
            for name in withdrawn:
                package(dest, name, version="0.9")
            env["FEED_DEST"] = str(root / "dest")
            command = [str(REPO / "scripts/publish-feed.sh"), "publish"]
            for _ in range(2):
                subprocess.run(command, env=env, check=True, capture_output=True)
                index = (dest / "Packages").read_text()
                for name in withdrawn:
                    self.assertNotIn(f"Package: {name}\n", index)
                    self.assertFalse(list(dest.glob(f"{name}_*.ipk")))
                    self.assertFalse(list(history.glob(f"{name}_*.ipk")))
                for name in retained:
                    self.assertIn(f"Package: {name}\n", index)

    def test_pcm_rdp_replaces_the_aac_preview_in_the_feed(self):
        with tempfile.TemporaryDirectory(prefix="feed-rdp-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks, env = self.feed_env(root)
            name = "onekvm-extension-rdp"
            old = "0.1.1-r0"
            new = "0.1.2-r0"
            history = root / "feed/onekvm-extensions"
            dest = root / "dest/preview/nanokvm-pro/0.2.0/onekvm-extensions"
            for directory in (history, dest):
                directory.mkdir(parents=True)
                package(directory, name, version=old)
                (directory / "Packages").write_text(
                    f"Package: {name}\nVersion: {old}\nArchitecture: all\n\n"
                )
            package(ipks, name, version=old)
            package(ipks, name, version=new)
            env["FEED_DEST"] = str(root / "dest")
            subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"],
                           env=env, check=True, capture_output=True)
            for directory in (history, dest):
                self.assertFalse((directory / f"{name}_{old}_all.ipk").exists())
                self.assertIn(f"Version: {new}\n", (directory / "Packages").read_text())

    def test_transition_compares_highest_duplicate_version(self):
        with tempfile.TemporaryDirectory(prefix="feed-duplicate-test-") as tmp:
            root = Path(tmp)
            for side in ("before", "after"):
                (root / side / "main").mkdir(parents=True)

            def write(side, versions):
                (root / side / "main/Packages").write_text("".join(
                    f"Package: tool\nVersion: {version}\nArchitecture: all\n\n"
                    for version in versions))

            command = ["python3", str(REPO / "scripts/check-feed-transition.py"),
                       str(root / "before"), str(root / "after"),
                       "--opkg-lib", str(INDEXER.parent)]
            for low, high in (("1.0-r9", "1.0-r10"), ("2.0-r99", "1:0.5-r1")):
                for versions in ((low, high), (high, low)):
                    with self.subTest(versions=versions):
                        write("before", versions)
                        write("after", [low])
                        result = subprocess.run(command, capture_output=True, text=True)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(f"downgraded: main/tool/all {high} -> {low}", result.stderr)
                        write("after", [high, low])
                        result = subprocess.run(command, capture_output=True, text=True)
                        self.assertEqual(result.returncode, 0, result.stderr)

    def test_publish_rejects_removing_destination_packages(self):
        with tempfile.TemporaryDirectory(prefix="feed-destination-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            _, env = self.feed_env(root)
            dest = root / "dest/preview/nanokvm-pro/0.2.0/main"
            dest.mkdir(parents=True)
            old_index = "Package: iperf3\nVersion: 3.21-r0\nArchitecture: all\n\n"
            (dest / "Packages").write_text(old_index)
            env["FEED_DEST"] = str(root / "dest")
            result = subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"],
                                    env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("removed: main/iperf3/all", result.stderr)
            self.assertEqual((dest / "Packages").read_text(), old_index)

    def test_release_channels_use_separate_signed_feeds(self):
        with tempfile.TemporaryDirectory(prefix="feed-channel-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks = root / "ipk/all"
            ipks.mkdir(parents=True)
            package(ipks, "onekvm-feed-metadata")
            env_file = root / "release.env"
            env_file.write_text("ONEKVM_MACHINE=onekvm-nanokvm\nONEKVM_RELEASE_CHANNEL=preview\n")
            env = os.environ.copy()
            for key in ("FEED_ROOT", "FEED_BASE_URL", "FEED_PRODUCT", "FEED_VERSION"):
                env.pop(key, None)
            env.update(
                DEPLOY_DIR_IPK=str(ipks.parent), GPG_HOME=str(self.signing),
                PATH=f"{INDEXER.parent}:{env.get('PATH', '')}",
            )
            for channel, prefix in [("preview", "preview/"), ("stable", "")]:
                with self.subTest(channel=channel):
                    result = subprocess.run([
                        "make", "--no-print-directory", f"ENV_FILE={env_file}",
                        f"OE_DIR={root}", f"ONEKVM_RELEASE_CHANNEL={channel}",
                        "feed", "stage",
                    ], cwd=REPO, env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    feed = root / "feeds" / channel / "nanokvm/0.2.0"
                    metadata = json.loads((feed / "channel.json").read_text())
                    self.assertEqual(metadata["release_channel"], channel)
                    base = f"https://pkg.onekvm.org/{prefix}nanokvm/0.2.0"
                    self.assertEqual(metadata["base_url"], base)
                    self.assertIn(f"src onekvm-main {base}/main\n", (feed / "feeds.conf.example").read_text())
                    index = feed / "main/Packages"
                    package_bytes = (ipks / "onekvm-feed-metadata_1.0_all.ipk").read_bytes()
                    self.assertIn(f"SHA256sum: {hashlib.sha256(package_bytes).hexdigest()}\n", index.read_text())
                    self.assertNotIn("MD5Sum:", index.read_text())
                    subprocess.run(["gpg", "--homedir", str(self.signing), "--verify", str(index) + ".asc", str(index)], check=True, capture_output=True)
                    packets = subprocess.run(["gpg", "--list-packets", str(index) + ".asc"], check=True, capture_output=True, text=True).stdout
                    self.assertIn(":signature packet: algo 19,", packets)
                    self.assertIn("digest algo 8,", packets)
            self.assertTrue((root / "feeds/preview/nanokvm/0.2.0/main/Packages").exists())

    def test_release_key_and_channel_publish_paths(self):
        with tempfile.TemporaryDirectory(prefix="feed-release-key-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks, env = self.feed_env(root)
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
                for channel, rel in [("preview", "preview/nanokvm-pro/0.2.0"), ("stable", "nanokvm-pro/0.2.0")]:
                    with self.subTest(channel=channel):
                        env["ONEKVM_RELEASE_CHANNEL"] = channel
                        env["FEED_ROOT"] = str(root / "feeds" / channel / "nanokvm-pro/0.2.0")
                        result = subprocess.run([str(REPO / "scripts/publish-feed.sh"), "publish"],
                                                env=env, capture_output=True, text=True, timeout=30)
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        published = root / "dest" / rel
                        index = published / "main/Packages"
                        self.assertTrue(index.is_file())
                        subprocess.run(["gpg", "--homedir", str(release_gpg), "--verify",
                                        str(index) + ".asc", str(index)], check=True, capture_output=True)
                        metadata = json.loads((published / "channel.json").read_text())
                        self.assertEqual(metadata["base_url"], f"https://pkg.onekvm.org/{rel}")
            finally:
                subprocess.run(["gpgconf", "--homedir", str(release_gpg), "--kill", "all"], check=False)

    def test_development_dependencies_and_explicit_machine_are_published(self):
        with tempfile.TemporaryDirectory(prefix="feed-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            ipks = root / "ipk/all"
            ipks.mkdir(parents=True)
            for name, deps in [
                ("onekvm-feed-metadata", ""),
                ("gcc", "musl-dev, libssp-nonshared-staticdev"),
                ("musl-dev", "linux-libc-headers-dev"),
                ("linux-libc-headers-dev", ""),
                ("libssp-nonshared-staticdev", ""),
                ("kernel-devsrc", "openssl-dev, libmpc-dev"),
                ("openssl-dev", ""),
                ("libmpc-dev", ""),
                ("gcc-dbg", ""),
            ]:
                package(ipks, name, deps)
            env_file = root / "machine.env"
            env_file.write_text("ONEKVM_MACHINE=onekvm-nanokvm-pro\n"
                                "ONEKVM_DEV_REPO_TEST=source|alias|/not-a-command\n")
            state = root / "state"
            state.mkdir()
            (state / "signing").symlink_to(self.keys.name, target_is_directory=True)
            env = os.environ.copy()
            env.pop("GPG_HOME", None)
            env.pop("SIGNING_DIR", None)
            env.update(
                ONEKVM_MACHINE="onekvm-nanokvm", ENV_FILE=str(env_file),
                DEPLOY_DIR_IPK=str(ipks.parent), FEED_ROOT=str(root / "feed"),
                ONEKVM_KAS_STATE_REL=str(state.relative_to(REPO)),
                FEED_PRODUCT="nanokvm", FEED_VERSION="0.2.0",
            )
            result = subprocess.run([str(REPO / "scripts/publish-feed.sh"), "stage"], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            index = root / "feed/main/Packages"
            text = index.read_text()
            for name in ["gcc", "musl-dev", "linux-libc-headers-dev", "libssp-nonshared-staticdev", "kernel-devsrc", "openssl-dev", "libmpc-dev"]:
                self.assertIn(f"Package: {name}\n", text)
            self.assertNotIn("Package: gcc-dbg\n", text)
            self.assertEqual(json.loads((root / "feed/channel.json").read_text())["machine"], "onekvm-nanokvm")
            subprocess.run(["gpg", "--homedir", str(self.signing), "--verify", str(index) + ".asc", str(index)], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
