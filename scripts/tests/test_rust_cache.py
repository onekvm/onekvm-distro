"""Exercise configure cache recovery using the actual OE shell hooks."""
from pathlib import Path
import re
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
CLASS = REPO / "meta-onekvm/classes/onekvm-rust-cache.bbclass"
sys.path.insert(0, str(REPO / ".oe/bitbake/lib"))
try:
    import bb.data
    import bb.utils
except ImportError:
    bb = None


@unittest.skipIf(bb is None, "requires the workspace BitBake checkout")
class RustCachePolicyTests(unittest.TestCase):
    def policy(self, pn="application", cargo=True, vendoring=True, enabled=True,
               wrapper=""):
        d = bb.data.init()
        d.setVar("__inherit_cache", ["/classes/cargo_common.bbclass"] if cargo else [])
        d.setVar("PN", pn)
        d.setVar("BPN", pn.removesuffix("-native"))
        d.setVar("ONEKVM_RUST_CACHE", "1" if enabled else "0")
        d.setVar("CARGO_DISABLE_BITBAKE_VENDORING", "0" if vendoring else "1")
        d.setVar("CARGO_HOME", "${UNPACKDIR}/cargo_home")
        d.setVar("RUSTC_WRAPPER", wrapper)
        body = re.search(r"^python \(\) \{\n(.*?)^\}", CLASS.read_text(),
                         re.MULTILINE | re.DOTALL).group(1)
        namespace = {"bb": bb}
        exec("def apply(d):\n" + body, namespace)
        namespace["apply"](d)
        return d

    def test_compiler_bootstrap_and_cache_have_no_self_dependency(self):
        for options in ({"pn": "cargo-native"}, {"pn": "rust-native"}, {"pn": "rust"},
                        {"pn": "sccache-native", "enabled": False}):
            with self.subTest(options=options):
                d = self.policy(**options)
                self.assertFalse(d.getVar("DEPENDS"))
                self.assertFalse(d.getVar("RUSTC_WRAPPER"))

    def test_non_rust_recipes_and_opt_out_are_untouched(self):
        for options in ({"cargo": False}, {"enabled": False}):
            with self.subTest(options=options):
                d = self.policy(**options)
                self.assertFalse(d.getVar("DEPENDS"))
                self.assertFalse(d.getVarFlag("do_configure", "prefuncs"))

    def test_target_native_and_sdk_consumers_use_shared_cache(self):
        for pn in ("application", "application-native", "nativesdk-application"):
            with self.subTest(pn=pn):
                d = self.policy(pn=pn)
                self.assertIn("sccache-native", d.getVar("DEPENDS").split())
                self.assertEqual(d.getVarFlag("RUSTC_WRAPPER", "export"), "1")
                self.assertIn("onekvm_sccache_finish", d.getVarFlag("do_compile", "postfuncs"))

    def test_vendored_crates_remain_at_bitbake_unpack_location(self):
        d = self.policy()
        self.assertEqual(d.getVar("CARGO_HOME", False), "${UNPACKDIR}/cargo_home")
        d = self.policy(vendoring=False)
        self.assertEqual(d.getVar("CARGO_HOME", False), "${WORKDIR}/cargo-home")

    def test_existing_wrapper_is_preserved(self):
        d = self.policy(wrapper="custom-wrapper")
        self.assertEqual(d.getVar("RUSTC_WRAPPER"), "custom-wrapper")
        self.assertFalse(d.getVar("DEPENDS"))
        self.assertIn("onekvm_cargo_cache_save", d.getVarFlag("do_configure", "prefuncs"))

    def test_custom_target_content_changes_the_cache_key(self):
        body = re.search(r"^python onekvm_sccache_inputs \(\) \{\n(.*?)^\}",
                         CLASS.read_text(), re.MULTILINE | re.DOTALL).group(1)
        namespace = {"os": os, "bb": bb}
        exec("def apply(d):\n" + body, namespace)
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "riscv64-oe-linux-musl.json"
            spec.write_text('{"target-cpu": "generic"}')
            d = bb.data.init()
            d.setVar("RUST_TARGET_PATH", tmp)
            namespace["apply"](d)
            original = d.getVar("CARGO_ONEKVM_RUST_TARGET_HASH")
            namespace["apply"](d)
            self.assertEqual(original, d.getVar("CARGO_ONEKVM_RUST_TARGET_HASH"))
            spec.write_text('{"target-cpu": "c906"}')
            namespace["apply"](d)
            self.assertNotEqual(original, d.getVar("CARGO_ONEKVM_RUST_TARGET_HASH"))
            self.assertEqual(d.getVarFlag("CARGO_ONEKVM_RUST_TARGET_HASH", "export"), "1")

    def test_standard_library_change_invalidates_cargo_artifacts(self):
        body = re.search(r"^python onekvm_sccache_inputs \(\) \{\n(.*?)^\}",
                         CLASS.read_text(), re.MULTILINE | re.DOTALL).group(1)
        namespace = {"os": os, "bb": bb}
        exec("def apply(d):\n" + body, namespace)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            libs = root / "sysroot/usr/lib/rustlib/test/lib"
            libs.mkdir(parents=True)
            std = libs / "libstd.rlib"
            std.write_bytes(b"standard library v1")
            target = root / "build/target"
            target.mkdir(parents=True)
            artifact = target / "dependency.rlib"
            artifact.touch()
            d = bb.data.init()
            d.setVar("STAGING_DIR_HOST", str(root / "sysroot"))
            d.setVar("rustlibdir", "/usr/lib/rustlib/test/lib")
            d.setVar("B", str(root / "build"))
            namespace["apply"](d)
            original = d.getVar("CARGO_ONEKVM_RUST_TARGET_HASH")
            namespace["apply"](d)
            self.assertTrue(artifact.exists())
            std.write_bytes(b"standard library v2")
            namespace["apply"](d)
            self.assertNotEqual(original, d.getVar("CARGO_ONEKVM_RUST_TARGET_HASH"))
            self.assertFalse(target.exists())


class CargoCacheRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.build = self.root / "build with spaces"
        self.source = self.root / "source"
        self.target = self.build / "target"
        (self.target / "release").mkdir(parents=True)
        (self.target / "release/libdependency.rlib").write_bytes(b"compiled dependency")

    def hook(self, name):
        body = re.search(rf"^{name} \(\) \{{\n(.*?)^\}}", CLASS.read_text(),
                         re.MULTILINE | re.DOTALL).group(1)
        body = body.replace("${B}", str(self.build)).replace("${S}", str(self.source))
        subprocess.run(["sh", "-ec", body], check=True)

    def configure(self):
        self.hook("onekvm_cargo_cache_save")
        # cargo_common_do_configure unconditionally deletes B/target.
        shutil.rmtree(self.target, ignore_errors=True)
        self.hook("onekvm_cargo_cache_restore")

    def assert_dependency_preserved(self):
        self.assertEqual((self.target / "release/libdependency.rlib").read_bytes(),
                         b"compiled dependency")
        self.assertFalse((self.build / "target.keep").exists())

    def test_repeated_reconfigure_preserves_compiled_dependencies(self):
        self.configure()
        self.configure()
        self.assert_dependency_preserved()

    def test_retry_after_failed_configure_preserves_saved_dependencies(self):
        for replacement in (False, True):
            with self.subTest(replacement=replacement):
                self.hook("onekvm_cargo_cache_save")
                if replacement:
                    self.target.mkdir()
                    (self.target / "partial").touch()
                # Configure failed before its postfunc; a retry must keep the
                # original backup rather than replacing it with partial output.
                self.configure()
                self.assert_dependency_preserved()

    def test_first_configure_without_target(self):
        shutil.rmtree(self.target)
        self.configure()
        self.assertFalse(self.target.exists())

    def test_in_source_build_is_untouched(self):
        self.source = self.build
        self.hook("onekvm_cargo_cache_save")
        self.assert_dependency_preserved()
        self.hook("onekvm_cargo_cache_restore")
        self.assert_dependency_preserved()


class SccacheCleanupTests(unittest.TestCase):
    def run_cleanup(self, available):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wrapper = root / "mock cache"
            wrapper.write_text("#!/bin/sh\n" + (
                "if [ \"$1\" = --show-stats ]; then printf '%s\\n' '{\"requests\":3}'; fi\n"
                if available else "exit 2\n"))
            wrapper.chmod(0o755)
            body = re.search(r"^onekvm_sccache_finish \(\) \{\n(.*?)^\}",
                             CLASS.read_text(), re.MULTILINE | re.DOTALL).group(1)
            body = body.replace("${RUSTC_WRAPPER}", str(wrapper)).replace("${T}", str(root))
            result = subprocess.run(["sh", "-ec", "bbwarn() { echo \"$*\" >&2; };\n" + body],
                                    text=True, capture_output=True)
            stats = root / "sccache-stats.json"
            return result, stats.read_text() if stats.exists() else None

    def test_exited_cache_does_not_fail_a_completed_compile(self):
        result, stats = self.run_cleanup(False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("statistics are unavailable", result.stderr)
        self.assertIsNone(stats)

    def test_available_cache_statistics_are_preserved(self):
        result, stats = self.run_cleanup(True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"requests":3', stats)


if __name__ == "__main__":
    unittest.main()
