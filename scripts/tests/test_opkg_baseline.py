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
        host_root = os.environ.get("ONEKVM_POLICY_HOST_SOURCE")
        devkit_root = os.environ.get("ONEKVM_POLICY_DEVKIT_SOURCE")
        if not host_root and not devkit_root:
            self.skipTest("set ONEKVM_POLICY_HOST_SOURCE and ONEKVM_POLICY_DEVKIT_SOURCE to the selected source worktrees")
        self.assertTrue(host_root and devkit_root,
                        "both ONEKVM_POLICY_HOST_SOURCE and ONEKVM_POLICY_DEVKIT_SOURCE are required")
        host = Path(host_root).resolve()
        devkit = Path(devkit_root).resolve() / "tools/onekvm-ext"
        self.assertTrue((host / "src/ipk.rs").is_file(), f"extension host source is missing at {host}")
        self.assertTrue(devkit.is_file(), f"DevKit tool is missing at {devkit}")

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

        privileged = (host / "src/privileged_runtime.rs").read_text()
        owner = re.search(r'const OWNER: &str = "([^"]+)"', privileged)[1]
        runtime = re.search(r'const PACKAGE: &str = "([^"]+)"', privileged)[1]
        self.assertIn("manifest.id != OWNER", privileged)
        self.assertIn("package != PACKAGE", privileged)
        self.assertIn("has_runtime != manifest.privileged_runtime.is_some()", privileged)
        self.assertIn("privileged_runtime::validate_dependency(&manifest, &dependencies)?", ipk)
        self.assertEqual(tool["PRIVILEGED_RUNTIME"], runtime)
        for package in (f"onekvm-extension-{owner}", "onekvm-extension-third-party"):
            for declared in (runtime, None, "third-party-runtime"):
                allowed = package == f"onekvm-extension-{owner}" and declared == runtime
                self.assertEqual(qa["unsupported_dependencies"]([runtime], declared, package) == [], allowed)
                self.assertEqual(tool["allows_privileged_dependency"](package, runtime, declared), allowed)

        registration = next(line.split("|") for line in (ROOT.parent / "kas/components-extensions.lock")
                            .read_text().splitlines() if line.startswith(f"{owner}|"))
        self.assertEqual(tool["SAMBA_REPOSITORY"], registration[2])
        self.assertEqual(tool["SAMBA_REGISTERED_REVISION"], registration[3])
