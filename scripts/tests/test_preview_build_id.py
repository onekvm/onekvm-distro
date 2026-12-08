"""Preview timestamp and image release-name compatibility checks."""

from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
TIMESTAMP = "20261208T010203Z"
TIMESTAMP_RE = re.compile(r"^[0-9]{8}T[0-9]{6}Z$")
PY_SKIP_CHECKOUT = ("import sys\n"
                    "if any(a.startswith('ONEKVM_KAS_CHECKOUT=') and a != 'ONEKVM_KAS_CHECKOUT='\n"
                    "       for a in sys.argv):\n"
                    "    sys.exit(0)\n")


class PreviewBuildIdTests(unittest.TestCase):
    def setUp(self):
        (REPO / ".oe").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix="preview-build-id-", dir=REPO / ".oe")
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def env(self, state, build):
        env = os.environ.copy()
        env.update(
            ONEKVM_MACHINE="onekvm-nanokvm",
            ONEKVM_KAS_STATE_REL=str((self.root / state).relative_to(REPO)),
            KAS_BUILD_DIR=f"/work/{self.root.name}-{build}",
            ONEKVM_BUILD_LOCK=str(self.root / f"build-{build}.lock"),
            ONEKVM_REPOS_LOCK=str(self.root / "repos.lock"),
            ONEKVM_BUILD_CONF="",
            ONEKVM_CONTAINER_ENGINE="docker",
            ONEKVM_SEED_GIT_MIRRORS="0", ONEKVM_SSTATE_DAYS="0",
        )
        for language in ("", "RUST_", "GO_", "NODE_"):
            env.pop(f"ONEKVM_{language}TOOLCHAIN", None)
        return env

    def run_host(self, env, command):
        return subprocess.Popen(
            [str(REPO / "scripts/kas.sh"), "--host-command", "/bin/sh", "-c", command],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )

    def run_recording_docker(self, env, kas_file):
        binaries = self.root / "bin"
        binaries.mkdir(exist_ok=True)
        docker = binaries / "docker"
        docker.write_text("""#!/usr/bin/env python3
""" + PY_SKIP_CHECKOUT + """import json, os, sys
from pathlib import Path
state = Path(os.environ['ONEKVM_KAS_TEST_STATE'])
print(json.dumps({'edition': (state / 'onekvm-edition.conf').read_text()}))
""")
        docker.chmod(0o755)
        env.update(ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
                   ONEKVM_KAS_TEST_STATE=str(REPO / env["ONEKVM_KAS_STATE_REL"]),
                   PATH=f"{binaries}:{env.get('PATH', '')}")
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", kas_file, "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout), result.stderr

    def test_preview_timestamp_override_is_forwarded_and_validated(self):
        env = self.env("preview", "preview")
        env.update(ONEKVM_RELEASE_CHANNEL="preview", ONEKVM_PREVIEW_TIMESTAMP=TIMESTAMP)
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        self.assertIn(f'ONEKVM_PREVIEW_TIMESTAMP = "{TIMESTAMP}"', container["edition"])
        self.assertTrue(TIMESTAMP_RE.fullmatch(TIMESTAMP))

        env = self.env("invalid", "invalid")
        env.update(ONEKVM_RELEASE_CHANNEL="preview", ONEKVM_PREVIEW_TIMESTAMP="bad")
        process = self.run_host(env, "exit 99")
        stdout, stderr = process.communicate(timeout=5)
        self.assertEqual(process.returncode, 2, stdout + stderr)
        self.assertIn("ONEKVM_PREVIEW_TIMESTAMP must use YYYYMMDDTHHMMSSZ", stderr)

    def test_preview_and_stable_build_id_and_bundle_formats(self):
        distro = (REPO / "meta-onekvm/conf/distro/onekvm.conf").read_text()
        build_id = (REPO / "meta-onekvm/classes/onekvm-build-id.bbclass").read_text()
        bundle = (REPO / "meta-onekvm/recipes-core/bundles/onekvm-rauc-bundle.inc").read_text()
        # BitBake rejects Python functions in configuration files.
        self.assertNotRegex(distro, r"(?m)^def ")
        self.assertRegex(distro, r'(?m)^INHERIT \+= ".*\bonekvm-build-id\b')
        self.assertIn('ONEKVM_BUILD_ID ?= "${@onekvm_build_id(d)}"', distro)
        self.assertIn('return "%s-preview-%s-%s"', build_id)
        self.assertIn('return "%s-%s-r%s"', build_id)
        self.assertIn('onekvm_build_id[vardepsexclude] = "DATETIME"', build_id)
        self.assertIn('RAUC_BUNDLE_VERSION = "${ONEKVM_BUILD_ID}"', bundle)

        preview = f"0.2.0-preview-{TIMESTAMP}-onekvm-nanokvm"
        stable = "0.2.0-onekvm-nanokvm-r30"
        self.assertRegex(preview, r"^0\.2\.0-preview-[0-9]{8}T[0-9]{6}Z-[A-Za-z0-9._-]+$")
        self.assertRegex(stable, r"^0\.2\.0-[A-Za-z0-9._-]+-r[0-9]+$")
        self.assertNotIn("-preview-", stable)

    def test_stable_edition_does_not_record_preview_timestamp(self):
        env = self.env("stable", "stable")
        env.update(ONEKVM_RELEASE_CHANNEL="stable", ONEKVM_PREVIEW_TIMESTAMP=TIMESTAMP)
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        self.assertIn('ONEKVM_RELEASE_CHANNEL = "stable"', container["edition"])
        self.assertNotIn("ONEKVM_PREVIEW_TIMESTAMP", container["edition"])

    def test_stage_install_image_accepts_preview_release_name(self):
        import importlib.util

        path = REPO / "scripts/stage-install-image.py"
        spec = importlib.util.spec_from_file_location("stage_install_image", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(module.RELEASE_IMAGE_NAME.fullmatch(
            "onekvm-nanokvm-preview-20261208T010203Z.img"))


if __name__ == "__main__":
    unittest.main()
