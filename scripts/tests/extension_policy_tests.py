"""Cross-repository policy assertions run by make test extension-policy."""
import os
import re
import runpy
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "meta-onekvm"


class ExtensionPolicyTests(unittest.TestCase):
    def test_dependency_policy_agrees_with_host_and_devkit_in_workspace(self):
        host_root = os.environ.get("ONEKVM_POLICY_HOST_SOURCE")
        devkit_root = os.environ.get("ONEKVM_POLICY_DEVKIT_SOURCE")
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
        anchor = tool["SAMBA_REGISTERED_REVISION"]
        revision = registration[3]
        self.assertRegex(anchor, r"^[0-9a-f]{40}$")
        self.assertRegex(revision, r"^[0-9a-f]{40}$")
        workspace_source = ROOT.parent.parent / registration[1]
        samba_source = Path(os.environ.get("ONEKVM_POLICY_SAMBA_SOURCE", workspace_source))
        if samba_source.is_dir():
            ancestry = subprocess.run(
                ["git", "--no-replace-objects", "-C", str(samba_source),
                 "merge-base", "--is-ancestor", anchor, revision],
                capture_output=True, text=True,
            )
            self.assertEqual(ancestry.returncode, 0, ancestry.stderr or
                             "the pinned Samba source must descend from the registered revision")


if __name__ == "__main__":
    unittest.main()
