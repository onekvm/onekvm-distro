"""Validate command routing without building images or changing workspace state.

Run: python3 -m unittest discover -s scripts/tests -p test_make_commands.py
"""

import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]

PRO_KERNEL_TARGETS = ('virtual/kernel onekvm-ax620e-media-modules onekvm-npu-kernel-module-ax630c '
                      'onekvm-device-nanokvm-kernel-module-lazy-cma onekvm-kernel-module-nbd '
                      'onekvm-device-nanokvm-pro-wireless-modules')

class MakeCommandsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.env_file = self.directory / 'machine.env'
        self.env_file.write_text('ONEKVM_MACHINE=onekvm-nanokvm\n')
        self.log = self.directory / 'kas.jsonl'
        self.kas = self.directory / 'kas-stub'
        self.kas.write_text('''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
path = Path(os.environ['STUB_KAS_LOG'])
record = {'args': sys.argv[1:], 'build_dir': os.environ.get('KAS_BUILD_DIR'),
          'env': {name: os.environ.get(name) for name in (
              'ONEKVM_BUILD_CONF', 'ONEKVM_EDITION', 'ONEKVM_RELEASE_CHANNEL',
              'ONEKVM_COMPONENT_LOCAL_MIRROR')}}
if 'ONEKVM_COMPONENT_TARGETS' in os.environ:
    record['env']['ONEKVM_COMPONENT_TARGETS'] = os.environ['ONEKVM_COMPONENT_TARGETS']
record['extra_env'] = {
    name: os.environ[name]
    for name in (
        'ONEKVM_JOBS', 'ONEKVM_BB_NUMBER_THREADS', 'ONEKVM_PARALLEL_MAKE_JOBS',
        'ONEKVM_ZSTD_THREADS', 'ONEKVM_BB_PRESSURE_MAX_MEMORY',
        'ONEKVM_RUST_CACHE', 'ONEKVM_RUST_CACHE_SIZE',
        'ONEKVM_SSTATE_MIRRORS', 'ONEKVM_BB_HASHSERVE_UPSTREAM',
        'ONEKVM_CONTAINER_ENGINE', 'ONEKVM_CONTAINER_PIDS_LIMIT', 'KAS_WORK_DIR', 'KAS_IMAGE',
        'ONEKVM_SSTATE_DAYS', 'ONEKVM_PARSE_CACHE_DAYS',
        'ONEKVM_BUILDSTATS_DAYS', 'ONEKVM_SEED_GIT_MIRRORS',
        'ONEKVM_DISABLE_PRIVATE_LAYER', 'https_proxy', 'NO_PROXY',
    )
    if name in os.environ
}
for event in ('start', 'end'):
    with path.open('a') as output:
        output.write(json.dumps(dict(record, event=event)) + '\\n')
    if event == 'start':
        time.sleep(.01)
''')
        self.kas.chmod(0o755)

    def run_make(self, *goals, machine=None, dry=False, jobs=False, cwd=REPO, env=None):
        self.log.unlink(missing_ok=True)
        command = ['make', '--no-print-directory', '-f', str(REPO / 'Makefile'),
                   f'ENV_FILE={self.env_file}', f'KAS={self.kas}']
        if machine:
            command.append(f'ONEKVM_MACHINE={machine}')
        if dry:
            command.append('-n')
        if jobs:
            command.append('-j8')
        # A developer's build.conf must not change these tests.
        environment = {**os.environ, 'ONEKVM_BUILD_CONF': '', 'STUB_KAS_LOG': str(self.log),
                       'ONEKVM_LOCAL_COMPONENT_LOCK': str(self.directory / 'components-local.lock')}
        for name in ('ONEKVM_EDITION', 'ONEKVM_RELEASE_CHANNEL', 'ONEKVM_COMPONENT_LOCAL_MIRROR',
                     'ONEKVM_DEBUG_WORKTREES', 'ONEKVM_COMPONENT_TARGETS',
                     'ONEKVM_JOBS', 'ONEKVM_BB_NUMBER_THREADS', 'ONEKVM_PARALLEL_MAKE_JOBS',
                     'ONEKVM_ZSTD_THREADS', 'ONEKVM_BB_PRESSURE_MAX_MEMORY',
                     'ONEKVM_RUST_CACHE', 'ONEKVM_RUST_CACHE_SIZE',
                     'ONEKVM_SSTATE_MIRRORS', 'ONEKVM_BB_HASHSERVE_UPSTREAM',
                     'ONEKVM_CONTAINER_ENGINE', 'ONEKVM_CONTAINER_PIDS_LIMIT', 'KAS_WORK_DIR', 'KAS_IMAGE',
                     'ONEKVM_SSTATE_DAYS', 'ONEKVM_PARSE_CACHE_DAYS',
                     'ONEKVM_BUILDSTATS_DAYS', 'ONEKVM_SEED_GIT_MIRRORS',
                     'ONEKVM_DISABLE_PRIVATE_LAYER',
                     'http_proxy', 'https_proxy', 'no_proxy', 'all_proxy',
                     'HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY', 'ALL_PROXY'):
            environment.pop(name, None)
        environment.update(env or {})
        result = subprocess.run(command + list(goals), cwd=cwd, env=environment,
                                text=True, capture_output=True, timeout=15)
        events = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return result, events

    def successful_calls(self, *goals, **options):
        result, events = self.run_make(*goals, **options)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([event['event'] for event in events], ['start', 'end'] * (len(events) // 2))
        return [{key: event[key] for key in ('args', 'build_dir')} for event in events[::2]]

    def test_help_never_runs_kas(self):
        for goals in [(), ('help',), ('help', 'build'), ('build', 'help'),
                      ('help', 'build', 'image'), ('build', 'image', 'help'),
                      ('help', 'build', 'kernel'), ('build', 'kernel', 'help'),
                      ('build',), ('check',), ('feed',), ('config',),
                      ('dev',), ('dev', 'repo'), ('test',), ('test', 'x86'),
                      ('workspace',), ('build', 'package'), ('build', 'extension')]:
            with self.subTest(goals=goals):
                result, events = self.run_make(*goals)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('当前机型: onekvm-nanokvm', result.stdout)
                self.assertFalse(events)

    def test_help_styles_match(self):
        prefix, _ = self.run_make('help', 'build', 'image')
        suffix, _ = self.run_make('build', 'image', 'help')
        self.assertEqual(prefix.stdout, suffix.stdout)

    def test_machine_is_read_from_config(self):
        self.env_file.write_text('ONEKVM_MACHINE=onekvm-nanokvm-pro\n')
        calls = self.successful_calls('build', 'kernel')
        self.assertEqual(calls, [{'args': ['shell', 'kas/nanokvm-pro-system.yml', '-c', 'bitbake ' + PRO_KERNEL_TARGETS],
                                 'build_dir': '/work/build-nanokvm-pro'}])

    def test_machine_build_directories(self):
        cases = {
            'onekvm-nanokvm': ('kas/nanokvm-sd.yml', '/work/build', 'bitbake virtual/kernel onekvm-video-soph-mmf-modules onekvm-device-nanokvm-wireless-modules onekvm-nanokvm-oled onekvm-device-nanokvm-aic8800-modules onekvm-device-nanokvm-kernel-module-lazy-cma onekvm-device-nanokvm-kernel-module-spacc-offload onekvm-kernel-module-nbd'),
            'onekvm-picokvm': ('kas/picokvm-system.yml', '/work/build-picokvm', 'bitbake virtual/kernel onekvm-device-nanokvm-kernel-module-lazy-cma onekvm-kernel-module-nbd'),
            'onekvm-nanokvm-pro': ('kas/nanokvm-pro-system.yml', '/work/build-nanokvm-pro', 'bitbake ' + PRO_KERNEL_TARGETS),
            'onekvm-nanokvm-go': ('kas/nanokvm-go-system.yml', '/work/build-nanokvm-go', 'bitbake virtual/kernel onekvm-ax620e-media-modules onekvm-npu-kernel-module-ax630c onekvm-device-nanokvm-kernel-module-lazy-cma onekvm-kernel-module-nbd onekvm-device-nanokvm-go-wireless-modules'),
            'onekvm-qemux86-64': ('kas/x86_64.yml', '/work/build-qemux86-64', 'bitbake virtual/kernel onekvm-kernel-module-nbd'),
        }
        for machine, (config, directory, bitbake) in cases.items():
            with self.subTest(machine=machine):
                self.assertEqual(self.successful_calls('build', 'kernel', machine=machine, jobs=True),
                                 [{'args': ['shell', config, '-c', bitbake], 'build_dir': directory}])

    def test_image_variants_include_existing_pro_sd_mapping(self):
        for machine, kind, config in [
            ('onekvm-nanokvm', 'sd', 'kas/nanokvm-sd.yml'),
            ('onekvm-nanokvm', 'nfs', 'kas/nanokvm-nfs.yml'),
            ('onekvm-nanokvm', 'bootstrap-plain', 'kas/nanokvm-sd-bootstrap-plain.yml'),
            ('onekvm-nanokvm', 'kernel-update', 'kas/nanokvm-kernel-update.yml'),
            ('onekvm-picokvm', 'sd', 'kas/picokvm-sd.yml'),
            ('onekvm-nanokvm-pro', 'sd', 'kas/nanokvm-pro-sd.yml'),
            ('onekvm-nanokvm-pro', 'emmc', 'kas/nanokvm-pro-emmc.yml'),
            ('onekvm-nanokvm-pro', 'nfs', 'kas/nanokvm-pro-nfs.yml'),
            ('onekvm-qemux86-64', 'default', 'kas/x86_64.yml'),
        ]:
            with self.subTest(machine=machine, kind=kind):
                calls = self.successful_calls('build', 'image', kind, machine=machine, jobs=True)
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0]['args'], ['build', config])

    def test_firmware_mapping(self):
        for machine, config, directory in [
            ('onekvm-nanokvm-go', 'kas/nanokvm-go-firmware.yml', '/work/build-nanokvm-go'),
            ('onekvm-nanokvm-pro', 'kas/nanokvm-pro-firmware.yml', '/work/build-nanokvm-pro'),
            ('onekvm-picokvm', 'kas/picokvm-firmware.yml', '/work/build-picokvm'),
        ]:
            with self.subTest(machine=machine):
                self.assertEqual(self.successful_calls('build', 'firmware', machine=machine, jobs=True),
                                 [{'args': ['build', config], 'build_dir': directory}])

    def test_virtual_target_pins_the_oe_desktop(self):
        source = (REPO / 'meta-qemu/meta-qemux86-64/recipes-onekvm/onekvm-qemu-sim'
                  / 'onekvm-virtual-target.inc').read_text()
        self.assertIn('SRCREV = "aedffdef8c1771daf98f1e747775e5b047665ba7"', source)

    def test_packages_and_extensions_run_once_under_parallel_make(self):
        calls = self.successful_calls('build', 'package', 'mmf', 'onekvm-core', jobs=True)
        self.assertEqual(calls[0]['args'][-1], 'bitbake -c package_write_ipk onekvm-video-soph-mmf-runtime onekvm-video-soph-mmf onekvm-core onekvm-video-soph-mmf-runtime:do_rm_work onekvm-video-soph-mmf:do_rm_work onekvm-core:do_rm_work')
        self.assertEqual(len(calls), 1)
        calls = self.successful_calls('build', 'package', 'virtual/kernel')
        self.assertEqual(calls[0]['args'][-1], 'bitbake -c package_write_ipk virtual/kernel virtual/kernel:do_rm_work')
        calls = self.successful_calls('build', 'extension', 'samba', 'host', 'wireguard', 'nanokvm-oled', jobs=True)
        self.assertEqual(calls[0]['args'][-1], 'bitbake -c package_write_ipk onekvm-extension-samba onekvm-samba-runtime onekvm-extension-host onekvm-extension-wireguard onekvm-extension-nanokvm-oled onekvm-extension-samba:do_rm_work onekvm-samba-runtime:do_rm_work onekvm-extension-host:do_rm_work onekvm-extension-wireguard:do_rm_work onekvm-extension-nanokvm-oled:do_rm_work')
        self.assertEqual(len(calls), 1)

    def test_private_extension_ids_resolve_to_component_targets(self):
        lock = self.directory / "meta-onekvm-private/conf/components.lock"
        lock.parent.mkdir(parents=True)
        lock.write_text(
            f"sample|sample-private|file:///sources/sample-private|{'1' * 40}|"
            "oe-recipes|sample,sample-helper\n"
        )
        env = {"ONEKVM_WORKSPACE_DIR": str(self.directory)}
        for kind, operand, expected in (
            ("extension", "sample", "sample sample-helper"),
            ("package", "sample-helper", "sample-helper"),
        ):
            with self.subTest(kind=kind):
                result, events = self.run_make("build", kind, operand, env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(events[0]["env"]["ONEKVM_COMPONENT_TARGETS"], expected)
        result, events = self.run_make("build", "extension", "sample",
                                       env={"ONEKVM_WORKSPACE_DIR": str(self.directory / "public")})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown extension 'sample'", result.stderr)
        self.assertFalse(events)

    def test_local_extension_ids_resolve_to_component_targets(self):
        (self.directory / "components-local.lock").write_text(
            "# key|repository|URL|commit|layer|recipes\n"
            f"hello|onekvm-extension-hello|file:///sources/onekvm-extension-hello|{'0' * 40}|"
            "oe-recipes|onekvm-extension-hello\n"
        )
        for operand in ("hello", "onekvm-extension-hello"):
            with self.subTest(operand=operand):
                result, events = self.run_make("build", "extension", operand)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(events[0]["env"]["ONEKVM_COMPONENT_TARGETS"], "onekvm-extension-hello")
        result, _ = self.run_make("config", "show")
        self.assertIn(f"ONEKVM_LOCAL_COMPONENT_LOCK={self.directory / 'components-local.lock'}\n", result.stdout)
        (self.directory / "components-local.lock").unlink()
        result, events = self.run_make("build", "extension", "hello")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown extension 'hello'", result.stderr)
        self.assertFalse(events)

    def test_machine_specific_ipk_commands_reuse_configured_directories(self):
        configured = 'ONEKVM_MACHINE=onekvm-nanokvm-pro\n'
        self.env_file.write_text(configured)
        cases = {
            'onekvm-nanokvm': ('kas/nanokvm-sd.yml', '/work/build'),
            'onekvm-nanokvm-pro': ('kas/nanokvm-pro-system.yml', '/work/build-nanokvm-pro'),
            'onekvm-picokvm': ('kas/picokvm-system.yml', '/work/build-picokvm'),
            'onekvm-nanokvm-go': ('kas/nanokvm-go-system.yml', '/work/build-nanokvm-go'),
            'onekvm-qemux86-64': ('kas/x86_64.yml', '/work/build-qemux86-64'),
        }
        for machine, (config, directory) in cases.items():
            for kind, operands, targets in [
                ('package', ['onekvm-core', 'onekvm-ui'], 'onekvm-core onekvm-ui'),
                ('extension', ['host'], 'onekvm-extension-host'),
            ]:
                with self.subTest(machine=machine, kind=kind):
                    calls = self.successful_calls('build', kind, *operands,
                                                  machine=machine, jobs=True)
                    self.assertEqual(calls, [{
                        'args': ['shell', config, '-c', 'bitbake -c package_write_ipk ' + targets
                                 + ''.join(' %s:do_rm_work' % name for name in targets.split())],
                        'build_dir': directory,
                    }])
                    self.assertEqual(self.env_file.read_text(), configured)

    def test_feed_build_reuses_selected_machine_configuration(self):
        for machine, config, directory in [
            ('onekvm-nanokvm', 'kas/nanokvm-sd.yml', '/work/build'),
            ('onekvm-nanokvm-pro', 'kas/nanokvm-pro-system.yml', '/work/build-nanokvm-pro'),
            ('onekvm-picokvm', 'kas/picokvm-system.yml', '/work/build-picokvm'),
            ('onekvm-qemux86-64', 'kas/x86_64.yml', '/work/build-qemux86-64'),
        ]:
            with self.subTest(machine=machine):
                calls = self.successful_calls('feed', 'build', machine=machine, jobs=True)
                self.assertEqual(calls, [{
                    'args': ['shell', config, '-c', 'bitbake packagegroup-onekvm-feed-tools'],
                    'build_dir': directory,
                }])

    def test_feed_publish_builds_before_staging(self):
        result, events = self.run_make('feed', 'publish', dry=True, jobs=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(events)
        build = result.stdout.index('bitbake packagegroup-onekvm-feed-tools')
        publish = result.stdout.index('scripts/publish-feed.sh publish')
        self.assertLess(build, publish)
        for action in ('stage', 'serve'):
            with self.subTest(action=action):
                result, events = self.run_make('feed', action, dry=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn('bitbake', result.stdout)
                self.assertFalse(events)

    def test_legacy_commands_are_rejected_before_work(self):
        commands = '''menuconfig machine-info kernel firmware image package extension
            qemu shell parse linux-menuconfig dev-repo dev-repo-list dev-repo-reset
            disk-usage clean-build check-all check-layers check-layer-onekvm
            check-layer-bsp check-selected-machine x86-smoke x86-test x86-cold-boot
            x86-ab x86-edition x86-security x86-storage x86-power-cut x86-ab-cycles
            x86-build-paths x86-runtime-acceptance x86-release-evidence x86-acceptance'''.split()
        goals_to_reject = [(command,) for command in commands] + [
            ('image', 'sd'), ('package', 'mmf'), ('extension', 'wireguard'),
            ('help', 'kernel'), ('image', 'help'), ('config', 'validate')]
        for goals in goals_to_reject:
            with self.subTest(goals=goals):
                result, events = self.run_make(*goals, jobs=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('unknown', result.stderr)
                self.assertFalse(events)

    def test_explicit_build_and_default_image(self):
        expected = [{'args': ['build', 'kas/nanokvm-sd.yml'], 'build_dir': '/work/build'}]
        for goals in [('build', 'all'), ('build', 'image'), ('build', 'image', 'default')]:
            with self.subTest(goals=goals):
                self.assertEqual(self.successful_calls(*goals, jobs=True), expected)
        for machine, config, directory in [
            ('onekvm-nanokvm-pro', 'kas/nanokvm-pro-sd.yml', '/work/build-nanokvm-pro'),
            ('onekvm-picokvm', 'kas/picokvm-sd.yml', '/work/build-picokvm'),
            ('onekvm-nanokvm-go', 'kas/nanokvm-go-sd.yml', '/work/build-nanokvm-go'),
        ]:
            with self.subTest(machine=machine):
                self.assertEqual(self.successful_calls('build', 'image', machine=machine, jobs=True),
                                 [{'args': ['build', config], 'build_dir': directory}])

    def test_invalid_input_cannot_start_work(self):
        for goals, machine in [
            (('build', 'kernle'), None),
            (('build', 'kernel', 'firmware'), None),
            (('kernel', 'firmware'), None),
            (('build', 'image', 'sd', 'nfs'), None),
            (('feed', 'stage', 'serve'), None),
            (('build', 'package', 'kernel'), None),
            (('build', 'extension', 'unknown'), None),
            (('build', 'package', 'rk-mpp'), None),
            (('build', 'image', 'emmc'), None),
            (('build', 'firmware'), 'onekvm-qemux86-64'),
            (('build', 'kernel'), 'unknown-machine'),
            (('help', 'build', 'wrong'), None),
            (('_build-kernel',), None),
            (('package',), None),
            (('extension',), None),
        ]:
            with self.subTest(goals=goals, machine=machine):
                result, events = self.run_make(*goals, machine=machine, jobs=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(events)

    def test_group_workflows_stay_sequential(self):
        calls = self.successful_calls('check', 'all', jobs=True)
        self.assertEqual(len(calls), 4)
        self.assertEqual([call['args'][1] for call in calls],
                         ['kas/x86_64.yml', 'kas/nanokvm-sd.yml', 'kas/check-layer.yml', 'kas/check-layer.yml'])
        for call in calls[-2:]:
            self.assertIn('--no-auto-dependency --dependency /work/meta-openembedded/meta-oe',
                          call['args'][-1])
        calls = self.successful_calls('test', 'x86', 'runtime', jobs=True)
        self.assertEqual(len(calls), 7)
        for call in (calls[0], calls[1], calls[5]):
            self.assertEqual(call['build_dir'], '/work/build-qemux86-64')
            self.assertTrue(call['args'][-1].startswith('KAS_BUILD_DIR=/work/build-qemux86-64 '))
        commands = [call['args'][-1].removeprefix('KAS_BUILD_DIR=/work/build-qemux86-64 ')
                    for call in calls]
        self.assertEqual([command.split()[0] for command in commands], [
            '/repo/scripts/x86/cold-boot-test.sh', '/repo/scripts/x86/ab-test.sh',
            'bitbake',
            '/repo/scripts/x86/security-test.sh', '/repo/scripts/x86/storage-test.sh',
            '/repo/scripts/x86/power-cut-test.sh', '/repo/scripts/x86/ab-cycle-test.sh'])
        self.assertEqual(calls[2]['args'][-1],
                         'bitbake -c package_write_ipk onekvm-extension-smoke onekvm-feed-metadata '
                         'onekvm-extension-smoke:do_rm_work onekvm-feed-metadata:do_rm_work')

    def test_configuration_is_inspectable_from_another_directory(self):
        result, events = self.run_make('config', 'show', cwd=self.directory)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('ONEKVM_MACHINE=onekvm-nanokvm', result.stdout)
        self.assertIn('KAS_CONFIG=kas/nanokvm-sd.yml', result.stdout)
        cpus = os.cpu_count() or 8
        self.assertIn(f'ONEKVM_JOBS={cpus}\n', result.stdout)
        self.assertIn(f'ONEKVM_ZSTD_THREADS={min(cpus, 8)}\n', result.stdout)
        self.assertFalse(events)

    def test_build_conf_settings_follow_the_selected_machine(self):
        conf = self.directory / 'build.conf'
        conf.write_text('''[common]
edition = pro
release_channel = stable
component_local_mirror = yes

[onekvm-nanokvm-go]
release_channel = preview
component_local_mirror = no
''')
        env = {'ONEKVM_BUILD_CONF': str(conf)}
        selected = lambda machine, **options: self.run_make(
            'build', 'kernel', machine=machine, **{'env': env, **options})[1][0]['env']
        self.assertEqual(selected('onekvm-nanokvm'), {
            'ONEKVM_BUILD_CONF': str(conf), 'ONEKVM_EDITION': 'pro',
            'ONEKVM_RELEASE_CHANNEL': 'stable', 'ONEKVM_COMPONENT_LOCAL_MIRROR': '1'})
        self.assertEqual(selected('onekvm-nanokvm-go'), {
            'ONEKVM_BUILD_CONF': str(conf), 'ONEKVM_EDITION': 'pro',
            'ONEKVM_RELEASE_CHANNEL': 'preview', 'ONEKVM_COMPONENT_LOCAL_MIRROR': ''})
        # The file replaces .env values, including a "no" over an enabled mirror.
        self.env_file.write_text('ONEKVM_MACHINE=onekvm-nanokvm\nONEKVM_EDITION=standard\n'
                                 'ONEKVM_RELEASE_CHANNEL=preview\nONEKVM_COMPONENT_LOCAL_MIRROR=1\n')
        self.assertEqual(selected('onekvm-nanokvm'), {
            'ONEKVM_BUILD_CONF': str(conf), 'ONEKVM_EDITION': 'pro',
            'ONEKVM_RELEASE_CHANNEL': 'stable', 'ONEKVM_COMPONENT_LOCAL_MIRROR': '1'})
        self.assertEqual(selected('onekvm-nanokvm-go')['ONEKVM_COMPONENT_LOCAL_MIRROR'], '')
        # The environment and the command line replace the file's values.
        self.env_file.write_text('ONEKVM_MACHINE=onekvm-nanokvm\n')
        env.update(ONEKVM_EDITION='standard', ONEKVM_COMPONENT_LOCAL_MIRROR='')
        self.assertEqual(selected('onekvm-nanokvm'), {
            'ONEKVM_BUILD_CONF': str(conf), 'ONEKVM_EDITION': 'standard',
            'ONEKVM_RELEASE_CHANNEL': 'stable', 'ONEKVM_COMPONENT_LOCAL_MIRROR': ''})
        result, events = self.run_make('ONEKVM_EDITION=pro', 'build', 'kernel', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events[0]['env']['ONEKVM_EDITION'], 'pro')

    def test_build_conf_selects_the_machine(self):
        conf = self.directory / 'build.go.conf'
        conf.write_text('[common]\nmachine = onekvm-nanokvm-go\n\n'
                        '[onekvm-nanokvm-go]\nrelease_channel = stable\n')
        self.env_file.write_text('ONEKVM_MACHINE=onekvm-nanokvm-pro\n')
        go = {'args': ['shell', 'kas/nanokvm-go-system.yml', '-c', 'bitbake virtual/kernel onekvm-ax620e-media-modules '
                       'onekvm-npu-kernel-module-ax630c onekvm-device-nanokvm-kernel-module-lazy-cma '
                       'onekvm-kernel-module-nbd onekvm-device-nanokvm-go-wireless-modules'],
              'build_dir': '/work/build-nanokvm-go'}
        # The file replaces the .env machine, and its machine section applies.
        result, events = self.run_make(f'CONF={conf}', 'build', 'kernel')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({key: events[0][key] for key in go}, go)
        self.assertEqual(events[0]['env']['ONEKVM_RELEASE_CHANNEL'], 'stable')
        result, _ = self.run_make(f'CONF={conf}', 'config', 'show')
        self.assertIn('ONEKVM_MACHINE=onekvm-nanokvm-go\n', result.stdout)
        self.assertIn('当前机型: onekvm-nanokvm-go', self.run_make(f'CONF={conf}', 'help')[0].stdout)
        # The command line wins, and so does the environment when .env is silent.
        result, events = self.run_make(f'CONF={conf}', 'build', 'kernel', machine='onekvm-picokvm')
        self.assertEqual(events[0]['build_dir'], '/work/build-picokvm')
        self.assertEqual(events[0]['env']['ONEKVM_RELEASE_CHANNEL'], 'preview')
        self.env_file.write_text('')
        result, events = self.run_make(f'CONF={conf}', 'build', 'kernel',
                                       env={'ONEKVM_MACHINE': 'onekvm-picokvm'})
        self.assertEqual(events[0]['build_dir'], '/work/build-picokvm')
        # make config machine still writes .env and says the file wins.
        result, events = self.run_make(f'CONF={conf}', 'config', 'machine', 'MACHINE=onekvm-picokvm')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-picokvm\n')
        self.assertIn(f'{conf} 中的 machine = onekvm-nanokvm-go 优先于 .env', result.stdout)
        result, _ = self.run_make('config', 'machine', 'MACHINE=onekvm-picokvm')
        self.assertNotIn('优先于 .env', result.stdout)

    def test_build_conf_debug_sources_are_inspectable(self):
        conf = self.directory / 'build.conf'
        source = self.directory / 'ui-source'
        source.mkdir()
        conf.write_text(f'[onekvm-nanokvm-go]\ndebug.onekvm-ui = {source}\n')
        env = {'ONEKVM_BUILD_CONF': str(conf)}
        result, events = self.run_make('config', 'show', machine='onekvm-nanokvm-go', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'ONEKVM_BUILD_CONF={conf}\n', result.stdout)
        self.assertIn(f'DEBUG_SOURCE=onekvm-ui {source} {source}\n', result.stdout)
        self.assertFalse(events)
        result, _ = self.run_make('config', 'show', env=env)
        self.assertNotIn('DEBUG_SOURCE=', result.stdout)
        result, _ = self.run_make('config', 'show', machine='onekvm-nanokvm-go',
                                  env={**env, 'ONEKVM_DEBUG_WORKTREES': 'onekvm-ui=off'})
        self.assertNotIn('DEBUG_SOURCE=', result.stdout)

    def test_conf_selects_a_file_relative_to_the_make_directory(self):
        conf = self.directory / 'build.go.conf'
        conf.write_text('[common]\nrelease_channel = stable\n')
        default = self.directory / 'default.conf'
        default.write_text('[common]\nedition = pro\n')
        env = {'ONEKVM_BUILD_CONF': str(default)}
        for goals in (('CONF=build.go.conf', 'build', 'kernel'),
                      ('ONEKVM_BUILD_CONF=build.go.conf', 'build', 'kernel')):
            with self.subTest(goals=goals):
                result, events = self.run_make(*goals, cwd=self.directory, env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(events[0]['env'], {
                    'ONEKVM_BUILD_CONF': str(conf), 'ONEKVM_EDITION': 'standard',
                    'ONEKVM_RELEASE_CHANNEL': 'stable', 'ONEKVM_COMPONENT_LOCAL_MIRROR': ''})
        # CONF is too generic to take from the environment.
        result, events = self.run_make('build', 'kernel', cwd=self.directory,
                                       env={**env, 'CONF': str(conf)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events[0]['env']['ONEKVM_BUILD_CONF'], str(default))
        self.assertEqual(events[0]['env']['ONEKVM_EDITION'], 'pro')
        result, events = self.run_make('CONF=', 'config', 'show', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('ONEKVM_BUILD_CONF= (disabled)\n', result.stdout)
        self.assertIn('ONEKVM_EDITION=standard\n', result.stdout)

    def test_invalid_build_conf_stops_before_work(self):
        conf = self.directory / 'build.conf'
        conf.write_text('[common]\nedition = ultra\n')
        result, events = self.run_make('build', 'kernel', env={'ONEKVM_BUILD_CONF': str(conf)})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('edition must be standard or pro', result.stderr)
        self.assertIn('invalid build configuration', result.stderr)
        self.assertFalse(events)
        result, _ = self.run_make('config', 'show', env={'ONEKVM_BUILD_CONF': str(self.directory / 'absent.conf')})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('absent.conf (not present)', result.stdout)

    def test_env_and_build_conf_export_build_tuning_and_runtime_settings(self):
        self.env_file.write_text(
            'ONEKVM_MACHINE=onekvm-nanokvm\n'
            'ONEKVM_JOBS=12\n'
            'ONEKVM_ZSTD_THREADS=6\n'
            'ONEKVM_BB_PRESSURE_MAX_MEMORY=0\n'
            'ONEKVM_RUST_CACHE=0\n'
            'ONEKVM_RUST_CACHE_SIZE=40G\n'
            'ONEKVM_SSTATE_MIRRORS=https://sstate.example.com/all\n'
            'ONEKVM_BB_HASHSERVE_UPSTREAM=hashserv.example.com:8686\n'
            'ONEKVM_CONTAINER_ENGINE=podman\n'
            'ONEKVM_CONTAINER_PIDS_LIMIT=4096\n'
            'KAS_WORK_DIR=/tmp/custom-oe\n'
            'KAS_IMAGE=example.invalid/kas:5.2\n'
            'ONEKVM_SSTATE_DAYS=14\n'
            'https_proxy=http://127.0.0.1:8080\n'
            'NO_PROXY=localhost\n'
        )
        result, events = self.run_make('build', 'kernel')
        self.assertEqual(result.returncode, 0, result.stderr)
        extra = events[0]['extra_env']
        self.assertEqual(extra['ONEKVM_JOBS'], '12')
        self.assertEqual(extra['ONEKVM_BB_NUMBER_THREADS'], '12')
        self.assertEqual(extra['ONEKVM_PARALLEL_MAKE_JOBS'], '12')
        self.assertEqual(extra['ONEKVM_ZSTD_THREADS'], '6')
        self.assertEqual(extra['ONEKVM_BB_PRESSURE_MAX_MEMORY'], '0')
        self.assertEqual(extra['ONEKVM_RUST_CACHE'], '0')
        self.assertEqual(extra['ONEKVM_RUST_CACHE_SIZE'], '40G')
        self.assertEqual(extra['ONEKVM_SSTATE_MIRRORS'], 'https://sstate.example.com/all')
        self.assertEqual(extra['ONEKVM_BB_HASHSERVE_UPSTREAM'], 'hashserv.example.com:8686')
        self.assertEqual(extra['ONEKVM_CONTAINER_ENGINE'], 'podman')
        self.assertEqual(extra['ONEKVM_CONTAINER_PIDS_LIMIT'], '4096')
        self.assertEqual(extra['KAS_WORK_DIR'], '/tmp/custom-oe')
        self.assertEqual(extra['KAS_IMAGE'], 'example.invalid/kas:5.2')
        self.assertEqual(extra['ONEKVM_SSTATE_DAYS'], '14')
        self.assertEqual(extra['https_proxy'], 'http://127.0.0.1:8080')
        self.assertEqual(extra['NO_PROXY'], 'localhost')

        conf = self.directory / 'build.conf'
        conf.write_text('[common]\njobs = 4\nparallel_make_jobs = 6\nbb_pressure_max_memory = 15000\n')
        result, events = self.run_make(f'CONF={conf}', 'build', 'kernel')
        self.assertEqual(result.returncode, 0, result.stderr)
        extra = events[0]['extra_env']
        self.assertEqual(extra['ONEKVM_JOBS'], '4')
        self.assertEqual(extra['ONEKVM_BB_NUMBER_THREADS'], '4')
        self.assertEqual(extra['ONEKVM_PARALLEL_MAKE_JOBS'], '6')
        self.assertEqual(extra['ONEKVM_BB_PRESSURE_MAX_MEMORY'], '15000')

        result, _ = self.run_make(f'CONF={conf}', 'config', 'show')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('ONEKVM_JOBS=4\n', result.stdout)
        self.assertIn('ONEKVM_BB_NUMBER_THREADS=4\n', result.stdout)
        self.assertIn('ONEKVM_PARALLEL_MAKE_JOBS=6\n', result.stdout)
        self.assertIn('ONEKVM_ZSTD_THREADS=6\n', result.stdout)
        self.assertIn('ONEKVM_BB_PRESSURE_MAX_MEMORY=15000\n', result.stdout)
        self.assertIn('ONEKVM_RUST_CACHE=0\n', result.stdout)
        self.assertIn('ONEKVM_RUST_CACHE_SIZE=40G\n', result.stdout)

    def make_workspace(self, machine):
        """Create local repositories for every workspace entry of a machine."""
        workspace = self.directory / 'workspace'
        workspace.mkdir(exist_ok=True)
        listed = subprocess.run([str(REPO / 'scripts/workspace-repos.sh'), machine],
                                check=True, capture_output=True, text=True).stdout.split()
        git_env = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull,
                   'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.invalid',
                   'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@example.invalid'}
        for entry in listed:
            directory, _, branches = entry.split('|')
            repository = workspace / directory
            subprocess.run(['git', 'init', '-q', '-b', 'main', str(repository)],
                           check=True, env=git_env)
            subprocess.run(['git', '-C', str(repository), 'commit', '-q', '--allow-empty', '-m', 'init'],
                           check=True, env=git_env)
            for branch in filter(None, branches.split(',')):
                if branch != 'main':
                    subprocess.run(['git', '-C', str(repository), 'branch', branch],
                                   check=True, env=git_env)
        return workspace, listed

    def plain_menu_path(self):
        """PATH without dialog and whiptail, so menus fall back to plain text."""
        bin_dir = self.directory / 'bin'
        bin_dir.mkdir(exist_ok=True)
        for directory in os.environ['PATH'].split(os.pathsep):
            if not os.path.isdir(directory):
                continue
            for name in os.listdir(directory):
                target = bin_dir / name
                if name in ('dialog', 'whiptail') or target.exists() or target.is_symlink():
                    continue
                target.symlink_to(os.path.join(directory, name))
        return str(bin_dir)

    def run_in_terminal(self, command, answer, env):
        """Run a command on a pseudo-terminal and type one answer."""
        master, slave = os.openpty()
        process = subprocess.Popen(command, cwd=REPO, env=env, stdin=slave,
                                   stdout=slave, stderr=slave, close_fds=True)
        os.close(slave)
        os.write(master, answer.encode() + b'\n')
        output = b''
        while True:
            ready, _, _ = select.select([master], [], [], 15)
            if not ready:
                process.kill()
                break
            try:
                chunk = os.read(master, 4096)
            except OSError:
                break
            if not chunk:
                break
            output += chunk
        os.close(master)
        return process.wait(timeout=15), output.decode(errors='replace')

    def test_workspace_setup_saves_requested_machine(self):
        workspace, listed = self.make_workspace('onekvm-picokvm')
        env = {'ONEKVM_WORKSPACE_DIR': str(workspace), 'GIT_CONFIG_GLOBAL': os.devnull}
        # A one-off machine does not change the default.
        result, _ = self.run_make('workspace', 'setup', machine='onekvm-picokvm', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'Source repositories ready: {len(listed)}', result.stdout)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-nanokvm\n')
        # MACHINE= saves the machine, then prepares its repositories.
        result, events = self.run_make('workspace', 'setup', 'MACHINE=onekvm-picokvm', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-picokvm\n')
        self.assertIn(f'Source repositories ready: {len(listed)}', result.stdout)
        self.assertFalse(events)
        # make setup is the same command.
        self.env_file.write_text('ONEKVM_MACHINE=onekvm-nanokvm\n')
        result, _ = self.run_make('setup', 'MACHINE=onekvm-picokvm', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-picokvm\n')
        self.assertIn(f'Source repositories ready: {len(listed)}', result.stdout)
        self.assertIn('make setup', self.run_make('help', 'setup')[0].stdout)
        result, _ = self.run_make('workspace', 'setup', 'MACHINE=unknown', env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('Source repositories ready', result.stdout)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-picokvm\n')

    def test_workspace_setup_asks_for_a_machine_once(self):
        workspace, listed = self.make_workspace('onekvm-picokvm')
        self.env_file.write_text('')
        env = {**os.environ, 'ONEKVM_BUILD_CONF': '', 'ONEKVM_WORKSPACE_DIR': str(workspace),
               'GIT_CONFIG_GLOBAL': os.devnull, 'PATH': self.plain_menu_path()}
        env.pop('ONEKVM_MACHINE', None)
        command = ['make', '--no-print-directory', '-f', str(REPO / 'Makefile'),
                   f'ENV_FILE={self.env_file}', 'setup']
        status, output = self.run_in_terminal(command, '2', env)
        self.assertEqual(status, 0, output)
        self.assertIn('2) onekvm-picokvm', output)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-picokvm\n')
        self.assertIn(f'Source repositories ready: {len(listed)}', output)
        # Once chosen, setup no longer asks.
        status, output = self.run_in_terminal(command, '', env)
        self.assertEqual(status, 0, output)
        self.assertNotIn('Select the build machine', output)
        # Without a terminal, the default is named instead of asked.
        self.env_file.write_text('')
        (self.directory / 'empty').mkdir()
        result, _ = self.run_make('workspace', 'setup', env={
            'ONEKVM_WORKSPACE_DIR': str(self.directory / 'empty'),
            'ONEKVM_GITHUB_URL': 'file:///nonexistent'})
        self.assertIn('未选择机型，按默认 onekvm-nanokvm 准备', result.stdout)
        self.assertEqual(self.env_file.read_text(), '')

    def test_plain_machine_menu_without_dialog(self):
        env = {**os.environ, 'PATH': self.plain_menu_path()}
        script = ['sh', str(REPO / 'scripts/select-machine.sh'), str(self.env_file)]
        status, output = self.run_in_terminal(script, '4', env)
        self.assertEqual(status, 0, output)
        self.assertIn('* 1) onekvm-nanokvm', output)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-nanokvm-go\n')
        status, output = self.run_in_terminal(script, '', env)
        self.assertEqual(status, 0, output)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-nanokvm-go\n')
        status, output = self.run_in_terminal(script, '0', env)
        self.assertEqual(status, 2, output)
        self.assertEqual(self.env_file.read_text(), 'ONEKVM_MACHINE=onekvm-nanokvm-go\n')

    def test_machine_selection_only_updates_requested_config_file(self):
        self.env_file.write_text('# Test config\nONEKVM_MACHINE=onekvm-nanokvm\nCUSTOM=value\n')
        result, events = self.run_make('config', 'machine', 'MACHINE=onekvm-picokvm')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.env_file.read_text(), '# Test config\nCUSTOM=value\nONEKVM_MACHINE=onekvm-picokvm\n')
        self.assertFalse(events)


if __name__ == '__main__':
    unittest.main()
