import os
import re
import runpy
from pathlib import Path
import subprocess
import tempfile
import unittest

from importlib.util import module_from_spec, spec_from_file_location


ROOT = Path(__file__).resolve().parents[2] / "meta-onekvm"


class OpkgBaselineTests(unittest.TestCase):
    def test_empty_gio_module_cache_needs_no_emulator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            modules = root / "usr/lib/gio/modules"
            modules.mkdir(parents=True)
            cache = modules / "giomodule.cache"
            cache.write_text("stale\n")
            env = {**os.environ, "D": tmp, "libdir": "/usr/lib", "libexecdir": "/usr/libexec",
                   "binprefix": "missing-"}
            command = [str(ROOT / "postinst-intercepts/update_gio_module_cache")]
            subprocess.run(command, env=env, check=True)
            self.assertFalse(cache.exists())
            (modules / "libexample.so").touch()
            self.assertNotEqual(subprocess.run(command, env=env, capture_output=True).returncode, 0)

    def test_image_reports_every_unconfigured_package(self):
        source = (ROOT / "recipes-core/images/onekvm-image-common.inc").read_text()
        function = source.split("onekvm_assert_opkg_baseline() {", 1)[1].split("\n}", 1)[0]
        command = ["sh", "-c", 'bbfatal() { echo "$1" >&2; exit 1; }\n' + function, "check"]
        with tempfile.TemporaryDirectory() as tmp:
            status = Path(tmp) / "status"
            installed = "Package: musl\nStatus: install ok installed\n\n"
            status.write_text(installed)
            subprocess.run([*command, str(status)], check=True)
            status.write_text(installed + "Package: libglib-2.0-0\nStatus: install ok unpacked\n\n"
                              + "Package: other\nStatus: install prefer not-installed\n\n")
            result = subprocess.run([*command, str(status)], text=True, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("libglib-2.0-0", result.stderr)
            self.assertIn("other", result.stderr)
            self.assertNotIn("musl", result.stderr)

    def test_qa_only_accepts_declared_privileged_runtime_and_platform_dependencies(self):
        spec = spec_from_file_location("extension_qa", ROOT / "lib/onekvm/extension.py")
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        dependencies = ["libmosquitto1", "onekvm-samba-runtime",
                        "onekvm-kernel-module-cifs", "third-party-package", "libssl3"]
        self.assertEqual(module.unsupported_dependencies(dependencies),
                         ["libmosquitto1", "onekvm-samba-runtime", "third-party-package"])
        self.assertEqual(module.unsupported_dependencies(dependencies, "onekvm-samba-runtime", "onekvm-extension-samba"),
                         ["libmosquitto1", "third-party-package"])

    def test_qa_checks_component_dependencies_against_the_frontend_name(self):
        spec = spec_from_file_location("extension_qa", ROOT / "lib/onekvm/extension.py")
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        for package, dependency in sorted(module.COMPONENT_DEPENDENCIES):
            with self.subTest(package=package, dependency=dependency):
                self.assertEqual(module.unsupported_dependencies([dependency], package=package), [])
                self.assertEqual(module.unsupported_dependencies([dependency], package="onekvm-extension-probe"),
                                 [dependency])


    def test_dependency_policy_agrees_with_host_and_devkit_in_workspace(self):
        distro = ROOT.parent
        workspace = distro.parent
        host = distro / ".oe/worktrees/onekvm-extension-host/fix/extension-install-blockers"
        if not (host / "src/ipk.rs").is_file():
            host = workspace / "onekvm-extension-host"
        devkit = workspace / "onekvm-extension-devkit/tools/onekvm-ext"
        if not (host / "src/ipk.rs").is_file() or not devkit.is_file():
            self.skipTest("extension host and DevKit workspace checkouts are unavailable")

        qa = runpy.run_path(str(ROOT / "lib/onekvm/extension.py"))
        tool = runpy.run_path(str(devkit))
        ipk = (host / "src/ipk.rs").read_text()
        platform = ipk.split("const PLATFORM_DEPENDENCIES:", 1)[1].split("\n];", 1)[0]
        host_packages = set(re.findall(r'"([^"]+)"', platform))
        for module, constant in re.findall(r"crate::(\w+)::(\w+)", platform):
            source = (host / f"src/{module}.rs").read_text()
            value = re.search(rf'const {constant}\s*:\s*&str\s*=\s*"([^"]+)"', source)
            self.assertIsNotNone(value, f"missing host constant {module}::{constant}")
            host_packages.add(value[1])
        components = ipk.split("const COMPONENT_DEPENDENCIES:", 1)[1].split("\n];", 1)[0]
        host_components = set(re.findall(r'\(\s*"([^"]+)",\s*"([^"]+)"\s*,?\s*\)', components))
        self.assertEqual(host_packages, qa["PLATFORM_DEPENDENCIES"])
        self.assertEqual(host_packages, tool["PLATFORM_DEPENDENCIES"])
        self.assertEqual(host_components, qa["COMPONENT_DEPENDENCIES"])
        self.assertEqual(host_components, tool["COMPONENT_DEPENDENCIES"])
