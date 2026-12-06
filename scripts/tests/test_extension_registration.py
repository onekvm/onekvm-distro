#!/usr/bin/env python3
"""Catch the manifest/page ID regression before publishing extension IPKs."""
import sys
import unittest
from pathlib import Path

LAYER = Path(__file__).resolve().parents[2] / "meta-onekvm"
sys.path.insert(0, str(LAYER / "lib"))
from onekvm import BBIMPORTS
from onekvm.extension import onekvm_extension_page_registration_errors as check


class LayerRegistrationTests(unittest.TestCase):
    def test_extension_wrappers_and_library_registration(self):
        config = (LAYER / "conf/layer.conf").read_text()
        self.assertIn("addpylib ${LAYERDIR}/lib onekvm", config.splitlines())
        self.assertIn("extension", BBIMPORTS)

        source = (LAYER / "classes/onekvm-extension.bbclass").read_text()
        for wrapper, function in (
            ("onekvm_extension_prepare_ipk_metadata", "prepare_ipk_metadata"),
            ("onekvm_extension_storage_dependency", "storage_dependency"),
            ("do_onekvm_extension_qa", "qa"),
        ):
            with self.subTest(wrapper=wrapper):
                self.assertIn(
                    f"python {wrapper}() {{\n"
                    "    import onekvm.extension\n\n"
                    f"    onekvm.extension.{function}(d)\n"
                    "}",
                    source,
                )


class PageRegistrationTests(unittest.TestCase):
    def test_marketplace_legacy_registration_is_rejected(self):
        self.assertEqual(len(check("plugin-marketplace", "runtime.register('plugin-market', {});")), 1)

    def test_manifest_registration_is_accepted(self):
        self.assertEqual(check("plugin-marketplace", 'runtime.register("plugin-marketplace", {});'), [])

    def test_toolbox_item_has_separate_namespace(self):
        self.assertEqual(check("nanokvm-pro-hdmi-loopout", """
            runtime.toolbox.register('nanokvm-pro-hdmi-loopout', 'loopout', definition)
            runtime.register('nanokvm-pro-hdmi-loopout', definition)
        """), [])

    def test_dynamic_registration_is_left_to_runtime(self):
        self.assertEqual(check("dynamic", "runtime.register(extensionId, definition)"), [])


if __name__ == "__main__":
    unittest.main()
