"""Exercise kas locking without starting a container or a BitBake build."""

from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest


REPO = Path(__file__).resolve().parents[2]
SCREEN_COMPONENT = next(line.split("|") for line in
                        (REPO / "kas/components-machines.lock").read_text().splitlines()
                        if line.startswith("screen-display-device|"))
WORKSPACE = Path(subprocess.check_output(
    [str(REPO / "scripts/build-config.sh"), "workspace"], text=True
).strip())
# kas.sh first starts the container for `kas checkout` of the layer repositories
# (ONEKVM_KAS_CHECKOUT set), then for the command. Stubs that report the command
# skip the checkout run.
SH_SKIP_CHECKOUT = 'case " $* " in *" ONEKVM_KAS_CHECKOUT= "*) ;; *) exit 0 ;; esac\n'
PY_SKIP_CHECKOUT = ("import sys\n"
                    "if any(a.startswith('ONEKVM_KAS_CHECKOUT=') and a != 'ONEKVM_KAS_CHECKOUT='\n"
                    "       for a in sys.argv):\n"
                    "    sys.exit(0)\n")


class KasStateTests(unittest.TestCase):
    def setUp(self):
        (REPO / ".oe").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix="kas-state-test-", dir=REPO / ".oe")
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
        )
        env.pop("ONEKVM_STATE_LOCK", None)
        # A developer's build.conf must not change these tests.
        env["ONEKVM_BUILD_CONF"] = ""
        # Nor may a developer's own extension lock.
        env["ONEKVM_LOCAL_COMPONENT_LOCK"] = str(self.root / "components-local.lock")
        # The stubs stand in for docker whatever this host runs.
        env["ONEKVM_CONTAINER_ENGINE"] = "docker"
        # Nor may they touch the real download mirrors or sstate cache.
        env.update(ONEKVM_SEED_GIT_MIRRORS="0", ONEKVM_SSTATE_DAYS="0")
        for language in ("", "RUST_", "GO_", "NODE_"):
            env.pop(f"ONEKVM_{language}TOOLCHAIN", None)
        return env

    def run_host(self, env, command):
        return subprocess.Popen(
            [str(REPO / "scripts/kas.sh"), "--host-command", "/bin/sh", "-c", command],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def finish(self, process):
        stdout, stderr = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 0, stdout + stderr)

    def test_component_release_branch_is_used_by_kas_and_bitbake(self):
        lock = self.root / "components.lock"
        output = self.root / "components.yml"
        revision = "1" * 40
        lock.write_text(
            f"example|example|https://github.com/onekvm/example.git|{revision}|"
            "oe-recipes|example,example-runtime|release/preview\n"
        )
        generator = REPO / "scripts/generate-component-kas.sh"
        subprocess.run([str(generator), str(lock), str(output)], check=True)
        config = output.read_text()
        self.assertIn("\nrepos:\n  example:\n    url: https://github.com/onekvm/example.git\n", config)
        self.assertIn(f"    branch: release/preview\n    commit: {revision}\n", config)
        self.assertIn("    layers:\n      oe-recipes:\n", config)
        for recipe in ("example", "example-runtime"):
            self.assertIn(
                f'ONEKVM_COMPONENT_GIT_URI:pn-{recipe} = '
                '"git://github.com/onekvm/example.git;protocol=https;branch=release/preview"',
                config,
            )
            self.assertIn(f'ONEKVM_COMPONENT_SRCREV:pn-{recipe} = "{revision}"', config)

        subprocess.run([str(generator), str(lock), str(output), "1"], check=True)
        config = output.read_text()
        self.assertNotIn("release/preview", config)
        self.assertIn("\nrepos:\n  example:\n    url: file:///sources/example\n", config)
        self.assertIn(f"    commit: {revision}\n    layers:\n      oe-recipes:\n", config)
        self.assertIn('"git:///sources/example;protocol=file;nobranch=1"', config)

        subprocess.run([str(generator), str(lock), str(output), "", "example"], check=True)
        config = output.read_text()
        self.assertIn("\nrepos: {}\n\nlocal_conf_header:\n", config)
        self.assertNotIn("\n  example:\n", config)
        self.assertIn('BBLAYERS:append = " /sources/example/oe-recipes"', config)
        for recipe in ("example", "example-runtime"):
            self.assertIn(f'ONEKVM_COMPONENT_SRCREV:pn-{recipe} = "{revision}"', config)
            self.assertIn(
                f'ONEKVM_COMPONENT_GIT_URI:pn-{recipe} = "git:///sources/example;protocol=file;nobranch=1"',
                config,
            )

        with lock.open("a") as records:
            records.write(f"other|other|https://github.com/onekvm/other.git|{revision}|meta-other|other\n")
        subprocess.run([str(generator), str(lock), str(output), "1", "example"], check=True)
        config = output.read_text()
        self.assertIn("\nrepos:\n  other:\n    url: file:///sources/other\n", config)
        self.assertNotIn("\n  example:\n", config)
        self.assertIn('BBLAYERS:append = " /sources/example/oe-recipes"', config)
        self.assertNotIn("BBLAYERS:append = \" /sources/other/", config)

    def test_x86_ui_mirror_preserves_recipe_pin_and_debug_worktree(self):
        lock = self.root / "empty.lock"
        lock.write_text("")
        output = self.root / "components.yml"
        generator = REPO / "scripts/generate-component-kas.sh"
        setting = "ONEKVM_COMPONENT_GIT_URI:pn-onekvm-ui"
        for mirror, debug, enabled in [("", "", False), ("1", "", True),
                                       ("1", "onekvm-ui", False)]:
            with self.subTest(mirror=mirror, debug=debug):
                subprocess.run([str(generator), str(lock), str(output), mirror, debug],
                               check=True)
                config = output.read_text()
                if enabled:
                    self.assertIn(
                        f'{setting}:onekvm-qemux86-64 = '
                        '"git:///sources/onekvm-ui;protocol=file;nobranch=1"', config)
                else:
                    self.assertNotIn(setting, config)
                self.assertNotIn("SRCREV:pn-onekvm-ui", config)

    def test_component_local_mirror_overrides_the_mmf_modules_source(self):
        mmf = next(line.split("|") for line in
                   (REPO / "kas/components-machines.lock").read_text().splitlines()
                   if line.startswith("video-soph-mmf|"))
        lock = self.root / "mmf.lock"
        lock.write_text("|".join(mmf[:7]) + "\n")
        output = self.root / "components.yml"
        generator = REPO / "scripts/generate-component-kas.sh"
        recipe = "onekvm-video-soph-mmf-modules"
        override = f"ONEKVM_COMPONENT_GIT_URI:pn-{recipe}"

        subprocess.run([str(generator), str(lock), str(output), "1"], check=True)
        config = output.read_text()
        self.assertIn(
            f'    {override} = "git:///sources/osdrv-sg200x;protocol=file;branch=sg200x-dev"\n',
            config,
        )
        self.assertNotIn(f"ONEKVM_COMPONENT_SRCREV:pn-{recipe}", config)
        self.assertNotIn("\n  osdrv-sg200x:\n", config)

        subprocess.run([str(generator), str(lock), str(output), ""], check=True)
        self.assertNotIn(override, output.read_text())

    def test_standalone_screen_sdk_source_uses_the_screen_pin_and_mirror(self):
        revision, branch = SCREEN_COMPONENT[3], SCREEN_COMPONENT[6]
        self.assertRegex(revision, r"^[0-9a-f]{40}$")
        self.assertEqual(branch, "main")
        recipe = next((REPO / "meta-onekvm/recipes-devtools/onekvm-screen-ui").glob("*.bb"))
        self.assertIn(f'ONEKVM_COMPONENT_SRCREV ??= "{revision}"', recipe.read_text())
        self.assertIn('git://github.com/onekvm/onekvm-screen-display.git;protocol=https;branch=main',
                      recipe.read_text())

        generator = REPO / "scripts/generate-component-kas.sh"
        output = self.root / "components.yml"
        for mirror in ("", "1"):
            subprocess.run([str(generator), str(REPO / "kas/components.lock"), str(output), mirror],
                           check=True)
            config = output.read_text()
            self.assertNotIn("\n  onekvm-screen-display:\n", config)
            override = ('ONEKVM_COMPONENT_GIT_URI:pn-onekvm-screen-ui-native = '
                        '"git:///sources/onekvm-screen-display;protocol=file;nobranch=1"')
            self.assertEqual(override in config, bool(mirror))

    def test_screen_component_source_modes(self):
        machine = "onekvm-nanokvm-pro"
        workspace = self.root / "workspace"
        workspace.mkdir()
        entries = subprocess.check_output(
            [str(REPO / "scripts/workspace-repos.sh"), machine], text=True
        )
        for entry in entries.splitlines():
            directory = entry.split("|", 1)[0]
            (workspace / directory).symlink_to(WORKSPACE / directory)
        for line in (REPO / "kas/components.lock").read_text().splitlines():
            if line and not line.startswith("#"):
                (workspace / line.split("|")[1] / ".git").mkdir(parents=True, exist_ok=True)
        for line in (REPO / "kas/components-machines.lock").read_text().splitlines():
            if not line or line.startswith("#"):
                continue
            fields = line.split("|")
            if machine in fields[8].split(",") and fields[1] != "onekvm-screen-display":
                (workspace / fields[1] / ".git").mkdir(parents=True, exist_ok=True)
        env = self.env("screen", "screen")
        env.update(ONEKVM_MACHINE=machine, ONEKVM_WORKSPACE_DIR=str(workspace),
                   KAS_WORK_DIR=str(self.root / "work"), ONEKVM_DISABLE_COMPONENTS="",
                   ONEKVM_DISABLE_PRIVATE_LAYER="1", ONEKVM_COMPONENT_TARGETS="")
        config = self.root / "screen/onekvm-components.yml"
        revision = SCREEN_COMPONENT[3]
        recipes = ("onekvm-device-screen-display", "onekvm-screen-ui-native")
        screen = workspace / "onekvm-screen-display"
        for mirror, debug_repo, url, uri in (
            ("", "", "https://github.com/onekvm/onekvm-screen-display.git",
             "git://github.com/onekvm/onekvm-screen-display.git;protocol=https;branch=main"),
            ("1", "", "file:///sources/onekvm-screen-display",
             "git:///sources/onekvm-screen-display;protocol=file;nobranch=1"),
            ("", "onekvm-screen-display", None,
             "git:///sources/onekvm-screen-display;protocol=file;nobranch=1"),
        ):
            with self.subTest(mirror=mirror, debug=debug_repo):
                if mirror:
                    screen.mkdir()
                    self.git("init", "-q", "-b", "public-main", cwd=screen)
                    self.git("commit", "-q", "--allow-empty", "-m", "screen", cwd=screen)
                env.update(ONEKVM_COMPONENT_LOCAL_MIRROR=mirror, ONEKVM_DEBUG_WORKTREES=debug_repo)
                container, _ = self.run_recording_docker(env, "kas/nanokvm-pro-system.yml")
                generated = config.read_text()
                if debug_repo:
                    self.assertNotIn("\n  onekvm-screen-display:\n", generated)
                    self.assertIn('BBLAYERS:append = " /sources/onekvm-screen-display/oe-recipes"',
                                  generated)
                else:
                    self.assertIn(f"  onekvm-screen-display:\n    url: {url}\n", generated)
                for recipe in recipes:
                    self.assertIn(f'ONEKVM_COMPONENT_SRCREV:pn-{recipe} = "{revision}"', generated)
                    self.assertIn(f'ONEKVM_COMPONENT_GIT_URI:pn-{recipe} = "{uri}"', generated)
                    self.assertEqual(f'EXTERNALSRC:pn-{recipe} = "/sources/onekvm-screen-display"'
                                     in container["debug"], bool(debug_repo))
        env.update(ONEKVM_COMPONENT_LOCAL_MIRROR="", ONEKVM_DEBUG_WORKTREES="")
        self.run_recording_docker(env, "kas/nanokvm-pro-firmware.yml")
        self.assertNotIn("  onekvm-screen-display:\n", config.read_text())

    def test_machine_components_are_filtered_by_machine(self):
        machine_repos = {
            line.split("|")[1]
            for line in (REPO / "kas/components-machines.lock").read_text().splitlines()
            if line and not line.startswith("#")
        }
        expected_by_machine = (
            ("onekvm-nanokvm", "kas/nanokvm-sd.yml", {
                "onekvm-extension-nanokvm-oled",
                "onekvm-extension-gpio-atx",
                "onekvm-extension-edid-editor",
                "onekvm-extension-plugin-marketplace",
                "onekvm-video-soph-mmf",
                "onekvm-capture-firmware",
            }),
            ("onekvm-nanokvm-pro", "kas/nanokvm-pro-system.yml", {
                "onekvm-extension-gpio-atx",
                "onekvm-extension-edid-editor",
                "onekvm-extension-plugin-marketplace",
                "onekvm-capture-firmware",
                "onekvm-extension-hdmi-loopout",
                "onekvm-video-ax630c",
                "onekvm-screen-display",
            }),
            ("onekvm-nanokvm-go", "kas/nanokvm-go-system.yml", {
                "onekvm-extension-edid-editor",
                "onekvm-extension-plugin-marketplace",
                "onekvm-video-ax630c",
                "onekvm-screen-display",
            }),
            ("onekvm-picokvm", "kas/picokvm-system.yml", {
                "onekvm-extension-edid-editor",
                "onekvm-screen-display",
            }),
            ("onekvm-qemux86-64", "kas/x86_64.yml", {
                "onekvm-extension-plugin-marketplace",
            }),
            ("onekvm-nanokvm", "kas/nanokvm-firmware.yml", set()),
        )
        for machine, kas_config, expected in expected_by_machine:
            with self.subTest(machine=machine, kas_config=kas_config):
                env = self.env("machines", "machines")
                env.update(ONEKVM_MACHINE=machine, ONEKVM_DISABLE_COMPONENTS="",
                           ONEKVM_DISABLE_PRIVATE_LAYER="1", ONEKVM_COMPONENT_LOCAL_MIRROR="",
                           ONEKVM_DEBUG_WORKTREES="", ONEKVM_COMPONENT_TARGETS="")
                self.run_recording_docker(env, kas_config)
                generated = (self.root / "machines/onekvm-components.yml").read_text()
                self.assertIn("  onekvm-extension-host:\n", generated)
                self.assertIn("  onekvm-extension-firewall:\n", generated)
                present = {repo for repo in machine_repos if f"  {repo}:\n" in generated}
                self.assertEqual(present, expected)

        env = self.env("machines", "machines")
        env.update(ONEKVM_MACHINE="onekvm-nanokvm", ONEKVM_DISABLE_COMPONENTS="",
                   ONEKVM_DISABLE_PRIVATE_LAYER="1", ONEKVM_COMPONENT_LOCAL_MIRROR="",
                   ONEKVM_DEBUG_WORKTREES="",
                   ONEKVM_COMPONENT_TARGETS="onekvm-video-soph-mmf-modules")
        self.run_recording_docker(env, "kas/nanokvm-firmware.yml")
        generated = (self.root / "machines/onekvm-components.yml").read_text()
        self.assertEqual({repo for repo in machine_repos if f"  {repo}:\n" in generated},
                         {"onekvm-video-soph-mmf"})

    def test_state_path_stays_inside_ignored_directory(self):
        for value in ["kas/custom", ".oe/../kas/custom", ".oe/./custom", ".oe/a b"]:
            with self.subTest(value=value):
                env = self.env("invalid", "invalid")
                env["ONEKVM_KAS_STATE_REL"] = value
                process = self.run_host(env, "exit 99")
                stdout, stderr = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 2, stdout + stderr)

    def test_container_uses_selected_channel_instead_of_stale_shared_config(self):
        shared = self.root / "shared"
        shared.mkdir()
        (shared / "onekvm-edition.conf").write_text('ONEKVM_RELEASE_CHANNEL = "preview"\n')
        binaries = self.root / "bin"
        binaries.mkdir()
        docker = binaries / "docker"
        docker.write_text('''#!/usr/bin/env python3
''' + PY_SKIP_CHECKOUT + '''import json, sys
from pathlib import Path
mounts = {}
for option, value in zip(sys.argv, sys.argv[1:]):
    if option == '-v':
        source, target, *_ = value.split(':')
        mounts[target] = Path(source)
config = mounts.get('/work/onekvm-edition.conf', mounts['/work'] / 'onekvm-edition.conf')
print(json.dumps({'config': config.read_text(), 'signing': str(mounts.get('/work/signing'))}))
''')
        docker.chmod(0o755)
        env = self.env("container", "container")
        env.update(
            ONEKVM_RELEASE_CHANNEL="stable", KAS_WORK_DIR=str(shared),
            ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
            ONEKVM_DEBUG_WORKTREES="", PATH=f"{binaries}:{env.get('PATH', '')}",
        )
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        container = json.loads(result.stdout)
        self.assertIn('ONEKVM_RELEASE_CHANNEL = "stable"', container["config"])
        self.assertEqual(container["signing"], str(self.root / "container/signing"))
        self.assertEqual((shared / "onekvm-edition.conf").read_text(), 'ONEKVM_RELEASE_CHANNEL = "preview"\n')

    def test_toolchains_default_to_prebuilt_and_follow_the_common_choice(self):
        env = self.env("toolchain", "toolchain")
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        for language in ("RUST", "GO", "NODE"):
            self.assertIn(f'ONEKVM_{language}_TOOLCHAIN = "prebuilt"', container["edition"])
        env.update(ONEKVM_TOOLCHAIN="source", ONEKVM_GO_TOOLCHAIN="prebuilt")
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        self.assertIn('ONEKVM_RUST_TOOLCHAIN = "source"', container["edition"])
        self.assertIn('ONEKVM_GO_TOOLCHAIN = "prebuilt"', container["edition"])
        self.assertIn('ONEKVM_NODE_TOOLCHAIN = "source"', container["edition"])
        for name in ("ONEKVM_TOOLCHAIN", "ONEKVM_NODE_TOOLCHAIN"):
            with self.subTest(name=name):
                process = self.run_host(dict(env, **{name: "binary"}), "exit 99")
                stdout, stderr = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 2, stdout + stderr)
                self.assertIn(f"{name} must be prebuilt or source", stderr)

    def test_build_tuning_and_proxy_forwarding(self):
        env = self.env("tuning", "tuning")
        for key in ("ONEKVM_CONTAINER_PIDS_LIMIT", "ONEKVM_JOBS",
                    "ONEKVM_BB_NUMBER_THREADS", "ONEKVM_PARALLEL_MAKE_JOBS",
                    "ONEKVM_ZSTD_THREADS", "ONEKVM_BB_PRESSURE_MAX_MEMORY",
                    "ONEKVM_RUST_CACHE", "ONEKVM_RUST_CACHE_SIZE",
                    "ONEKVM_SSTATE_MIRRORS", "ONEKVM_BB_HASHSERVE_UPSTREAM",
                    "http_proxy", "https_proxy", "no_proxy", "all_proxy",
                    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "ALL_PROXY"):
            env.pop(key, None)
        cpus = os.cpu_count() or 8
        expected_zstd = min(cpus, 8)
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        self.assertIn("--pids-limit=-1", container["args"])
        self.assertIn(f'BB_NUMBER_THREADS = "{cpus}"', container["edition"])
        self.assertIn(f'PARALLEL_MAKE = "-j {cpus}"', container["edition"])
        self.assertIn(f'ZSTD_THREADS = "{expected_zstd}"', container["edition"])
        self.assertIn('BB_PRESSURE_MAX_MEMORY = "20000"', container["edition"])
        self.assertIn('ONEKVM_RUST_CACHE = "1"', container["edition"])
        self.assertIn('ONEKVM_RUST_CACHE_SIZE = "200G"', container["edition"])
        self.assertNotIn("SSTATE_MIRRORS", container["edition"])
        self.assertNotIn("BB_HASHSERVE_UPSTREAM", container["edition"])

        env.update(
            ONEKVM_CONTAINER_PIDS_LIMIT="4096",
            ONEKVM_JOBS="12", ONEKVM_PARALLEL_MAKE_JOBS="6", ONEKVM_ZSTD_THREADS="4",
            ONEKVM_BB_PRESSURE_MAX_MEMORY="0", ONEKVM_RUST_CACHE="no",
            ONEKVM_RUST_CACHE_SIZE="50GiB",
            ONEKVM_SSTATE_MIRRORS="https://sstate.example.com/all/,https://backup.example.com/sstate",
            ONEKVM_BB_HASHSERVE_UPSTREAM="wss://hashserv.example.com/ws",
            https_proxy="http://127.0.0.1:7890", NO_PROXY="localhost,127.0.0.1",
        )
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        self.assertIn('BB_NUMBER_THREADS = "12"', container["edition"])
        self.assertIn('PARALLEL_MAKE = "-j 6"', container["edition"])
        self.assertIn('ZSTD_THREADS = "4"', container["edition"])
        self.assertIn('BB_PRESSURE_MAX_MEMORY = ""', container["edition"])
        self.assertIn('ONEKVM_RUST_CACHE = "0"', container["edition"])
        self.assertIn('ONEKVM_RUST_CACHE_SIZE = "50GiB"', container["edition"])
        self.assertIn(
            'SSTATE_MIRRORS = "file://.* https://sstate.example.com/all/PATH;downloadfilename=PATH '
            'file://.* https://backup.example.com/sstate/PATH;downloadfilename=PATH"',
            container["edition"],
        )
        self.assertIn('BB_HASHSERVE_UPSTREAM = "wss://hashserv.example.com/ws"', container["edition"])
        args = container["args"]
        image_idx = next(i for i, a in enumerate(args) if a.startswith("ghcr.io/siemens/kas/"))
        pre_image = args[:image_idx]
        self.assertIn("--pids-limit=4096", pre_image)
        self.assertIn("https_proxy=http://127.0.0.1:7890", pre_image)
        self.assertIn("NO_PROXY=localhost,127.0.0.1", pre_image)

        raw_mirror = "file://.* https://raw.example.com/PATH;downloadfilename=PATH"
        container, _ = self.run_recording_docker(
            dict(env, ONEKVM_SSTATE_MIRRORS=raw_mirror, ONEKVM_BB_HASHSERVE_UPSTREAM="off"),
            "kas/nanokvm-sd.yml",
        )
        self.assertIn(f'SSTATE_MIRRORS = "{raw_mirror}"', container["edition"])
        self.assertNotIn("BB_HASHSERVE_UPSTREAM", container["edition"])

        for name, bad, msg in (
            ("ONEKVM_JOBS", "0", "must be a positive integer"),
            ("ONEKVM_ZSTD_THREADS", "abc", "must be a positive integer"),
            ("ONEKVM_BB_PRESSURE_MAX_MEMORY", "-1", "must be 0 or a positive integer"),
            ("ONEKVM_RUST_CACHE", "maybe", "must be 0 or 1"),
            ("ONEKVM_RUST_CACHE_SIZE", "bad size", "must be a size"),
            ("ONEKVM_SSTATE_MIRRORS", "ftp://bad.example/sstate", "must start with http://"),
            ("ONEKVM_SSTATE_MIRRORS", 'https://bad.example/"inject', "unsupported characters"),
            ("ONEKVM_BB_HASHSERVE_UPSTREAM", "not-a-host", "must be host:port"),
        ):
            with self.subTest(name=name, bad=bad):
                process = self.run_host(dict(env, **{name: bad}), "exit 99")
                stdout, stderr = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 2, stdout + stderr)
                self.assertIn(msg, stderr)

    def test_runtime_extension_worktree_keeps_upstream_runtime_source(self):
        binaries = self.root / "bin"
        binaries.mkdir()
        docker = binaries / "docker"
        docker.write_text('#!/bin/sh\n' + SH_SKIP_CHECKOUT + 'cat "$ONEKVM_KAS_TEST_DEBUG_CONFIG"\n')
        docker.chmod(0o755)
        env = self.env("runtime", "runtime")
        env.update(
            ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
            ONEKVM_DEBUG_WORKTREES="onekvm-extension-easytier,onekvm-extension-firewall",
            ONEKVM_KAS_TEST_DEBUG_CONFIG=str(self.root / "runtime/onekvm-debug-worktrees.yml"),
            PATH=f"{binaries}:{env.get('PATH', '')}",
        )
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('ONEKVM_EXTENSION_SOURCE:pn-onekvm-extension-easytier = "/sources/onekvm-extension-easytier"', result.stdout)
        self.assertNotIn('EXTERNALSRC:pn-onekvm-extension-easytier', result.stdout)
        # Firewall has no bundled runtime: the whole worktree is its source.
        self.assertIn('EXTERNALSRC:pn-onekvm-extension-firewall = "/sources/onekvm-extension-firewall"', result.stdout)
        self.assertNotIn('ONEKVM_EXTENSION_SOURCE:pn-onekvm-extension-firewall', result.stdout)
        # The source revision and build number live in the recipe's revision file.
        state = self.root / "runtime"
        self.assertIn('ONEKVM_DEBUG_REVISION_FILE:pn-onekvm-extension-easytier = '
                      f'"/repo/{state.relative_to(REPO)}/revisions/onekvm-extension-easytier"', result.stdout)
        self.assertNotIn('ONEKVM_EXTENSION_SOURCE_REV', result.stdout)
        revision = (state / "revisions/onekvm-extension-easytier").read_text().splitlines()
        self.assertRegex(revision[0], r'^EXTENSION_SOURCE_REV=[0-9a-f]{40}$')
        self.assertRegex(revision[1], r'^PR_SUFFIX=\.debug[0-9]{14}$')
        self.assertEqual(len(revision), 2)

    def run_with_workspace(self, private_layer, core_source, omit=(), **extra):
        """Run kas.sh against links to the real workspace; return the result."""
        workspace = self.root / "workspace"
        workspace.mkdir()
        real = WORKSPACE
        for entry in real.iterdir():
            if entry.name not in ("meta-onekvm-private", "onekvm-core", *omit):
                (workspace / entry.name).symlink_to(entry)
        if core_source:
            (workspace / "onekvm-core").symlink_to(real / "onekvm-core")
        if private_layer:
            (workspace / "meta-onekvm-private/conf").mkdir(parents=True)
            (workspace / "meta-onekvm-private/conf/layer.conf").write_text("")
        binaries = self.root / "bin"
        binaries.mkdir()
        docker = binaries / "docker"
        docker.write_text(
            "#!/usr/bin/env python3\n"
            + PY_SKIP_CHECKOUT +
            "from pathlib import Path\n"
            "repo = next(value.split(':')[0] for option, value in zip(sys.argv, sys.argv[1:])\n"
            "            if option == '-v' and value.split(':')[1] == '/repo')\n"
            "for argument in sys.argv:\n"
            "    for config in argument.split(':'):\n"
            "        if config.endswith('onekvm-private-layer.yml'):\n"
            "            print(Path(repo, config.removeprefix('/repo/')).read_text())\n"
        )
        docker.chmod(0o755)
        env = self.env("private", "private")
        env.pop("ONEKVM_DEBUG_WORKTREES", None)
        env.pop("ONEKVM_DISABLE_PRIVATE_LAYER", None)
        env.update(
            ONEKVM_WORKSPACE_DIR=str(workspace),
            ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
            PATH=f"{binaries}:{env.get('PATH', '')}",
            **extra,
        )
        return subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )

    def test_private_layer_builds_core_from_source(self):
        result = self.run_with_workspace(private_layer=True, core_source=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('BBLAYERS:append = " /sources/meta-onekvm-private"', result.stdout)

    def test_private_layer_can_be_disabled(self):
        result = self.run_with_workspace(private_layer=True, core_source=True,
                                         ONEKVM_DISABLE_PRIVATE_LAYER="1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("BBLAYERS", result.stdout)
        self.assertFalse((self.root / "private/onekvm-private-layer.yml").exists())

    def test_private_layer_needs_core_source(self):
        result = self.run_with_workspace(private_layer=True, core_source=False)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("onekvm-core (meta-onekvm-private builds Core from it)", result.stderr)

    def test_missing_workspace_repository_points_to_setup(self):
        manifest = self.root / "workspace-repos-test"
        manifest.write_text("sample-repo|sample-repo|onekvm-nanokvm-pro|main\n")
        result = self.run_with_workspace(private_layer=False, core_source=False,
                                         omit=("sample-repo",),
                                         ONEKVM_MACHINE="onekvm-nanokvm-pro",
                                         ONEKVM_WORKSPACE_REPOS_FILE=str(manifest))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("sample-repo (run make workspace setup)", result.stderr)

    def test_extension_checkouts_are_not_required(self):
        result = self.run_with_workspace(private_layer=False, core_source=False,
                                         omit=("onekvm-extension-vnc", "ax620e_sdk"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_without_private_layer_core_source_is_optional(self):
        result = self.run_with_workspace(private_layer=False, core_source=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("BBLAYERS", result.stdout)

    def test_terminal_worktree_keeps_terminal_and_codex_runtime_dependencies(self):
        workspace = self.root / "workspace"
        terminal = workspace / "onekvm-extension-terminal"
        terminal.mkdir(parents=True)
        self.git("init", "-q", cwd=terminal)
        env = self.env("codex", "codex")
        env.update(
            ONEKVM_WORKSPACE_DIR=str(workspace),
            ONEKVM_DISABLE_PRIVATE_LAYER="1",
            ONEKVM_DEBUG_WORKTREES=terminal.name,
            ONEKVM_COMPONENT_TARGETS="onekvm-extension-firewall",
        )
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        config = container["debug"]
        for recipe in ("terminal", "codex"):
            self.assertIn(
                f'EXTERNALSRC:pn-onekvm-extension-{recipe} = "/sources/{terminal.name}"', config)
            self.assertIn(
                f'ONEKVM_COMPONENT_SRCREV:pn-onekvm-extension-{recipe} = "{"0" * 40}"', config)
        self.assertNotIn("ASSUME_PROVIDED", config)
        self.assertNotIn("RDEPENDS:", config)
        self.assertNotIn("INSANE_SKIP", config)

    def test_screen_elements_worktree_preserves_recall_runtime_dependencies(self):
        workspace = self.root / "workspace"
        repos = ("onekvm-extension-screen-elements", "onekvm-extension-recall")
        for repo in repos:
            (workspace / repo).mkdir(parents=True)
            self.git("init", "-q", cwd=workspace / repo)
        env = self.env("screen-elements", "screen-elements")
        env.update(
            ONEKVM_WORKSPACE_DIR=str(workspace),
            ONEKVM_DISABLE_PRIVATE_LAYER="1",
            ONEKVM_DEBUG_WORKTREES=",".join(repos),
            ONEKVM_COMPONENT_TARGETS="onekvm-extension-screen-elements onekvm-extension-firewall",
        )
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        config = container["debug"]
        for repo in repos:
            self.assertIn(f'EXTERNALSRC:pn-{repo} = "/sources/{repo}"', config)
            self.assertIn(f'BBLAYERS:append = " /sources/{repo}/oe-recipes"', config)
        self.assertNotIn("ASSUME_PROVIDED", config)
        self.assertNotIn("RDEPENDS:", config)
        self.assertNotIn("INSANE_SKIP", config)

    def test_screen_elements_only_worktree_loads_recall_from_main(self):
        workspace = self.root / "workspace"
        screen_elements = workspace / "onekvm-extension-screen-elements"
        recall = workspace / "onekvm-extension-recall"
        screen_elements.mkdir(parents=True)
        recall.mkdir()
        self.git("init", "-q", cwd=screen_elements)
        self.git("init", "-q", "-b", "main", cwd=recall)
        self.git("commit", "-q", "--allow-empty", "-m", "recall main", cwd=recall)
        self.git("switch", "-q", "-c", "local-feature", cwd=recall)
        recall_main = self.root / "recall-main"
        self.git("worktree", "add", "-q", str(recall_main), "main", cwd=recall)
        env = self.env("screen-elements-only", "screen-elements-only")
        env.update(
            ONEKVM_WORKSPACE_DIR=str(workspace),
            ONEKVM_DISABLE_PRIVATE_LAYER="1",
            ONEKVM_DEBUG_WORKTREES=screen_elements.name,
            ONEKVM_COMPONENT_TARGETS=screen_elements.name,
        )
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        config = container["debug"]
        for repo in (screen_elements.name, recall.name):
            self.assertIn(f'EXTERNALSRC:pn-{repo} = "/sources/{repo}"', config)
            self.assertEqual(config.count(f'BBLAYERS:append = " /sources/{repo}/oe-recipes"'), 1)
        self.assertIn(f"{recall_main}:/sources/{recall.name}:rw", container["mounts"])
        self.assertNotIn("ASSUME_PROVIDED", config)
        self.assertNotIn("RDEPENDS:", config)
        self.assertNotIn("INSANE_SKIP", config)

    def test_screen_elements_only_worktree_uses_locked_recall_layer(self):
        workspace = self.root / "workspace"
        screen_elements = workspace / "onekvm-extension-screen-elements"
        screen_elements.mkdir(parents=True)
        self.git("init", "-q", cwd=screen_elements)
        env = self.env("locked-recall", "locked-recall")
        Path(env["ONEKVM_LOCAL_COMPONENT_LOCK"]).write_text(
            f"recall|onekvm-extension-recall|https://example.invalid/recall.git|{'1' * 40}|"
            "oe-recipes|onekvm-extension-recall\n"
        )
        env.update(
            ONEKVM_WORKSPACE_DIR=str(workspace),
            ONEKVM_DISABLE_PRIVATE_LAYER="1",
            ONEKVM_DISABLE_COMPONENTS="",
            ONEKVM_COMPONENT_LOCAL_MIRROR="",
            ONEKVM_DEBUG_WORKTREES=screen_elements.name,
            ONEKVM_COMPONENT_TARGETS=screen_elements.name,
        )
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        components = (self.root / "locked-recall/onekvm-components.yml").read_text()
        self.assertIn("  onekvm-extension-recall:\n", components)
        self.assertNotIn("onekvm-extension-recall", container["debug"])

    def test_screen_elements_only_worktree_requires_a_recall_source(self):
        workspace = self.root / "workspace"
        screen_elements = workspace / "onekvm-extension-screen-elements"
        screen_elements.mkdir(parents=True)
        self.git("init", "-q", cwd=screen_elements)
        env = self.env("missing-recall", "missing-recall")
        env.update(
            ONEKVM_WORKSPACE_DIR=str(workspace),
            ONEKVM_DISABLE_PRIVATE_LAYER="1",
            ONEKVM_DISABLE_COMPONENTS="",
            ONEKVM_COMPONENT_LOCAL_MIRROR="",
            ONEKVM_DEBUG_WORKTREES=screen_elements.name,
            ONEKVM_COMPONENT_TARGETS=screen_elements.name,
        )
        _, stderr = self.run_recording_docker(env, "kas/nanokvm-sd.yml", expected_status=2)
        self.assertIn(f"The {screen_elements.name} debug source needs the onekvm-extension-recall layer", stderr)
        self.assertIn(f'Register it in {env["ONEKVM_LOCAL_COMPONENT_LOCK"]}', stderr)
        self.assertIn(f'check out the repository at {workspace / "onekvm-extension-recall"}', stderr)

    def test_locked_recall_debug_layer_is_added_once(self):
        workspace = self.root / "workspace"
        screen_elements = "onekvm-extension-screen-elements"
        recall = "onekvm-extension-recall"
        for repo in (screen_elements, recall):
            (workspace / repo).mkdir(parents=True)
            self.git("init", "-q", cwd=workspace / repo)
        env = self.env("locked-debug-recall", "locked-debug-recall")
        Path(env["ONEKVM_LOCAL_COMPONENT_LOCK"]).write_text(
            f"recall|{recall}|https://example.invalid/recall.git|{'1' * 40}|oe-recipes|{recall}\n"
        )
        env.update(
            ONEKVM_WORKSPACE_DIR=str(workspace),
            ONEKVM_DISABLE_PRIVATE_LAYER="1",
            ONEKVM_DISABLE_COMPONENTS="",
            ONEKVM_COMPONENT_LOCAL_MIRROR="",
            ONEKVM_DEBUG_WORKTREES=f"{screen_elements},{recall}",
            ONEKVM_COMPONENT_TARGETS=screen_elements,
        )
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        components = (self.root / "locked-debug-recall/onekvm-components.yml").read_text()
        append = f'BBLAYERS:append = " /sources/{recall}/oe-recipes"'
        self.assertEqual(components.count(append), 1)
        self.assertNotIn(append, container["debug"])
        self.assertIn(f'EXTERNALSRC:pn-{recall} = "/sources/{recall}"', container["debug"])
        self.assertNotIn(f"  {recall}:\n", components)

    def test_u_boot_worktree_builds_only_the_go_u_boot(self):
        binaries = self.root / "bin"
        binaries.mkdir()
        docker = binaries / "docker"
        docker.write_text('#!/bin/sh\n' + SH_SKIP_CHECKOUT + 'cat "$ONEKVM_KAS_TEST_DEBUG_CONFIG"\n')
        docker.chmod(0o755)
        env = self.env("u-boot", "u-boot")
        env.update(
            ONEKVM_MACHINE="onekvm-nanokvm-go",
            ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
            ONEKVM_DEBUG_WORKTREES="onekvm-u-boot",
            ONEKVM_KAS_TEST_DEBUG_CONFIG=str(self.root / "u-boot/onekvm-debug-worktrees.yml"),
            PATH=f"{binaries}:{env.get('PATH', '')}",
        )
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-go-sd.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('EXTERNALSRC:pn-onekvm-go-uboot = "/sources/onekvm-u-boot"', result.stdout)
        self.assertEqual(result.stdout.count("EXTERNALSRC:pn-"), 1)

    def test_u_boot_worktree_builds_only_the_picokvm_u_boot(self):
        binaries = self.root / "bin"
        binaries.mkdir()
        docker = binaries / "docker"
        docker.write_text('#!/bin/sh\n' + SH_SKIP_CHECKOUT + 'cat "$ONEKVM_KAS_TEST_DEBUG_CONFIG"\n')
        docker.chmod(0o755)
        env = self.env("u-boot", "u-boot")
        env.update(
            ONEKVM_MACHINE="onekvm-picokvm",
            ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
            ONEKVM_DEBUG_WORKTREES="onekvm-u-boot",
            ONEKVM_KAS_TEST_DEBUG_CONFIG=str(self.root / "u-boot/onekvm-debug-worktrees.yml"),
            PATH=f"{binaries}:{env.get('PATH', '')}",
        )
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/picokvm-firmware.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('EXTERNALSRC:pn-onekvm-picokvm-uboot = "/sources/onekvm-u-boot"', result.stdout)
        self.assertEqual(result.stdout.count("EXTERNALSRC:pn-"), 1)

    def git(self, *arguments, cwd):
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
               "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
        return subprocess.run(["git", *arguments], cwd=cwd, env=env, check=True,
                              capture_output=True, text=True, timeout=30).stdout.strip()

    def run_recording_docker(self, env, kas_file, *, expected_status=0):
        """Run kas.sh with a docker stub that reports its mounts and inputs."""
        binaries = self.root / "bin"
        binaries.mkdir(exist_ok=True)
        docker = binaries / "docker"
        docker.write_text('''#!/usr/bin/env python3
''' + PY_SKIP_CHECKOUT + '''import json, os, sys
from pathlib import Path
mounts = [value for option, value in zip(sys.argv, sys.argv[1:]) if option == '-v']
state = Path(os.environ['ONEKVM_KAS_TEST_STATE'])
debug = state / 'onekvm-debug-worktrees.yml'
print(json.dumps({
    'args': sys.argv[1:],
    'mounts': mounts,
    'edition': (state / 'onekvm-edition.conf').read_text(),
    'debug': debug.read_text() if debug.exists() else '',
}))
''')
        docker.chmod(0o755)
        env.setdefault("ONEKVM_DISABLE_COMPONENTS", "1")
        env.update(ONEKVM_DISABLE_DEV_REPOS="1",
                   ONEKVM_KAS_TEST_STATE=str(REPO / env["ONEKVM_KAS_STATE_REL"]),
                   PATH=f"{binaries}:{env.get('PATH', '')}")
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", kas_file, "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, expected_status, result.stdout + result.stderr)
        if expected_status:
            self.assertEqual(result.stdout, "")
            return None, result.stderr
        return json.loads(result.stdout), result.stderr

    def test_optional_layers_are_loaded_only_for_matching_targets(self):
        workspace = self.root / "workspace"
        conf = workspace / "meta-onekvm-private/conf"
        conf.mkdir(parents=True)
        entries = subprocess.check_output(
            [str(REPO / "scripts/workspace-repos.sh"), "onekvm-nanokvm"], text=True
        )
        for entry in entries.splitlines():
            directory = entry.split("|", 1)[0]
            (workspace / directory).symlink_to(WORKSPACE / directory)

        private = "sample-private"
        other = "other-private"
        (workspace / private / ".git").mkdir(parents=True)
        (conf / "components.lock").write_text(
            f"sample|{private}|file:///sources/{private}|{'1' * 40}|oe-recipes|sample,sample-helper\n"
            f"other|{other}|file:///sources/{other}|{'2' * 40}|oe-recipes|other\n"
        )
        state = self.root / "components"
        optional = {private, other, "onekvm-extension-samba", "onekvm-extension-cloudflare-tunnel",
                    "onekvm-extension-wireguard", "onekvm-extension-ip-tunnels",
                    "onekvm-extension-mcp", "onekvm-extension-terminal"}
        for targets, expected in (
            ("sample-helper", {private}),
            ("onekvm-extension-samba", {"onekvm-extension-samba"}),
            ("cloudflared", {"onekvm-extension-cloudflare-tunnel"}),
            ("packagegroup-onekvm-feed-tools", {"onekvm-extension-wireguard", "onekvm-extension-ip-tunnels"}),
            ("onekvm-extension-codex", {"onekvm-extension-terminal", "onekvm-extension-mcp"}),
            ("", set()),
        ):
            with self.subTest(targets=targets):
                env = self.env("components", "components")
                env.update(ONEKVM_WORKSPACE_DIR=str(workspace),
                           ONEKVM_DISABLE_COMPONENTS="", ONEKVM_DISABLE_PRIVATE_LAYER="1",
                           ONEKVM_COMPONENT_LOCAL_MIRROR="", ONEKVM_DEBUG_WORKTREES="",
                           ONEKVM_COMPONENT_TARGETS=targets)
                self.run_recording_docker(env, "kas/nanokvm-sd.yml")
                generated = (state / "onekvm-components.yml").read_text()
                self.assertIn("  onekvm-extension-host:\n", generated)
                self.assertEqual({repo for repo in optional if f"  {repo}:\n" in generated}, expected)
                if targets == "sample-helper":
                    self.assertIn(f"    url: file:///sources/{private}", generated)
                    self.assertIn(f'ONEKVM_COMPONENT_GIT_URI:pn-sample-helper = '
                                  f'"git:///sources/{private};protocol=file;nobranch=1"', generated)

    def local_extension_workspace(self):
        """Return a workspace holding only an extension listed in the local lock."""
        workspace = self.root / "workspace"
        repository = "onekvm-extension-hello"
        layer = workspace / repository / "oe-recipes"
        (layer / "conf").mkdir(parents=True)
        (layer / "conf/layer.conf").write_text("")
        subprocess.run(["git", "init", "-q", str(workspace / repository)], check=True)
        (self.root / "components-local.lock").write_text(
            "# key|repository|URL|commit|layer|recipes\n"
            f"hello|{repository}|file:///sources/{repository}|{'3' * 40}|oe-recipes|onekvm-extension-hello\n"
        )
        return workspace, repository

    def test_local_lock_adds_requested_and_debug_extensions(self):
        workspace, repository = self.local_extension_workspace()
        state = self.root / "local"
        for targets, debug, present in (
            ("onekvm-extension-hello", "", True),
            ("", "", False),
            ("", repository, True),
        ):
            with self.subTest(targets=targets, debug=debug):
                env = self.env("local", "local")
                env.update(ONEKVM_WORKSPACE_DIR=str(workspace),
                           ONEKVM_DISABLE_COMPONENTS="", ONEKVM_DISABLE_PRIVATE_LAYER="1",
                           ONEKVM_DISABLE_DEV_REPOS="1", ONEKVM_COMPONENT_LOCAL_MIRROR="",
                           ONEKVM_DEBUG_WORKTREES=debug, ONEKVM_COMPONENT_TARGETS=targets)
                self.run_recording_docker(env, "kas/nanokvm-sd.yml")
                generated = (state / "onekvm-components.yml").read_text()
                self.assertEqual("ONEKVM_COMPONENT_SRCREV:pn-onekvm-extension-hello" in generated, present)
                if debug:
                    self.assertNotIn(f"  {repository}:\n", generated)
                    self.assertIn(f'BBLAYERS:append = " /sources/{repository}/oe-recipes"', generated)
                    worktrees = (state / "onekvm-debug-worktrees.yml").read_text()
                    self.assertIn(f'EXTERNALSRC:pn-onekvm-extension-hello = "/sources/{repository}"', worktrees)
                elif present:
                    self.assertIn(f"  {repository}:\n    url: file:///sources/{repository}\n", generated)

    def test_local_lock_maps_debug_worktree_recipes_without_components(self):
        workspace, repository = self.local_extension_workspace()
        env = self.env("local-off", "local-off")
        env.update(ONEKVM_WORKSPACE_DIR=str(workspace), ONEKVM_DISABLE_COMPONENTS="1",
                   ONEKVM_DISABLE_PRIVATE_LAYER="1", ONEKVM_DISABLE_DEV_REPOS="1",
                   ONEKVM_DEBUG_WORKTREES=repository)
        self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        worktrees = (self.root / "local-off/onekvm-debug-worktrees.yml").read_text()
        self.assertIn(f'EXTERNALSRC:pn-onekvm-extension-hello = "/sources/{repository}"', worktrees)

    def test_cloud_and_host_debug_worktrees_preserve_runtime_dependencies(self):
        workspace = self.root / "workspace"
        repos = ("onekvm-extension-cloud", "onekvm-extension-host")
        for repo in repos:
            (workspace / repo).mkdir(parents=True)
            self.git("init", "-q", cwd=workspace / repo)
        env = self.env("cloud-host", "cloud-host")
        env.update(ONEKVM_WORKSPACE_DIR=str(workspace),
                   ONEKVM_DISABLE_PRIVATE_LAYER="1",
                   ONEKVM_DEBUG_WORKTREES=",".join(repos),
                   ONEKVM_COMPONENT_TARGETS="onekvm-extension-firewall")
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        config = container["debug"]
        for repo in repos:
            self.assertIn(f'EXTERNALSRC:pn-{repo} = "/sources/{repo}"', config)
        self.assertNotIn("ASSUME_PROVIDED", config)
        self.assertNotIn("RDEPENDS:", config)
        self.assertNotIn("INSANE_SKIP", config)

    def test_rootless_podman_keeps_the_caller_uid(self):
        binaries = self.root / "bin"
        binaries.mkdir(exist_ok=True)
        podman = binaries / "podman"
        podman.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        podman.chmod(0o755)
        env = self.env("podman", "podman")
        env.update(ONEKVM_CONTAINER_ENGINE="podman", ONEKVM_DISABLE_COMPONENTS="1",
                   ONEKVM_DISABLE_DEV_REPOS="1", PATH=f"{binaries}:{env.get('PATH', '')}")
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        arguments = result.stdout.splitlines()
        self.assertEqual(arguments[0], "run")
        self.assertEqual("--userns=keep-id" in arguments, os.getuid() != 0)

    def test_layer_repositories_are_prepared_under_one_lock(self):
        binaries = self.root / "bin"
        binaries.mkdir(exist_ok=True)
        calls = self.root / "calls.json"
        repos_lock = self.root / "repos.lock"
        (binaries / "docker").write_text(f'''#!/usr/bin/env python3
import json, subprocess, sys
checkout = next(a.split('=', 1)[1] for a in sys.argv if a.startswith('ONEKVM_KAS_CHECKOUT='))
image = next(i for i, a in enumerate(sys.argv) if a.startswith('ghcr.io/siemens/kas/'))
free = subprocess.run(['flock', '-n', '{repos_lock}', 'true']).returncode == 0
with open('{calls}', 'a') as log:
    log.write(json.dumps({{'checkout': checkout, 'kas': sys.argv[image + 1:], 'locked': not free}}) + '\\n')
''')
        (binaries / "docker").chmod(0o755)
        env = self.env("repos", "repos")
        env.update(ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
                   ONEKVM_DISABLE_PRIVATE_LAYER="1", ONEKVM_DEBUG_WORKTREES="",
                   PATH=f"{binaries}:{env.get('PATH', '')}")

        def run(*arguments):
            calls.unlink(missing_ok=True)
            result = subprocess.run([str(REPO / "scripts/kas.sh"), *arguments],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return [json.loads(line) for line in calls.read_text().splitlines()]

        # Build and shell check out under the lock, then run without those steps.
        checkout, command = run("shell", "kas/nanokvm-sd.yml", "-c", "true")
        self.assertEqual(checkout["checkout"], "kas/nanokvm-sd.yml")
        self.assertTrue(checkout["locked"])
        self.assertEqual(command, {"checkout": "", "locked": False, "kas": [
            "shell", "--skip", "finish_setup_repos", "--skip", "repos_checkout",
            "--skip", "repos_apply_patches", "kas/nanokvm-sd.yml", "-c", "true"]})
        # Other kas commands run once, holding the lock.
        (command,) = run("dump", "kas/nanokvm-sd.yml")
        self.assertEqual(command, {"checkout": "", "locked": True, "kas": ["dump", "kas/nanokvm-sd.yml"]})

    def test_unknown_container_engine_is_rejected(self):
        env = self.env("engine", "engine")
        env.update(ONEKVM_CONTAINER_ENGINE="lxc", ONEKVM_DISABLE_COMPONENTS="1",
                   ONEKVM_DISABLE_DEV_REPOS="1")
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_build_conf_selects_settings_and_linked_worktree_sources(self):
        repository = self.root / "repository"
        repository.mkdir()
        self.git("init", "-q", "-b", "main", cwd=repository)
        self.git("commit", "-q", "--allow-empty", "-m", "initial", cwd=repository)
        self.git("branch", "feat/boot", cwd=repository)
        source = self.root / "boot-source"
        self.git("worktree", "add", "-q", str(source), "feat/boot", cwd=repository)
        head = self.git("rev-parse", "--short=7", "HEAD", cwd=source)
        common = self.git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=source)
        conf = self.root / "build.conf"
        conf.write_text(f"""[common]
release_channel = stable

[onekvm-nanokvm-go]
debug.onekvm-u-boot = {source}
debug.linux-6.18-ax620e = {source}
""")
        env = self.env("conf", "conf")
        env.update(ONEKVM_MACHINE="onekvm-nanokvm-go", ONEKVM_BUILD_CONF=str(conf))
        for name in ("ONEKVM_RELEASE_CHANNEL", "ONEKVM_DEBUG_WORKTREES"):
            env.pop(name, None)
        container, stderr = self.run_recording_docker(env, "kas/nanokvm-go-sd.yml")
        self.assertIn('ONEKVM_RELEASE_CHANNEL = "stable"', container["edition"])
        for recipe, repo in (("onekvm-go-uboot", "onekvm-u-boot"), ("linux-ax620e", "linux-6.18-ax620e")):
            self.assertIn(f'EXTERNALSRC:pn-{recipe} = "/sources/{repo}"', container["debug"])
            self.assertIn(f"{source}:/sources/{repo}:rw", container["mounts"])
        # The kernel release suffix goes to the kernel's revision file, so a new
        # kernel commit leaves local.conf unchanged.
        self.assertNotIn("ONEKVM_AX620E_KERNEL_REV", container["debug"])
        kernel = dict(line.split("=", 1) for line in
                      (self.root / "conf/revisions/linux-ax620e").read_text().splitlines())
        self.assertEqual(kernel["AX620E_KERNEL_REV"], head)
        self.assertRegex(kernel["PR_SUFFIX"], r'^\.debug[0-9]{14}$')
        self.assertRegex(kernel["DEBUG_BUILD_ID"], r'^[0-9a-f]{24}$')
        uboot = (self.root / "conf/revisions/onekvm-go-uboot").read_text()
        self.assertNotIn("AX620E_KERNEL_REV", uboot)
        # The worktree's Git directory is reachable by its absolute path, and
        # the workspace kernel tree does not shadow the selected source.
        self.assertEqual(container["mounts"].count(f"{common}:{common}:rw"), 1)
        targets = [mount.split(":")[1] for mount in container["mounts"]]
        self.assertEqual(len(targets), len(set(targets)), container["mounts"])
        self.assertIn(f"debug worktree: onekvm-u-boot ({source}: {source})", stderr)

        # The environment wins: a stable channel and a source switched off.
        env = self.env("conf", "conf")
        env.update(ONEKVM_MACHINE="onekvm-nanokvm-go", ONEKVM_BUILD_CONF=str(conf),
                   ONEKVM_RELEASE_CHANNEL="preview",
                   ONEKVM_DEBUG_WORKTREES="linux-6.18-ax620e=off")
        container, _ = self.run_recording_docker(env, "kas/nanokvm-go-sd.yml")
        self.assertIn('ONEKVM_RELEASE_CHANNEL = "preview"', container["edition"])
        self.assertIn('EXTERNALSRC:pn-onekvm-go-uboot = "/sources/onekvm-u-boot"', container["debug"])
        self.assertNotIn("linux-ax620e", container["debug"])

    def test_debug_sources_get_their_alternate_object_directories(self):
        # upstream <- base (relative alternates) <- kernel worktree (linked)
        upstream = self.root / "upstream"
        upstream.mkdir()
        self.git("init", "-q", "-b", "main", cwd=upstream)
        self.git("commit", "-q", "--allow-empty", "-m", "initial", cwd=upstream)
        base = self.root / "base"
        self.git("clone", "-q", "--shared", str(upstream), str(base), cwd=self.root)
        (base / ".git/objects/info/alternates").write_text("../../../upstream/.git/objects\n")
        kernel = self.root / "kernel"
        self.git("clone", "-q", "--shared", str(base), str(kernel), cwd=self.root)
        (kernel / ".git/objects/info/alternates").write_text("../../../base/.git/objects\n")
        source = self.root / "kernel-src"
        self.git("worktree", "add", "-q", "--detach", str(source), "HEAD", cwd=kernel)
        # A plain clone records its alternate by absolute path.
        boot = self.root / "boot"
        self.git("clone", "-q", "--shared", str(upstream), str(boot), cwd=self.root)
        conf = self.root / "build.conf"
        conf.write_text(f"[onekvm-nanokvm-go]\ndebug.linux-6.18-ax620e = {source}\n"
                        f"debug.onekvm-u-boot = {boot}\n")
        env = self.env("alternates", "alternates")
        env.update(ONEKVM_MACHINE="onekvm-nanokvm-go", ONEKVM_BUILD_CONF=str(conf))
        env.pop("ONEKVM_DEBUG_WORKTREES", None)
        container, _ = self.run_recording_docker(env, "kas/nanokvm-go-sd.yml")
        for repository in ("base", "upstream"):
            objects = self.root / repository / ".git/objects"
            self.assertEqual(container["mounts"].count(f"{objects}:{objects}:ro"), 1, container["mounts"])
        self.assertIn(f"{kernel}/.git:{kernel}/.git:rw", container["mounts"])
        targets = [mount.split(":")[1] for mount in container["mounts"]]
        self.assertEqual(len(targets), len(set(targets)), container["mounts"])

    def test_source_change_keeps_the_kas_fragment(self):
        source = self.root / "boot-source"
        source.mkdir()
        self.git("init", "-q", "-b", "main", cwd=source)
        (source / "boot.c").write_text("one\n")
        self.git("add", "boot.c", cwd=source)
        self.git("commit", "-q", "-m", "initial", cwd=source)
        conf = self.root / "build.conf"
        conf.write_text(f"[onekvm-nanokvm-go]\ndebug.onekvm-u-boot = {source}\n")
        env = self.env("revision", "revision")
        env.update(ONEKVM_MACHINE="onekvm-nanokvm-go", ONEKVM_BUILD_CONF=str(conf))
        env.pop("ONEKVM_DEBUG_WORKTREES", None)
        revision = self.root / "revision/revisions/onekvm-go-uboot"

        def build():
            container, _ = self.run_recording_docker(dict(env), "kas/nanokvm-go-sd.yml")
            values = dict(line.split("=", 1) for line in revision.read_text().splitlines())
            return container, values

        first, initial_revision = build()
        self.assertIn('INHERIT += "onekvm-debug-revision externalsrc"', first["debug"])
        self.assertIn('EXTERNALSRC_BUILD:pn-onekvm-go-uboot = '
                      '"${WORKDIR}/onekvm-debug-build/onekvm-go-uboot/${ONEKVM_DEBUG_BUILD_ID}"',
                      first["debug"])
        self.assertNotIn("PR:append", first["debug"])
        self.assertRegex(initial_revision["PR_SUFFIX"], r'^\.debug[0-9]{14}$')
        self.assertRegex(initial_revision["DEBUG_BUILD_ID"], r'^[0-9a-f]{24}$')
        written = revision.stat().st_mtime_ns

        # An unchanged source leaves the file, and its mtime, as it was.
        second, _ = build()
        self.assertEqual(second["debug"], first["debug"])
        self.assertEqual(revision.stat().st_mtime_ns, written)

        # Local edits keep incremental outputs and get a new package revision.
        (source / "boot.c").write_text("two\n")
        third, edited_revision = build()
        self.assertEqual(third["debug"], first["debug"])
        self.assertGreater(edited_revision["PR_SUFFIX"], initial_revision["PR_SUFFIX"])
        self.assertEqual(edited_revision["DEBUG_BUILD_ID"], initial_revision["DEBUG_BUILD_ID"])

        # Committing already-built content leaves the revision and outputs intact.
        self.git("commit", "-qam", "edit", cwd=source)
        fourth, committed_revision = build()
        self.assertEqual(fourth["debug"], first["debug"])
        self.assertEqual(committed_revision, edited_revision)

        self.git("checkout", "-q", "--detach", "HEAD^", cwd=source)
        _, older_revision = build()
        self.assertGreater(older_revision["PR_SUFFIX"], committed_revision["PR_SUFFIX"])
        self.assertEqual(older_revision["DEBUG_BUILD_ID"], committed_revision["DEBUG_BUILD_ID"])
        self.git("switch", "-q", "main", cwd=source)
        _, branch_revision = build()
        self.assertGreater(branch_revision["PR_SUFFIX"], older_revision["PR_SUFFIX"])
        self.assertEqual(branch_revision["DEBUG_BUILD_ID"], committed_revision["DEBUG_BUILD_ID"])

        # A second checkout of the same commit still has a different identity.
        # Returning to the first one reuses that checkout's own outputs.
        other = self.root / "same-commit"
        self.git("worktree", "add", "-q", "--detach", str(other), "HEAD", cwd=source)
        env["ONEKVM_DEBUG_WORKTREES"] = f"onekvm-u-boot={other}"
        fifth, other_revision = build()
        self.assertEqual(fifth["debug"], first["debug"])
        self.assertIn(f"{other}:/sources/onekvm-u-boot:rw", fifth["mounts"])
        self.assertNotEqual(other_revision["DEBUG_BUILD_ID"], committed_revision["DEBUG_BUILD_ID"])
        env["ONEKVM_DEBUG_WORKTREES"] = f"onekvm-u-boot={source}"
        sixth, returned_revision = build()
        self.assertEqual(sixth["debug"], first["debug"])
        self.assertGreater(returned_revision["PR_SUFFIX"], other_revision["PR_SUFFIX"])
        self.assertEqual(returned_revision["DEBUG_BUILD_ID"], committed_revision["DEBUG_BUILD_ID"])

        env["ONEKVM_DEBUG_WORKTREES"] = "onekvm-u-boot=off"
        pinned, _ = build()
        self.assertFalse(any("onekvm-debug-worktrees.yml" in arg for arg in pinned["args"]))

    def test_non_git_debug_source_configures_again_when_content_changes(self):
        source = self.root / "non-git-source"
        source.mkdir()
        file = source / "boot.c"
        file.write_text("one\n")
        env = self.env("non-git", "non-git")
        env.update(ONEKVM_DEBUG_WORKTREES=f"onekvm-u-boot={source}")
        revision = self.root / "non-git/revisions/onekvm-go-uboot"
        self.run_recording_docker(dict(env), "kas/nanokvm-sd.yml")
        first = dict(line.split("=", 1) for line in revision.read_text().splitlines())
        parent = source.parent.stat()
        self.assertEqual(first["DEBUG_SOURCE_PARENT_ID"], f"{parent.st_dev}:{parent.st_ino}")
        file.write_text("two\n")
        os.utime(file, (1_600_000_000, 1_600_000_000))
        self.run_recording_docker(dict(env), "kas/nanokvm-sd.yml")
        second = dict(line.split("=", 1) for line in revision.read_text().splitlines())
        self.assertEqual(second["DEBUG_BUILD_ID"], first["DEBUG_BUILD_ID"])
        self.assertEqual(second["DEBUG_SOURCE_PATH"], str(source.resolve()))
        self.assertNotEqual(second["DEBUG_NON_GIT_TREE"], first["DEBUG_NON_GIT_TREE"])

    def test_bitbake_expands_the_debug_build_id_before_assigning_b(self):
        bitbake = REPO / ".oe/bitbake/lib"
        oe = REPO / ".oe/openembedded-core/meta"
        if not (bitbake / "bb/parse").is_dir() or not (oe / "classes/externalsrc.bbclass").is_file():
            self.skipTest("BitBake and OE-Core checkouts are needed for the parser test")

        source = self.root / "source"
        source.mkdir()
        env = self.env("parse", "parse")
        env.update(ONEKVM_DEBUG_WORKTREES=f"onekvm-u-boot={source}")
        container, _ = self.run_recording_docker(env, "kas/nanokvm-sd.yml")
        # Translate the generated fragment to recipe syntax and host paths.
        # Exercise both real anonymous functions with BitBake's parser.
        recipe = self.root / "onekvm-go-uboot.bb"
        lines = [line.strip() for line in container["debug"].splitlines()
                 if line.startswith("    ")]
        recipe.write_text("\n".join(line.replace('INHERIT += "', "inherit ").removesuffix('"')
                                    if line.startswith("INHERIT") else
                                    line.replace("/sources/onekvm-u-boot", str(source))
                                    .replace("/repo/", f"{REPO}/") for line in lines) + "\n")
        script = '''
import bb.data
import bb.parse
import bb.siggen
import sys

recipe, workdir, bbpath, build_id = sys.argv[1:]
d = bb.data.init()
pn = "onekvm-go-uboot"
for key, value in dict(BBPATH=bbpath, __bbclasstype="recipe", TOPDIR=workdir,
                       WORKDIR=workdir, PN=pn, BPN=pn, OVERRIDES=f"pn-{pn}",
                       PV="1", SRC_URI="").items():
    d.setVar(key, value)
bb.parse.siggen = bb.siggen.SignatureGenerator(d)
d = bb.parse.handle(recipe, d)[""]
assert d.getVar("B") == f"{workdir}/onekvm-debug-build/{pn}/{build_id}", d.getVar("B")
assert {"ONEKVM_DEBUG_BUILD_ID", "ONEKVM_DEBUG_NON_GIT_TREE", "ONEKVM_DEBUG_CACHE_EPOCH"} <= set(
    d.getVarFlag("do_configure", "vardeps").split())
assert d.getVar("ONEKVM_DEBUG_CACHE_EPOCH") == "pruned"
assert d.getVar("B") in d.getVarFlag("do_configure", "cleandirs").split()
'''
        build_id = hashlib.sha256(os.fsencode(source.resolve())).hexdigest()[:24]
        work = self.root / "work"
        stamp = work / ".onekvm-pruned-debug-builds" / build_id
        stamp.parent.mkdir(parents=True)
        stamp.write_text("pruned")
        result = subprocess.run([sys.executable, "-c", script, str(recipe), str(work),
                                 f"{REPO / 'meta-onekvm'}:{oe}", build_id],
                                env={**os.environ, "PYTHONPATH": f"{bitbake}:{oe / 'lib'}"},
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_prune_debug_builds_keeps_live_and_unidentified_sources(self):
        env = self.env("prune-debug", "prune-debug")
        env["KAS_WORK_DIR"] = str(self.root / "oe")
        build = Path(env["KAS_WORK_DIR"]) / env["KAS_BUILD_DIR"].removeprefix("/work/")
        parents = build / "tmp/work/arch/pn/1.0/onekvm-debug-build/pn"
        live = self.root / "live"
        live.mkdir()
        missing = self.root / "removed"

        def cache_for(source, record_parent=True):
            cache = parents / hashlib.sha256(os.fsencode(source)).hexdigest()[:24]
            cache.mkdir(parents=True)
            marker = f"{source}\n"
            if record_parent:
                info = source.parent.stat()
                marker += f"{info.st_dev}:{info.st_ino}\n"
            (cache / ".onekvm-debug-source").write_text(marker)
            return cache

        keep = cache_for(live)
        remove = cache_for(missing)
        unrecorded = cache_for(self.root / "unrecorded", record_parent=False)
        mount = self.root / "mount"
        source = mount / "checkout"
        source.mkdir(parents=True)
        offline = cache_for(source)
        mount.rename(self.root / "disconnected")
        state = REPO / env["ONEKVM_KAS_STATE_REL"]
        head = "1" * 40
        prefix = hashlib.sha256(os.fsencode(f"{state}\nrepo\n{missing}\n{head}\n")).hexdigest()[:24]
        legacy = parents / f"{prefix}-20260101000000"
        legacy.mkdir()
        unknown = parents / ("f" * 24)
        unknown.mkdir()

        command = [str(REPO / "scripts/kas.sh"), "--prune-debug-builds"]
        stamps = build / ".onekvm-pruned-debug-builds"
        preview = subprocess.run([*command, "--dry-run"], env=env, check=True,
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual(preview.stdout.splitlines(), [f"would remove {remove}"])
        self.assertIn(f"skipped {offline}", preview.stderr)
        self.assertTrue(remove.is_dir())
        self.assertFalse(stamps.exists())

        # An unmounted parent can leave an accessible but empty mount point.
        mount.mkdir()
        subprocess.run(command, env=env, check=True, capture_output=True, timeout=10)
        self.assertFalse(remove.exists())
        self.assertRegex((stamps / remove.name).read_text(), r"^[0-9a-f]{32}$")
        for cache in (keep, offline, unrecorded, unknown):
            self.assertTrue(cache.is_dir())
            self.assertFalse((stamps / cache.name).exists())
        self.assertTrue(legacy.is_dir())

        env.update(LEGACY_DEBUG_REPO="repo", LEGACY_DEBUG_HEAD=head, LEGACY_DEBUG_SOURCE=str(live))
        result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("legacy debug source still exists", result.stderr)
        env["LEGACY_DEBUG_SOURCE"] = str(missing)
        subprocess.run(command, env=env, check=True, capture_output=True, timeout=10)
        self.assertTrue(legacy.is_dir())
        info = missing.parent.stat()
        env["LEGACY_DEBUG_PARENT_ID"] = f"{info.st_dev}:{info.st_ino}"
        preview = subprocess.run([*command, "--dry-run"], env=env, check=True,
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual(preview.stdout.splitlines(), [f"would remove {legacy}"])
        self.assertTrue(legacy.is_dir())
        subprocess.run(command, env=env, check=True, capture_output=True, timeout=10)
        self.assertFalse(legacy.exists())
        self.assertTrue(all(path.is_dir() for path in (keep, offline, unrecorded, unknown)))

    def test_direct_call_takes_the_machine_from_build_conf(self):
        conf = self.root / "build.conf"
        conf.write_text("[common]\nmachine = onekvm-nanokvm-go\n")
        for machine, expected in ((None, "onekvm-nanokvm-go"), ("onekvm-picokvm", "onekvm-picokvm")):
            with self.subTest(machine=machine):
                env = self.env("machine", "machine")
                env["ONEKVM_BUILD_CONF"] = str(conf)
                if machine:
                    env["ONEKVM_MACHINE"] = machine
                else:
                    env.pop("ONEKVM_MACHINE")
                process = self.run_host(env, "true")
                stdout, stderr = process.communicate(timeout=10)
                self.assertEqual(process.returncode, 0, stdout + stderr)
                self.assertIn(f"acquired {expected} state lock", stderr)

    def test_invalid_build_conf_stops_before_the_container(self):
        conf = self.root / "build.conf"
        conf.write_text("[onekvm-nanokvm]\ndebug.onekvm-core = feat/missing-branch-for-test\n")
        env = self.env("invalid-conf", "invalid-conf")
        env["ONEKVM_BUILD_CONF"] = str(conf)
        env.pop("ONEKVM_DEBUG_WORKTREES", None)
        binaries = self.root / "bin"
        binaries.mkdir()
        (binaries / "docker").write_text("#!/bin/sh\nexit 99\n")
        (binaries / "docker").chmod(0o755)
        env.update(ONEKVM_DISABLE_COMPONENTS="1", ONEKVM_DISABLE_DEV_REPOS="1",
                   PATH=f"{binaries}:{env.get('PATH', '')}")
        result = subprocess.run(
            [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
            env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("onekvm-core has no local branch feat/missing-branch-for-test", result.stderr)

    def test_parse_caches_unused_for_a_week_are_removed_after_the_container(self):
        work = self.root / "work"
        cache = work / f"{self.root.name}-prune/tmp/cache"
        cache.mkdir(parents=True)
        used, previous, stale, recent = ("a" * 64, "b" * 64, "c" * 64, "d" * 64)
        old = time.time() - 8 * 86400
        for digest in (used, previous, stale, recent):
            for name in ("bb_cache.dat", "bb_cache_SiggenRecipeInfo.dat"):
                path = cache / f"{name}.{digest}"
                path.write_bytes(b"")
                if digest != recent:
                    os.utime(path, (old, old))
        (cache / "bb_cache.dat").symlink_to(f"bb_cache.dat.{previous}")
        binaries = self.root / "bin"
        binaries.mkdir()
        # BitBake points bb_cache.dat at the cache of the configuration it parsed;
        # a failed build still prunes.
        (binaries / "docker").write_text(
            f'#!/bin/sh\nln -sfn bb_cache.dat.{used} "{cache}/bb_cache.dat"\nexit 3\n')
        (binaries / "docker").chmod(0o755)
        env = self.env("prune", "prune")
        env.update(KAS_WORK_DIR=str(work), ONEKVM_DISABLE_COMPONENTS="1",
                   ONEKVM_DISABLE_DEV_REPOS="1", ONEKVM_DEBUG_WORKTREES="",
                   PATH=f"{binaries}:{env.get('PATH', '')}")

        def run(**settings):
            return subprocess.run(
                [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
                env={**env, **settings}, capture_output=True, text=True, timeout=30,
            )

        result = run()
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn("removed 4 BitBake parse caches unused for 7 days", result.stderr)
        self.assertEqual(sorted(path.name for path in cache.iterdir()), sorted([
            "bb_cache.dat",
            f"bb_cache.dat.{used}", f"bb_cache_SiggenRecipeInfo.dat.{used}",
            f"bb_cache.dat.{recent}", f"bb_cache_SiggenRecipeInfo.dat.{recent}",
        ]))
        for name in ("bb_cache.dat", "bb_cache_SiggenRecipeInfo.dat"):
            self.assertGreater((cache / f"{name}.{used}").stat().st_mtime, old + 86400)

        kept = cache / f"bb_cache.dat.{stale}"
        kept.write_bytes(b"")
        os.utime(kept, (old, old))
        self.assertEqual(run(ONEKVM_PARSE_CACHE_DAYS="0").returncode, 3)
        self.assertTrue(kept.exists())
        self.assertEqual(run(ONEKVM_PARSE_CACHE_DAYS="week").returncode, 2)

    def test_old_buildstats_and_unread_sstate_are_removed_after_the_container(self):
        work = self.root / "work"
        stats = work / f"{self.root.name}-prune/tmp/buildstats"
        sstate = work / "sstate-cache/ab"
        sstate.mkdir(parents=True)
        old = time.time() - 40 * 86400
        for run, age in (("20261001000000", old), ("20261116000000", time.time())):
            (stats / run / "busybox-1.0-r0").mkdir(parents=True)
            os.utime(stats / run, (age, age))
        for name, age in (("stale", old), ("used", time.time())):
            for suffix in ("", ".siginfo", ".sig"):
                path = sstate / f"sstate:{name}:do_package.tar.zst{suffix}"
                path.write_bytes(b"")
                os.utime(path, (age, age))
        binaries = self.root / "bin"
        binaries.mkdir()
        (binaries / "docker").write_text("#!/bin/sh\nexit 0\n")
        (binaries / "docker").chmod(0o755)
        env = self.env("prune", "prune")
        env.update(KAS_WORK_DIR=str(work), ONEKVM_DISABLE_COMPONENTS="1",
                   ONEKVM_DISABLE_DEV_REPOS="1", ONEKVM_DEBUG_WORKTREES="",
                   ONEKVM_SSTATE_DAYS="30", PATH=f"{binaries}:{env.get('PATH', '')}")

        def run(**settings):
            return subprocess.run(
                [str(REPO / "scripts/kas.sh"), "shell", "kas/nanokvm-sd.yml", "-c", "true"],
                env={**env, **settings}, capture_output=True, text=True, timeout=30,
            )

        result = run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("removed 1 buildstats runs older than 7 days", result.stderr)
        self.assertIn("removed 1 sstate objects unread for 30 days", result.stderr)
        self.assertEqual([path.name for path in stats.iterdir()], ["20261116000000"])
        self.assertEqual(sorted(path.name for path in sstate.iterdir()), [
            "sstate:used:do_package.tar.zst", "sstate:used:do_package.tar.zst.sig",
            "sstate:used:do_package.tar.zst.siginfo"])

        # The sstate scan runs at most once a day.
        stale = sstate / "sstate:stale:do_package.tar.zst"
        stale.write_bytes(b"")
        os.utime(stale, (old, old))
        self.assertEqual(run().returncode, 0)
        self.assertTrue(stale.exists())
        self.assertEqual(run(ONEKVM_BUILDSTATS_DAYS="week").returncode, 2)
        self.assertEqual(run(ONEKVM_SEED_GIT_MIRRORS="yes").returncode, 2)

    def test_download_mirrors_fast_forward_to_local_checkouts(self):
        def git(*args, cwd=None):
            return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                                  text=True, env={**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null",
                                                  "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                                  "GIT_COMMITTER_NAME": "t",
                                                  "GIT_COMMITTER_EMAIL": "t@t"}).stdout.strip()

        workspace = self.root / "workspace"
        git2 = self.root / "git2"
        heads = {}
        for name in ("ahead", "diverged", "current"):
            source = workspace / name
            source.mkdir(parents=True)
            git("init", "-q", "-b", "main", cwd=source)
            git("commit", "-q", "--allow-empty", "-m", "base", cwd=source)
            git("clone", "-q", "--mirror", str(source),
                str(git2 / f"github.com.onekvm.{name}.git"))
            heads[name] = git("rev-parse", "HEAD", cwd=source)
        git("commit", "-q", "--allow-empty", "-m", "local", cwd=workspace / "ahead")
        git("branch", "feature", cwd=workspace / "ahead")
        git("commit", "-q", "--allow-empty", "--amend", "-m", "rewritten", cwd=workspace / "diverged")
        git("clone", "-q", "--mirror", str(workspace / "ahead"),
            str(git2 / "github.com.onekvm.missing.git"))
        private = workspace / "private"
        private.mkdir()
        git("init", "-q", "-b", "main", cwd=private)
        git("commit", "-q", "--allow-empty", "-m", "pinned", cwd=private)
        pinned = git("rev-parse", "HEAD", cwd=private)
        lock = self.root / "components.lock"
        lock.write_text(
            "# key|repository|url|commit|layer|recipes\n"
            f"private|private|https://github.com/onekvm/private.git|{pinned}|oe-recipes|private\n"
            f"unpinned|current|https://github.com/onekvm/unknown.git|{pinned}|oe-recipes|unknown\n")

        result = subprocess.run([str(REPO / "scripts/seed-git-mirrors.sh"), str(git2), str(workspace),
                                 str(lock)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.strip().splitlines(), [
            "created download mirrors from local checkouts: private",
            "updated download mirrors from local checkouts: ahead"])
        created = git2 / "github.com.onekvm.private.git"
        self.assertEqual(git("rev-parse", "main", cwd=created), pinned)
        self.assertEqual(git("remote", "get-url", "origin", cwd=created),
                         "https://github.com/onekvm/private.git")
        self.assertFalse((git2 / "github.com.onekvm.unknown.git").exists())

        def mirror(name, *args):
            return git(*args, cwd=git2 / f"github.com.onekvm.{name}.git")

        self.assertEqual(mirror("ahead", "rev-parse", "main"), git("rev-parse", "HEAD", cwd=workspace / "ahead"))
        # Only branches the mirror already has are updated.
        self.assertEqual(mirror("ahead", "for-each-ref", "--format=%(refname)", "refs/heads/"), "refs/heads/main")
        self.assertEqual(mirror("diverged", "rev-parse", "main"), heads["diverged"])
        self.assertEqual(mirror("current", "rev-parse", "main"), heads["current"])

    def test_independent_state_and_build_can_run_while_first_is_locked(self):
        ready = self.root / "ready"
        release = self.root / "release"
        first = self.run_host(
            self.env("first", "first"),
            f'touch "{ready}"; while [ ! -e "{release}" ]; do sleep 0.05; done',
        )
        try:
            deadline = time.monotonic() + 5
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertTrue(ready.exists())
            second = self.run_host(self.env("second", "second"), "true")
            self.finish(second)
            self.assertIsNone(first.poll())
            self.assertTrue((self.root / "first/state.lock").exists())
            self.assertTrue((self.root / "second/state.lock").exists())
        finally:
            release.touch()
            self.finish(first)


if __name__ == "__main__":
    unittest.main()
