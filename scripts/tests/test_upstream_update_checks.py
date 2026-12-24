import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


yocto = load("check-yocto-updates")
kernel = load("check-kernel-updates")


class UpstreamUpdateTests(unittest.TestCase):
    def test_versions_are_compared_numerically(self):
        self.assertGreater(kernel.parse_version("6.18.68"), kernel.parse_version("6.18.67"))
        payload = json.dumps({"releases": [
            {"moniker": "stable", "version": "6.18.9"},
            {"moniker": "stable", "version": "6.18.68"},
            {"moniker": "stable", "version": "6.18.67"},
            {"moniker": "stable", "version": "6.19.1"},
        ]})
        self.assertEqual(kernel.parse_releases(payload, "6.18"), "6.18.68")

    def test_yocto_tag_dereference_and_common_tag(self):
        oe = "\n".join([
            "1111111111111111111111111111111111111111 refs/tags/yocto-6.0.5",
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa refs/tags/yocto-6.0.5^{}",
            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb refs/tags/yocto-6.0.6",
            "cccccccccccccccccccccccccccccccccccccccc refs/tags/yocto-6.0.6^{}",
        ])
        bitbake = "\n".join([
            "2222222222222222222222222222222222222222 refs/tags/yocto-6.0.5",
            "dddddddddddddddddddddddddddddddddddddddd refs/tags/yocto-6.0.5^{}",
            "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee refs/tags/yocto-6.0.6",
            "ffffffffffffffffffffffffffffffffffffffff refs/tags/yocto-6.0.6^{}",
        ])
        self.assertEqual(yocto.latest_common_tag(oe, bitbake, "6.0"),
                         ("yocto-6.0.6", "c" * 40, "f" * 40))
        with self.assertRaises(yocto.UpdateCheckError):
            yocto.latest_common_tag("a" * 40 + " refs/tags/yocto-6.0.7\n", bitbake, "6.0")

    def test_kas_update_round_trip_preserves_comments(self):
        source = """repos:\n  bitbake:\n    url: https://example/bitbake\n    tag: yocto-6.0.5 # pin\n    commit: oldbitbake\n    layers: {}\n  openembedded-core:\n    url: https://example/oe\n    tag: yocto-6.0.5\n    commit: oldoe\n    layers:\n      meta:\n  meta-openembedded:\n    url: https://example/meta\n    branch: wrynose\n    commit: oldmeta\n    layers: {}\n  meta-rauc:\n    url: https://example/rauc\n    branch: wrynose\n    commit: oldrauc\n    layers: {}\n"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "base.yml"
            path.write_text(source)
            self.assertEqual(yocto.parse_kas_pins(path)["bitbake"]["tag"], "yocto-6.0.5")
            yocto.update_kas_file(path, {
                "bitbake": {"tag": "yocto-6.0.6", "commit": "newbitbake"},
                "openembedded-core": {"tag": "yocto-6.0.6", "commit": "newoe"},
                "meta-openembedded": {"commit": "newmeta"},
                "meta-rauc": {"commit": "newrauc"},
            })
            updated = path.read_text()
            self.assertIn("tag: yocto-6.0.6 # pin", updated)
            self.assertIn("commit: newbitbake", updated)
            self.assertIn("# pin", updated)

    def test_kernel_update_round_trip(self):
        source = 'LINUX_VERSION = "6.18.67"\nSRC_URI[sha256sum] = "' + "a" * 64 + '"\n'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "linux.inc"
            path.write_text(source)
            self.assertEqual(kernel.parse_kernel_pin(path), ("6.18.67", "a" * 64))
            kernel.update_kernel_file(path, "6.18.68", "b" * 64)
            self.assertEqual(kernel.parse_kernel_pin(path), ("6.18.68", "b" * 64))

    def test_sha256_parser_rejects_missing_checksum(self):
        self.assertEqual(kernel.parse_sha256sums("a" * 64 + "  *linux-6.18.68.tar.xz\n", "6.18.68"), "a" * 64)
        with self.assertRaises(kernel.UpdateCheckError):
            kernel.parse_sha256sums("a" * 64 + "  *linux-6.18.67.tar.xz\n", "6.18.68")

    def test_kernel_check_uses_releases_and_checksum(self):
        releases = json.dumps({"releases": [{"moniker": "stable", "version": "6.18.68"}]})
        checksum = "b" * 64 + "  linux-6.18.68.tar.xz\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "linux.inc"
            path.write_text('LINUX_VERSION = "6.18.67"\nSRC_URI[sha256sum] = "' + "a" * 64 + '"\n')
            with mock.patch.object(kernel, "fetch_text", side_effect=[releases, checksum]):
                result = kernel.check(path)
            self.assertTrue(result["update"])
            self.assertEqual(result["sha256"], "b" * 64)

    def test_kernel_check_retries_a_stale_checksum_list(self):
        releases = json.dumps({"releases": [{"version": "6.18.68"}]})
        stale = "a" * 64 + "  linux-6.18.66.tar.xz\n"
        fresh = "b" * 64 + "  linux-6.18.68.tar.xz\n"
        with mock.patch.object(kernel, "parse_kernel_pin", return_value=("6.18.67", "a" * 64)):
            with mock.patch.object(kernel, "fetch_text", side_effect=[releases, stale, fresh]) as fetch:
                self.assertEqual(kernel.check()["sha256"], "b" * 64)
                fetch.assert_called_with(kernel.CHECKSUMS_FALLBACK_URL)

    def test_pending_kernel_checksum_skips_check_and_update(self):
        releases = json.dumps({"releases": [{"version": "6.18.71"}]})
        stale = "a" * 64 + "  linux-6.18.70.tar.xz\n"
        for command in ("--check", "--update"):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "output"
                summary = Path(directory) / "summary"
                env = {"GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary)}
                with (
                    mock.patch.dict(os.environ, env),
                    mock.patch.object(kernel, "parse_kernel_pin", return_value=("6.18.70", "a" * 64)),
                    mock.patch.object(kernel, "fetch_text", side_effect=[releases, stale, stale]),
                    mock.patch.object(kernel, "update_kernel_file") as write_pin,
                    mock.patch("sys.stdout", new_callable=io.StringIO) as stdout,
                ):
                    self.assertEqual(kernel.main([command]), 0)
                write_pin.assert_not_called()
                self.assertEqual(output.read_text().splitlines(),
                                 ["update=false", "current=6.18.70", "latest=6.18.71", "sha256="])
                self.assertIn("Skipped", stdout.getvalue())
                self.assertIn("linux-6.18.71.tar.xz", summary.read_text())

    def test_kernel_check_does_not_skip_invalid_checksums_or_fetch_errors(self):
        releases = json.dumps({"releases": [{"version": "6.18.71"}]})
        stale = "a" * 64 + "  linux-6.18.70.tar.xz\n"
        invalid = stale + "bad  linux-6.18.71.tar.xz\n"
        changed = "b" * 64 + "  linux-6.18.70.tar.xz\n"
        for response in (invalid, changed, "<html>unavailable</html>", "", TimeoutError()):
            with (
                self.subTest(response=response),
                mock.patch.object(kernel, "parse_kernel_pin", return_value=("6.18.70", "a" * 64)),
                mock.patch.object(kernel, "fetch_text", side_effect=[releases, stale, response]),
            ):
                with self.assertRaises((kernel.UpdateCheckError, TimeoutError)):
                    kernel.check()

    def test_current_kernel_still_requires_the_pinned_checksum(self):
        releases = json.dumps({"releases": [{"version": "6.18.70"}]})
        older = "b" * 64 + "  linux-6.18.69.tar.xz\n"
        changed = "b" * 64 + "  linux-6.18.70.tar.xz\n"
        with mock.patch.object(kernel, "parse_kernel_pin", return_value=("6.18.70", "a" * 64)):
            with mock.patch.object(kernel, "fetch_text", side_effect=[releases, older, older]):
                with self.assertRaises(kernel.MissingChecksum):
                    kernel.check()
            with mock.patch.object(kernel, "fetch_text", side_effect=[releases, changed]):
                with self.assertRaisesRegex(kernel.UpdateCheckError, "mismatch"):
                    kernel.check()


    def test_yocto_summary_links_upstream_changes(self):
        pins = {
            "bitbake": {"tag": "yocto-6.0.5", "commit": "1" * 40},
            "openembedded-core": {"tag": "yocto-6.0.5", "commit": "2" * 40},
            "meta-openembedded": {"branch": "wrynose", "commit": "a" * 40},
            "meta-rauc": {"branch": "wrynose", "commit": "c" * 40},
        }
        updates = {
            "bitbake": {"tag": "yocto-6.0.5", "commit": "1" * 40},
            "openembedded-core": {"tag": "yocto-6.0.5", "commit": "2" * 40},
            "meta-openembedded": {"commit": "b" * 40},
            "meta-rauc": {"commit": "c" * 40},
        }
        result = {"pins": pins, "latest_tag": "yocto-6.0.5", "updates": updates, "update": True}
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GITHUB_OUTPUT", None)
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            summary = yocto._write_outputs(result)
        self.assertIn(
            "- `meta-openembedded` changes: https://github.com/openembedded/meta-openembedded/compare/"
            + "a" * 40 + "..." + "b" * 40,
            summary,
        )
        self.assertNotIn("`meta-rauc` changes", summary)
        self.assertNotIn("release notes", summary)

        updates["openembedded-core"] = {"tag": "yocto-6.0.6", "commit": "3" * 40}
        updates["bitbake"] = {"tag": "yocto-6.0.6", "commit": "4" * 40}
        result["latest_tag"] = "yocto-6.0.6"
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GITHUB_OUTPUT", None)
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            summary = yocto._write_outputs(result)
        self.assertIn(
            "- `openembedded-core` release notes: "
            "https://docs.yoctoproject.org/migration-guides/release-notes-6.0.6.html",
            summary,
        )
        self.assertIn(
            "- `bitbake` changes: https://github.com/openembedded/bitbake/compare/yocto-6.0.5...yocto-6.0.6",
            summary,
        )

if __name__ == "__main__":
    unittest.main()
