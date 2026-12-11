"""Parse build.conf and resolve debug sources without starting a build.

Run: python3 -m unittest discover -s scripts/tests -p test_build_config.py
"""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / 'scripts/build-config.sh'
GIT_ENV = {
    'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
    'GIT_AUTHOR_NAME': 'test', 'GIT_AUTHOR_EMAIL': 'test@example.invalid',
    'GIT_COMMITTER_NAME': 'test', 'GIT_COMMITTER_EMAIL': 'test@example.invalid',
}


class BuildConfigTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.workspace = self.directory / 'workspace'
        self.workspace.mkdir()
        self.worktrees = self.directory / 'worktrees'
        self.conf = self.directory / 'build.conf'

    def run_script(self, *arguments):
        env = {**os.environ, **GIT_ENV, 'ONEKVM_WORKSPACE_DIR': str(self.workspace)}
        return subprocess.run([str(SCRIPT), *arguments], env=env, text=True,
                              capture_output=True, timeout=30)

    def check(self, *arguments):
        result = self.run_script(*arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def values(self, machine='onekvm-nanokvm'):
        return self.check('values', str(self.conf), machine).split()

    def debug(self, machine='onekvm-nanokvm', overrides='', dry_run=True):
        arguments = ['debug', str(self.conf), machine, str(self.worktrees), overrides]
        if dry_run:
            arguments.append('--dry-run')
        return [line.split('|') for line in self.check(*arguments).splitlines()]

    def git(self, *arguments, cwd):
        subprocess.run(['git', *arguments], cwd=cwd, env={**os.environ, **GIT_ENV},
                       check=True, capture_output=True, timeout=30)

    def repository(self, name, *branches):
        path = self.workspace / name
        path.mkdir()
        self.git('init', '-q', '-b', 'main', cwd=path)
        self.git('commit', '-q', '--allow-empty', '-m', 'initial', cwd=path)
        for branch in branches:
            self.git('branch', branch, cwd=path)
        return path

    def test_machine_section_overrides_common_settings(self):
        self.conf.write_text('''# comment
[common]
edition = pro
release_channel = stable
component_local_mirror = yes
aic8800_local_firmware = no

[onekvm-nanokvm-go]
release_channel = preview
component_local_mirror = no
aic8800_local_firmware = yes
''')
        self.assertEqual(self.values(), ['edition=pro', 'release_channel=stable',
                                         'component_local_mirror=1'])
        self.assertEqual(self.values('onekvm-nanokvm-go'),
                         ['edition=pro', 'release_channel=preview', 'component_local_mirror='])

    def test_machine_is_read_from_common_section(self):
        self.conf.write_text('[common]\nmachine = onekvm-nanokvm-go\nedition = pro\n')
        self.assertEqual(self.check('machine', str(self.conf)).strip(), 'onekvm-nanokvm-go')
        self.assertEqual(self.values('onekvm-nanokvm-go'), ['edition=pro'])
        self.conf.write_text('[common]\nedition = pro\n')
        self.assertEqual(self.check('machine', str(self.conf)).strip(), '')
        self.assertEqual(self.check('machine', '').strip(), '')

    def test_missing_or_disabled_configuration_is_empty(self):
        self.assertEqual(self.values(), [])
        self.assertEqual(self.check('values', '', 'onekvm-nanokvm').strip(), '')
        self.assertEqual(self.debug(), [])

    def test_build_tuning_settings_merge_across_sections(self):
        self.conf.write_text('''[common]
jobs = 12
zstd_threads = 4
bb_pressure_max_memory = 0
rust_cache = no
rust_cache_size = 50GiB
sstate_mirrors = https://sstate.example.com/all,https://backup.example.com/sstate
bb_hashserve_upstream = hashserv.example.com:8686

[onekvm-nanokvm-go]
bb_number_threads = 6
parallel_make_jobs = 8
bb_pressure_max_memory = 15000
rust_cache = yes
sstate_mirrors = off
bb_hashserve_upstream = off
''')
        self.assertEqual(self.values('onekvm-nanokvm'), [
            'jobs=12', 'zstd_threads=4', 'bb_pressure_max_memory=0',
            'rust_cache=0', 'rust_cache_size=50GiB',
            'sstate_mirrors=https://sstate.example.com/all,https://backup.example.com/sstate',
            'bb_hashserve_upstream=hashserv.example.com:8686',
        ])
        self.assertEqual(self.values('onekvm-nanokvm-go'), [
            'jobs=12', 'zstd_threads=4', 'bb_pressure_max_memory=15000',
            'rust_cache=1', 'rust_cache_size=50GiB',
            'sstate_mirrors=', 'bb_hashserve_upstream=',
            'bb_number_threads=6', 'parallel_make_jobs=8',
        ])

    def test_invalid_configuration_is_rejected(self):
        for text, message in [
            ('[common]\nedition = ultra\n', 'edition must be standard or pro'),
            ('[common]\nmachine = onekvm-unknown\n', 'unknown machine onekvm-unknown'),
            ('[onekvm-nanokvm]\nmachine = onekvm-nanokvm\n', 'machine can only be set in [common]'),
            ('[common]\nrelease_channel = beta\n', 'release_channel must be preview or stable'),
            ('[common]\ncomponent_local_mirror = maybe\n', 'component_local_mirror must be yes or no'),
            ('[common]\njobs = 0\n', 'jobs must be a positive integer'),
            ('[common]\nbb_number_threads = abc\n', 'bb_number_threads must be a positive integer'),
            ('[common]\nparallel_make_jobs = -1\n', 'parallel_make_jobs must be a positive integer'),
            ('[common]\nzstd_threads = 0\n', 'zstd_threads must be a positive integer'),
            ('[common]\nbb_pressure_max_memory = -5\n', 'bb_pressure_max_memory must be 0 or a positive integer'),
            ('[common]\nrust_cache = maybe\n', 'rust_cache must be yes or no'),
            ('[common]\nrust_cache_size = 50GBB\n', 'rust_cache_size must be a size'),
            ('[common]\nsstate_mirrors = ftp://example.com/sstate\n', 'sstate_mirrors must be off or comma-separated'),
            ('[common]\nsstate_mirrors = https://a.example/sstate https://b.example/sstate\n', 'sstate_mirrors must be off or comma-separated'),
            ('[common]\nbb_hashserve_upstream = not-a-server\n', 'bb_hashserve_upstream must be off, host:port, or ws(s)://'),
            ('[common]\nunknown = 1\n', 'unknown setting unknown'),
            ('[onekvm-unknown]\nedition = pro\n', 'unknown machine section [onekvm-unknown]'),
            ('edition = pro\n', 'outside a [common] or [<machine>] section'),
            ('[common]\nedition\n', 'expected key = value'),
            ('[common]\nedition = pro\nedition = standard\n', 'edition is set twice in [common]'),
            ('[common]\ndebug.onekvm-ui = a b\n', 'debug.onekvm-ui needs current'),
            ('[common]\ndebug.onekvm-ui = a,b\n', 'debug.onekvm-ui needs current'),
        ]:
            with self.subTest(text=text):
                self.conf.write_text(text)
                for arguments in (['machine', str(self.conf)],
                                  ['values', str(self.conf), 'onekvm-nanokvm'],
                                  ['debug', str(self.conf), 'onekvm-nanokvm', str(self.worktrees)]):
                    result = self.run_script(*arguments)
                    self.assertEqual(result.returncode, 2, result.stdout)
                    self.assertIn(message, result.stderr)

    def test_debug_sources_merge_configuration_and_overrides(self):
        for name in ('onekvm-core', 'onekvm-ui', 'onekvm-u-boot'):
            (self.workspace / name).mkdir()
        external = self.directory / 'external-ui'
        external.mkdir()
        self.conf.write_text(f'''[common]
debug.onekvm-core = current
debug.onekvm-ui = {external}

[onekvm-nanokvm-go]
debug.onekvm-core = off
debug.onekvm-u-boot = current
''')
        core = ['onekvm-core', 'current', str(self.workspace / 'onekvm-core')]
        ui = ['onekvm-ui', str(external), str(external)]
        boot = ['onekvm-u-boot', 'current', str(self.workspace / 'onekvm-u-boot')]
        self.assertEqual(self.debug(), [core, ui])
        self.assertEqual(self.debug('onekvm-nanokvm-go'), [ui, boot])
        # Overrides use the ONEKVM_DEBUG_WORKTREES list: a bare name is current.
        self.assertEqual(self.debug('onekvm-nanokvm-go', ' onekvm-core, onekvm-ui=off '), [core, boot])
        self.assertEqual(self.debug('onekvm-nanokvm', 'onekvm-u-boot'), [core, ui, boot])

    def test_debug_sources_must_exist(self):
        for overrides, message in [
            ('onekvm-ui', 'debug source does not exist'),
            ('onekvm-ui=/nonexistent/source', 'debug source for onekvm-ui does not exist'),
            ('onekvm-ui=feature', 'needs a Git repository'),
            ('../onekvm-ui', 'invalid debug repository'),
            ('onekvm-ui=', 'empty debug source'),
        ]:
            with self.subTest(overrides=overrides):
                result = self.run_script('debug', '', 'onekvm-nanokvm', str(self.worktrees), overrides)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn(message, result.stderr)

    def test_branch_reuses_or_creates_a_worktree(self):
        checkout = self.repository('onekvm-ui', 'feat/x', 'feat/used')
        used = self.directory / 'used'
        self.git('worktree', 'add', '-q', str(used), 'feat/used', cwd=checkout)
        self.conf.write_text('[onekvm-nanokvm]\ndebug.onekvm-ui = feat/x\n')
        created = self.worktrees / 'onekvm-ui/feat/x'

        self.assertEqual(self.debug(), [['onekvm-ui', 'feat/x', f'{created} (created by the next build)']])
        self.assertFalse(created.exists())
        self.assertEqual(self.debug(dry_run=False), [['onekvm-ui', 'feat/x', str(created)]])
        self.assertEqual((created / '.git').read_text().split()[0], 'gitdir:')
        self.assertEqual(self.debug(dry_run=False), [['onekvm-ui', 'feat/x', str(created)]])
        self.assertEqual(self.debug(overrides='onekvm-ui=feat/used'),
                         [['onekvm-ui', 'feat/used', str(used)]])
        # The workspace checkout itself is used when it has the branch checked out.
        self.assertEqual(self.debug(overrides='onekvm-ui=refs/heads/main'),
                         [['onekvm-ui', 'refs/heads/main', str(checkout)]])

    def test_branch_reuses_an_empty_unregistered_worktree_directory(self):
        self.repository('onekvm-ui', 'feature')
        path = self.worktrees / 'onekvm-ui/feature'
        path.mkdir(parents=True)

        self.assertEqual(self.debug(overrides='onekvm-ui=feature', dry_run=False),
                         [['onekvm-ui', 'feature', str(path)]])
        self.assertTrue((path / '.git').is_file())

    def test_branch_reports_and_preserves_an_occupied_worktree_directory(self):
        self.repository('onekvm-ui', 'feature')
        path = self.worktrees / 'onekvm-ui/feature'
        path.mkdir(parents=True)
        local_changes = path / '.untracked'
        local_changes.write_text('local changes')

        result = self.run_script('debug', '', 'onekvm-nanokvm', str(self.worktrees),
                                 'onekvm-ui=feature')
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn(f'{path} is occupied; move it aside', result.stderr)
        self.assertEqual(local_changes.read_text(), 'local changes')
        self.assertFalse((path / '.git').exists())

    def test_branch_must_exist_locally(self):
        self.repository('onekvm-ui')
        for overrides, message in [
            ('onekvm-ui=feat/missing', 'onekvm-ui has no local branch feat/missing'),
            ('onekvm-ui=bad..name', 'invalid branch for onekvm-ui'),
        ]:
            with self.subTest(overrides=overrides):
                result = self.run_script('debug', '', 'onekvm-nanokvm', str(self.worktrees), overrides)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn(message, result.stderr)
        self.assertFalse(self.worktrees.exists())

    def test_workspace_follows_override(self):
        self.assertEqual(self.check('workspace').strip(), str(self.workspace))


if __name__ == '__main__':
    unittest.main()
