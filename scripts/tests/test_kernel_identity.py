"""Exercise the OE identity producer with real files, independent of BitBake."""
import json
from pathlib import Path
import re
import tempfile
import textwrap
import unittest

REPO = Path(__file__).resolve().parents[2]
CLASS = REPO / "meta-onekvm-bsp/classes/onekvm-kernel-identity.bbclass"


class Data(dict):
    def getVar(self, name):
        return self.get(name, "")

    def appendVar(self, name, value):
        self[name] = self.get(name, "") + value


class BB:
    @staticmethod
    def fatal(message):
        raise ValueError(message)


def run(name, data):
    source = re.search(r"python " + name + r"\(\) \{\n(.*?)\n\}", CLASS.read_text(), re.S)[1]
    exec(compile(textwrap.dedent(source), str(CLASS), "exec"), {"d": data, "bb": BB})


class KernelIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.build = self.root / "build"
        (self.build / "include/config").mkdir(parents=True)
        (self.build / "include/config/kernel.release").write_text("6.18-test\n")
        for name in ("vmlinux", ".config", "System.map", "Module.symvers"):
            (self.build / name).write_text("initial " + name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.data = Data(B=str(self.build), STAGING_KERNEL_BUILDDIR=str(self.shared),
                         MACHINE="onekvm-test", D=str(self.root / "image"),
                         nonarch_base_libdir="/usr/lib", PKGDEST=str(self.root / "packages"))

    def generate(self):
        run("onekvm_generate_kernel_identity", self.data)
        return json.loads((self.shared / "onekvm-kernel.json").read_text())

    def test_reproducible_identity_changes_for_each_abi_input_with_same_release(self):
        first = self.generate()
        self.assertEqual(first, self.generate())
        for name in ("vmlinux", ".config", "System.map", "Module.symvers"):
            with self.subTest(name=name):
                path = self.build / name
                original = path.read_bytes()
                path.write_bytes(original + b" changed")
                changed = self.generate()
                self.assertEqual(changed["release"], first["release"])
                self.assertNotEqual(changed["magic"], first["magic"])
                path.write_bytes(original)

    def test_missing_build_inputs_fail_instead_of_generating_weak_identity(self):
        (self.build / "Module.symvers").unlink()
        with self.assertRaises(ValueError):
            self.generate()

    def test_image_metadata_and_module_package_identity_are_identical(self):
        identity = self.generate()
        run("onekvm_install_kernel_identity", self.data)
        target = self.root / "image/usr/lib/modules/6.18-test"
        self.assertEqual(json.loads((target / "onekvm-kernel.json").read_text()), identity)
        self.assertEqual((target / "onekvm-kernel-magic").read_text().strip(), identity["magic"])
        self.data["PACKAGES"] = "onekvm-kernel-module-tun onekvm-kernel-modules-base onekvm-kernel-module-empty userspace"
        module = self.root / "packages/onekvm-kernel-module-tun/usr/lib/modules/6.18-test/tun.ko"
        module.parent.mkdir(parents=True)
        module.write_bytes(b"module")
        run("onekvm_kernel_ipk_metadata", self.data)
        for name in ("onekvm-kernel-module-tun", "onekvm-kernel-modules-base", "onekvm-kernel-module-empty"):
            self.assertIn("X-OneKVM-Kernel-Magic: " + identity["magic"],
                          self.data["PACKAGE_ADD_METADATA_IPK:" + name])
        self.assertNotIn("PACKAGE_ADD_METADATA_IPK:userspace", self.data)
