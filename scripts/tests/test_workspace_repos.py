"""Check the workspace repository list and make workspace setup."""

from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
LISTER = REPO / "scripts/workspace-repos.sh"
SETUP = REPO / "scripts/init-all.sh"
# Source repositories of packages that images do not install.
NOT_LISTED = {"onekvm-npu"}


def entries(machine="all"):
    output = subprocess.run([str(LISTER), machine], check=True,
                            capture_output=True, text=True).stdout
    return {line.split("|")[0]: line.split("|") for line in output.splitlines()}


def git(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull,
                        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})


class WorkspaceRepoTests(unittest.TestCase):
    def test_machine_selects_its_repositories(self):
        for machine in (
            "onekvm-nanokvm",
            "onekvm-nanokvm-pro",
            "onekvm-nanokvm-go",
            "onekvm-picokvm",
            "onekvm-qemux86-64",
        ):
            self.assertEqual(entries(machine), {})

    def test_every_local_git_source_is_listed(self):
        listed = entries()
        for path in (REPO / "meta-onekvm").parent.glob("meta-*/**/*.bb*"):
            text = path.read_text(errors="replace")
            for directory, params in re.findall(r"git:///sources/([A-Za-z0-9._-]+);([^ \"\\]*)", text):
                if directory in NOT_LISTED:
                    continue
                self.assertIn(directory, listed, path)
                branch = re.search(r"(?:^|;)branch=([^;]+)", params)
                if branch:
                    self.assertIn(branch.group(1), listed[directory][2].split(","), path)
        for path in (REPO / "kas").glob("*.yml"):
            for directory in re.findall(r"/sources/([A-Za-z0-9._-]+)", path.read_text()):
                self.assertIn(directory, listed, path)

    def test_setup_clones_and_creates_branches(self):
        (REPO / ".oe").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="workspace-setup-test-", dir=REPO / ".oe") as tmp:
            root = Path(tmp)
            manifest = root / "workspace-repos"
            manifest.write_text(
                "sample-repo|sample-repo|onekvm-nanokvm-pro|main release\n"
                "other-repo|other-repo|onekvm-nanokvm|main\n"
            )
            origin = root / "origin"
            source = root / "src" / "sample-repo"
            source.mkdir(parents=True)
            git("init", "-q", "-b", "main", cwd=source)
            git("commit", "-q", "--allow-empty", "-m", "init", cwd=source)
            git("branch", "release", cwd=source)
            git("clone", "-q", "--bare", str(source), str(origin / "sample-repo.git"))
            workspace = root / "workspace"
            workspace.mkdir()
            env = {**os.environ, "ONEKVM_GITHUB_URL": f"file://{origin}",
                   "ONEKVM_WORKSPACE_REPOS_FILE": str(manifest),
                   "GIT_CONFIG_GLOBAL": os.devnull}
            result = subprocess.run([str(SETUP), str(workspace), "onekvm-nanokvm-pro"],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((workspace / "sample-repo/.git").is_dir())
            self.assertFalse((workspace / "other-repo").exists())
            for branch_name in ("main", "release"):
                branch = subprocess.run(
                    ["git", "-C", str(workspace / "sample-repo"), "rev-parse", "--verify",
                     f"refs/heads/{branch_name}"], capture_output=True, text=True)
                self.assertEqual(branch.returncode, 0, branch.stderr)
            again = subprocess.run([str(SETUP), str(workspace), "onekvm-nanokvm-pro"],
                                   env=env, capture_output=True, text=True)
            self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
            self.assertIn("[skip] sample-repo", again.stdout)


if __name__ == "__main__":
    unittest.main()
