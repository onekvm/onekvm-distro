"""Exercise release worktree configuration through the Make and kas entry points."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
EXTENSION_LOCK = REPO / "kas/components-extensions.lock"


class ReleaseWorktreeTests(unittest.TestCase):
    def setUp(self):
        (REPO / ".oe").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(prefix="release-worktree-test-", dir=REPO / ".oe")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / "state"
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        workspace_repos = self.root / "workspace-repos"
        workspace_repos.touch()
        self.docker_log = self.root / "docker.jsonl"
        docker = self.root / "docker"
        docker.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "with open(os.environ['DOCKER_LOG'], 'a') as log:\n"
            "    print(json.dumps(sys.argv[1:]), file=log)\n"
        )
        docker.chmod(0o755)
        self.env = os.environ.copy()
        self.env.update(
            PATH=f"{self.root}:{os.environ['PATH']}",
            DOCKER_LOG=str(self.docker_log),
            KAS_WORK_DIR=str(self.root / "work"),
            KAS_BUILD_DIR="/work/build",
            ONEKVM_BUILD_CONF="",
            ONEKVM_BUILD_LOCK=str(self.root / "build.lock"),
            ONEKVM_COMPONENT_LOCAL_MIRROR="",
            ONEKVM_COMPONENT_TARGETS="",
            ONEKVM_CONTAINER_ENGINE="docker",
            ONEKVM_DEBUG_WORKTREES="",
            ONEKVM_DISABLE_COMPONENTS="",
            ONEKVM_DISABLE_DEV_REPOS="1",
            ONEKVM_DISABLE_PRIVATE_LAYER="1",
            ONEKVM_EDITION="standard",
            ONEKVM_KAS_STATE_REL=str(self.state.relative_to(REPO)),
            ONEKVM_MACHINE="onekvm-nanokvm",
            ONEKVM_RAUC_SIGNING="development",
            ONEKVM_RELEASE_WORKTREES="",
            ONEKVM_REPOS_LOCK=str(self.root / "repos.lock"),
            ONEKVM_SEED_GIT_MIRRORS="0",
            ONEKVM_STATE_LOCK=str(self.root / "state.lock"),
            ONEKVM_WORKSPACE_DIR=str(self.workspace),
            ONEKVM_WORKSPACE_REPOS_FILE=str(workspace_repos),
        )

    def git(self, path, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
             "-c", "commit.gpgsign=false", "-C", path, *args],
            text=True,
        ).strip()

    def add_repo(self, name, recipes, layer="oe-recipes", root=None):
        repo = (root or self.workspace) / name
        repo.mkdir()
        self.git(repo, "init", "-q", "--object-format=sha1")
        for filename in recipes:
            path = repo / layer / "recipes-test" / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('SUMMARY = "Release source fixture"\n')
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-qm", "Add recipes")
        return self.git(repo, "rev-parse", "HEAD")

    def run_kas(self, worktrees, *, debug="", targets="", success=True):
        result = subprocess.run(
            [REPO / "scripts/kas.sh", "dump", "kas/nanokvm-system.yml"], cwd=REPO,
            env=self.env | {"ONEKVM_RELEASE_WORKTREES": worktrees,
                            "ONEKVM_DEBUG_WORKTREES": debug, "ONEKVM_COMPONENT_TARGETS": targets},
            capture_output=True, text=True, timeout=30,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertFalse(self.docker_log.exists(), result.stderr)
        return result

    def release_config(self):
        return (self.state / "onekvm-release-worktrees.yml").read_text()

    def assert_source(self, config, repo, pn, sha):
        self.assertIn(f'ONEKVM_COMPONENT_SRCREV:pn-{pn} = "{sha}"', config)
        self.assertIn(
            f'ONEKVM_COMPONENT_GIT_URI:pn-{pn} = "git:///sources/{repo};protocol=file;nobranch=1"',
            config,
        )

    def test_locked_release_worktree_replaces_component_pin_and_layer(self):
        repo = "onekvm-extension-tailscale"
        old_lock = EXTENSION_LOCK.read_bytes()
        sha = self.add_repo(repo, [f"{repo}_2.0.bb", f"{repo}_1.0.bb", "tailscale.bb", "tailscale_%.bbappend"])
        self.run_kas(repo, targets=f"{repo} tailscale onekvm-extension-samba")
        config = self.release_config()
        self.assertEqual(config.count(f'BBLAYERS:append = " /sources/{repo}/oe-recipes"'), 1)
        self.assertEqual(config.count(f"ONEKVM_COMPONENT_SRCREV:pn-{repo} ="), 1)
        self.assert_source(config, repo, repo, sha)
        self.assert_source(config, repo, "tailscale", sha)
        self.assertNotRegex(config, r"externalsrc|onekvm-debug-revision|PR_SUFFIX")
        self.assertFalse((self.state / "onekvm-debug-worktrees.yml").exists())
        components = (self.state / "onekvm-components.yml").read_text()
        self.assertNotIn(repo, components)
        self.assertNotIn("ONEKVM_COMPONENT_SRCREV:pn-tailscale", components)
        self.assertNotIn(f"|{repo}|", (self.state / "components.lock").read_text())
        self.assertIn("  onekvm-extension-samba:\n", components)
        self.assertEqual(EXTENSION_LOCK.read_bytes(), old_lock)

    def test_multiple_external_worktrees_and_custom_layer(self):
        self.assertNotIn("external-one", EXTENSION_LOCK.read_text())
        one = self.add_repo("external-one", ["nested/first_1.2.bb"])
        two = self.add_repo("external-two", ["second.bb"], "custom/meta")
        three = self.add_repo("external-three", ["third_1+git.bb"])
        self.run_kas("external-one,external-two:custom/meta external-three")
        config = self.release_config()
        self.assertIn('BBLAYERS:append = " /sources/external-two/custom/meta"', config)
        self.assertNotIn("/sources/external-two/oe-recipes", config)
        for name, pn, sha in (("external-one", "first", one), ("external-two", "second", two),
                              ("external-three", "third", three)):
            self.assert_source(config, name, pn, sha)

    def test_release_worktree_suppresses_base_component(self):
        repo = "onekvm-extension-firewall"
        sha = self.add_repo(repo, [f"{repo}_1.bb"])
        self.run_kas(repo)
        self.assert_source(self.release_config(), repo, repo, sha)
        self.assertNotIn(repo, (self.state / "onekvm-components.yml").read_text())

    def test_rejects_debug_and_release_overlap(self):
        self.add_repo("external-one", ["first.bb"])
        result = self.run_kas("external-one:oe-recipes", debug="external-one", success=False)
        self.assertIn("external-one cannot be listed in both ONEKVM_DEBUG_WORKTREES and "
                      "ONEKVM_RELEASE_WORKTREES", result.stderr)

    def test_rejects_missing_repo_layer_or_head(self):
        self.assertIn("release worktree does not exist", self.run_kas("missing", success=False).stderr)
        repo = self.workspace / "unborn"
        repo.mkdir()
        self.git(repo, "init", "-q")
        self.assertIn("release worktree layer does not exist", self.run_kas("unborn", success=False).stderr)
        (repo / "oe-recipes").mkdir()
        self.assertIn("release worktree has no Git HEAD", self.run_kas("unborn", success=False).stderr)

    def test_linked_worktree_and_alternate_object_dir_are_mounted_read_only(self):
        sha = self.add_repo("original", ["linked_1.bb"], root=self.root)
        base = self.root / "original"
        shared = self.root / "shared"
        self.git(self.root, "clone", "-q", "--shared", str(base), str(shared))
        self.git(shared, "worktree", "add", "-q", "--detach", str(self.workspace / "linked"), sha)
        self.run_kas("linked")
        self.assert_source(self.release_config(), "linked", "linked", sha)
        args = json.loads(self.docker_log.read_text())
        self.assertIn(f"{self.workspace}:/sources:ro", args)
        common = shared / ".git"
        alternate = base / ".git/objects"
        self.assertIn(f"{common}:{common}:ro", args)
        self.assertIn(f"{alternate}:{alternate}:ro", args)
        self.assertFalse(any(value.endswith(":rw") and "/sources/linked" in value for value in args))

    def test_make_forwards_release_worktree(self):
        sha = self.add_repo("make-external", ["example_1.bb"])
        result = subprocess.run(
            ["make", "CONF=", f"ENV_FILE={self.root / 'absent.env'}", "ONEKVM_MACHINE=onekvm-nanokvm",
             "ONEKVM_RELEASE_WORKTREES=make-external", "build", "package", "example"],
            cwd=REPO, env=self.env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_source(self.release_config(), "make-external", "example", sha)


if __name__ == "__main__":
    unittest.main()
