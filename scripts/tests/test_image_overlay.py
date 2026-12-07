"""Exercise pre-mount refresh against a real writable tree and overlay xattrs."""
from pathlib import Path
import hashlib
import os
import shlex
import shutil
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / 'meta-onekvm/recipes-core/initrdscripts/initramfs-framework/onekvm-image-overlay'


class OverlayCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.ro, self.rw, self.upper = [self.base / x for x in ('ro', 'rw', 'upper')]
        for tree in (self.ro, self.upper):
            (tree / 'usr/bin').mkdir(parents=True)
            (tree / 'usr/bin/core').write_text('new' if tree == self.ro else 'old')
        metadata = self.ro / 'usr/share/onekvm'
        (metadata / 'opkg-baseline/info').mkdir(parents=True)
        (metadata / 'build-id').write_text('r53\n')
        (metadata / 'kernel-magic').write_text('sha256:new\n')
        self.list = metadata / 'opkg-baseline/info/core.list'
        self.list.write_text('/usr\t755\n/usr/bin\t755\n/usr/bin/core\t755\n/usr/bin/core-link\t777\n')
        (self.ro / 'usr/bin/core-link').symlink_to('core')
        (self.upper / 'usr/bin/core-link').symlink_to('old-core')
        self.marker = self.upper / '.onekvm-image-build-id'
        self.kernel_marker = self.upper / '.onekvm-kernel-magic'
        self.kernel_marker.write_text('sha256:new\n')
        self.pending = self.rw / 'storage/onekvm/.image-refresh-pending'
        self.pending.parent.mkdir(parents=True)
        for path in ('etc/config', 'usr/local/custom', 'usr/lib/modules/optional.ko', 'usr/bin/custom'):
            file = self.upper / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text('preserved')
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        # Use real user xattrs even on hosts without attr installed.
        for name, operation in [('getfattr', 'os.getxattr(sys.argv[-1], sys.argv[2])'),
                                ('setfattr', 'os.removexattr(sys.argv[-1], sys.argv[2])')]:
            tool = self.bin / name
            tool.write_text('#!/usr/bin/env python3\nimport os, sys\n' + operation + '\n')
            tool.chmod(0o755)
        tool = self.bin / 'sync'
        tool.write_text('#!/bin/sh\nexit 0\n')
        tool.chmod(0o755)

    def run_script(self):
        return subprocess.run(self.shell + [str(SCRIPT), str(self.ro), str(self.rw), str(self.upper)],
                              env={**os.environ, 'PATH': self.path()},
                              capture_output=True, text=True, timeout=20)

    shell = ['sh']

    def path(self):
        return str(self.bin) + ':' + os.environ['PATH']

    def run_helper(self, success=True):
        proc = self.run_script()
        self.assertEqual(proc.returncode == 0, success, proc.stderr)
        for path in ('etc/config', 'usr/local/custom', 'usr/lib/modules/optional.ko', 'usr/bin/custom'):
            self.assertEqual((self.upper / path).read_text(), 'preserved')
        return proc


    def assert_refreshed(self):
        self.assertFalse((self.upper / 'usr/bin/core').exists())
        self.assertFalse((self.upper / 'usr/bin/core-link').is_symlink())
        self.assertEqual(self.marker.read_text(), 'r53\n')


class ImageOverlayTests(OverlayCase):
    def test_new_image_removes_old_owned_files_and_symlinks(self):
        self.marker.write_text('r37\n')
        self.run_helper()
        self.assert_refreshed()

    def test_same_image_keeps_independent_package_update(self):
        self.marker.write_text('r53\n')
        self.run_helper()
        self.assertEqual((self.upper / 'usr/bin/core').read_text(), 'old')

    def test_reused_slot_and_legacy_kernel_marker(self):
        self.marker.write_text('r53\n')
        self.kernel_marker.write_text('sha256:old\n')
        self.run_helper()
        self.assert_refreshed()

    def test_same_build_reinstallation_forces_refresh(self):
        self.marker.write_text('r53\n')
        self.pending.write_text('r53\n')
        self.run_helper()
        self.assert_refreshed()
        self.assertFalse(self.pending.exists())

    def test_legacy_upper_without_image_marker(self):
        self.run_helper()
        self.assert_refreshed()

    def test_owned_opaque_directory_exposes_new_lower_files(self):
        directory = self.upper / 'usr/bin'
        os.setxattr(directory, 'user.overlay.opaque', b'y')
        self.run_helper()
        self.assertNotIn('user.overlay.opaque', os.listxattr(directory))
        self.assert_refreshed()

    def test_fresh_upper_only_records_the_image(self):
        for path in ('usr/bin/core', 'usr/bin/core-link', 'usr/bin/custom', 'usr/local/custom',
                     'usr/lib/modules/optional.ko'):
            (self.upper / path).unlink()
        for path in ('usr/lib/modules', 'usr/lib', 'usr/local', 'usr/bin', 'usr'):
            (self.upper / path).rmdir()
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse((self.upper / 'usr').exists())
        self.assertEqual(self.marker.read_text(), 'r53\n')

    def test_opaque_owned_directory_without_owned_upper_files(self):
        for path in ('usr/bin/core', 'usr/bin/core-link'):
            (self.upper / path).unlink()
        os.setxattr(self.upper / 'usr/bin', 'user.overlay.opaque', b'y')
        self.run_helper()
        self.assertNotIn('user.overlay.opaque', os.listxattr(self.upper / 'usr/bin'))
        self.assert_refreshed()

    def test_upper_parent_symlink_cannot_escape(self):
        outside = self.base / 'outside'
        outside.mkdir()
        (outside / 'core').write_text('do not touch')
        for entry in (self.upper / 'usr/bin').iterdir():
            entry.unlink()
        (self.upper / 'usr/bin').rmdir()
        (self.upper / 'usr/bin').symlink_to(outside, target_is_directory=True)
        # custom was removed to construct this fixture; preserve its equivalent.
        (self.ro / 'usr/bin/custom').write_text('preserved')
        self.list.write_text('/usr/bin/core\t755\n')
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((outside / 'core').read_text(), 'do not touch')
        self.assertTrue((self.upper / 'usr/bin').is_dir())
        self.assertFalse((self.upper / 'usr/bin').is_symlink())

    def test_bad_path_fails_without_advancing_marker(self):
        self.marker.write_text('r37\n')
        self.list.write_text('/usr/../../outside\t755\n')
        self.run_helper(False)
        self.assertEqual(self.marker.read_text(), 'r37\n')

    def test_unexpected_directory_content_is_not_deleted(self):
        (self.upper / 'usr/bin/core').unlink()
        (self.upper / 'usr/bin/core').mkdir()
        (self.upper / 'usr/bin/core/keep').write_text('keep')
        self.run_helper(False)
        self.assertEqual((self.upper / 'usr/bin/core/keep').read_text(), 'keep')
        self.assertFalse(self.marker.exists())

    def test_attribute_removal_failure_does_not_advance_marker(self):
        self.marker.write_text('r37\n')
        os.setxattr(self.upper / 'usr/bin', 'user.overlay.opaque', b'y')
        (self.bin / 'setfattr').write_text('#!/bin/sh\nexit 1\n')
        self.run_helper(False)
        self.assertEqual(self.marker.read_text(), 'r37\n')

    def add_database(self, slot, build='r53', magic='sha256:new'):
        """A slot database whose core and module packages were replaced."""
        image = self.ro / 'usr/share/onekvm/opkg-baseline'
        (image / 'status').write_text(
            'Package: core\nVersion: 1\nStatus: install ok installed\n\n'
            'Package: kernel-module-x\nVersion: 1\nStatus: install ok installed\n\n')
        (image / 'info/core.control').write_text('Package: core\nVersion: 1\n')
        (image / 'info/kernel-module-x.list').write_text('/usr/lib/modules/x.ko\t644\n')
        database = self.upper / f'data/pkg-state/slots/{slot}/opkg'
        (database / 'info').mkdir(parents=True)
        (database / '.baseline-build-id').write_text(build + '\n')
        (database / '.baseline-kernel-magic').write_text(magic + '\n')
        (database / 'status').write_text(
            'Package: core\nVersion: 2-debug\nStatus: install user installed\n\n'
            'Package: kernel-module-x\nVersion: 2\nStatus: install user installed\n\n'
            'Package: plugin\nVersion: 1\nStatus: install user installed\n\n')
        (database / 'info/core.control').write_text('Package: core\nVersion: 2-debug\n')
        (database / 'info/core.postinst').write_text('#!/bin/sh\n')
        (database / 'info/core.list').write_text(
            '/usr/bin/core\t755\n/usr/lib/onekvm/job.service\t644\n/usr/bin/shared\t755\n')
        (database / 'info/kernel-module-x.list').write_text('/usr/lib/modules/x.ko\t644\n')
        (database / 'info/plugin.list').write_text('/usr/bin/plugin\t755\n/usr/bin/shared\t755\n')
        for path in ('usr/lib/onekvm/job.service', 'usr/bin/plugin', 'usr/bin/shared'):
            file = self.upper / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text('installed')
        return database

    def test_same_build_reinstallation_returns_database_to_image(self):
        database = self.add_database('A')
        self.marker.write_text('r53\n')
        self.pending.write_text('r53\n')
        self.run_helper()
        self.assert_refreshed()
        self.assertEqual((database / 'status').read_text(),
                         'Package: core\nVersion: 1\nStatus: install ok installed\n\n'
                         'Package: kernel-module-x\nVersion: 2\nStatus: install user installed\n\n'
                         'Package: plugin\nVersion: 1\nStatus: install user installed\n\n')
        self.assertEqual((database / 'info/core.list').read_text(), self.list.read_text())
        self.assertEqual((database / 'info/core.control').read_text(), 'Package: core\nVersion: 1\n')
        self.assertFalse((database / 'info/core.postinst').exists())
        self.assertFalse((database / 'status.onekvm-refresh').exists())
        # Only the retired version listed this file; the plugin still claims shared.
        self.assertFalse((self.upper / 'usr/lib/onekvm/job.service').exists())
        self.assertEqual((self.upper / 'usr/bin/plugin').read_text(), 'installed')
        self.assertEqual((self.upper / 'usr/bin/shared').read_text(), 'installed')

    def test_missing_image_entry_is_restored(self):
        database = self.add_database('A')
        (database / 'status').write_text('Package: plugin\nVersion: 1\n\n')
        self.marker.write_text('r37\n')
        self.run_helper()
        self.assertEqual((database / 'status').read_text(),
                         'Package: plugin\nVersion: 1\n\n'
                         'Package: core\nVersion: 1\nStatus: install ok installed\n\n')

    def test_database_of_another_image_waits_for_that_image(self):
        database = self.add_database('A')
        other = self.add_database('B', build='r37')
        before = (other / 'status').read_text()
        self.marker.write_text('r37\n')
        self.run_helper()
        self.assertEqual((other / 'status').read_text(), before)
        self.assertEqual((other / 'info/core.control').read_text(), 'Package: core\nVersion: 2-debug\n')
        self.assertIn('Version: 1\n', (database / 'status').read_text())
        # The other slot still lists the file, so it stays in the shared upper.
        self.assertEqual((self.upper / 'usr/lib/onekvm/job.service').read_text(), 'installed')

    def test_kernel_change_with_same_build_waits_for_database_reset(self):
        database = self.add_database('A', magic='sha256:old')
        before = (database / 'status').read_text()
        self.kernel_marker.write_text('sha256:old\n')
        self.marker.write_text('r53\n')
        self.run_helper()
        self.assertEqual((database / 'status').read_text(), before)

    def test_unchanged_image_leaves_database(self):
        database = self.add_database('A')
        before = (database / 'status').read_text()
        self.marker.write_text('r53\n')
        self.run_helper()
        self.assertEqual((database / 'status').read_text(), before)
        self.assertEqual((self.upper / 'usr/lib/onekvm/job.service').read_text(), 'installed')

    def test_matching_database_is_not_rewritten(self):
        database = self.add_database('A')
        (database / 'status').write_text(
            (self.ro / 'usr/share/onekvm/opkg-baseline/status').read_text())
        os.utime(database / 'status', (1, 1))
        self.marker.write_text('r37\n')
        self.run_helper()
        self.assertEqual((database / 'status').stat().st_mtime, 1)
        self.assertFalse((database / 'status.onekvm-refresh').exists())
        self.assertEqual((self.upper / 'usr/lib/onekvm/job.service').read_text(), 'installed')

    def test_excluded_image_paths_keep_their_upper_payloads(self):
        for path in ('usr/local/custom', 'usr/lib/modules/optional.ko'):
            lower = self.ro / path
            lower.parent.mkdir(parents=True, exist_ok=True)
            lower.write_text('different image payload')
            with self.list.open('a') as listing:
                listing.write('/' + path + '\t644\n')
        self.run_helper()
        self.assert_refreshed()


class EtcPackageCopyTests(OverlayCase):
    """Package copies under /etc that a new image retires or keeps."""

    def setUp(self):
        super().setUp()
        now = int(time.time())
        self.before, self.after = now - 3600, now + 3600
        image = self.ro / 'usr/share/onekvm/opkg-baseline'
        (image / 'status').write_text(''.join(
            f'Package: {name}\nVersion: 2\nStatus: install ok installed\nInstalled-Time: 1520598896\n\n'
            for name in ('core', 'tuning', 'edited', 'conf', 'ssh')))
        (image / 'info/tuning.list').write_text(
            '/usr/lib/tuning/helper\t0100755\n'
            '/etc/systemd/system/same.conf\t0100644\n'
            '/etc/systemd/system/changed.conf\t0100644\n'
            '/etc/systemd/system/chmod.conf\t0100644\n'
            '/etc/systemd/system/shipped.wants/u.service\t0120777\t/usr/lib/systemd/system/u.service\n')
        for path, text in (('same.conf', 'image'), ('changed.conf', 'image'), ('chmod.conf', 'image')):
            self.write(self.ro, 'etc/systemd/system/' + path, text)
        self.database = self.upper / 'data/pkg-state/slots/A/opkg'
        (self.database / 'info').mkdir(parents=True)
        (self.database / '.baseline-build-id').write_text('r37\n')
        (self.database / '.baseline-kernel-magic').write_text('sha256:new\n')
        self.marker.write_text('r37\n')

    def write(self, tree, path, text='package'):
        file = tree / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        return file

    def link(self, path, target):
        file = self.upper / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.symlink_to(target)
        return file

    def whiteout(self, path):
        file = self.upper / path
        file.parent.mkdir(parents=True, exist_ok=True)
        os.mknod(file, 0o600 | 0o020000, os.makedev(0, 0))
        return file

    def package(self, name, installed, lines, conffiles=(), scripts=None):
        status = self.database / 'status'
        entry = f'Package: {name}\nVersion: 1-debug\nStatus: install user installed\n'
        if conffiles:
            entry += 'Conffiles:\n' + ''.join(f' {path} {digest}\n' for path, digest in conffiles)
        entry += f'Installed-Time: {installed}\n\n'
        status.write_text((status.read_text() if status.exists() else '') + entry)
        (self.database / f'info/{name}.list').write_text(''.join(line + '\n' for line in lines))
        for suffix, text in (scripts or {}).items():
            (self.database / f'info/{name}.{suffix}').write_text(text)

    def gone(self, path):
        return not os.path.lexists(self.upper / path)

    def test_unmodified_package_files_and_links_are_retired(self):
        self.write(self.upper, 'etc/systemd/system/mmf.service')
        self.link('etc/systemd/system/local-fs.target.wants/mmf.service', '/etc/systemd/system/mmf.service')
        self.link('etc/systemd/system/retarget.service', '/usr/lib/systemd/system/user-choice.service')
        self.link('etc/systemd/system/masked.service', '/dev/null')
        self.package('tuning', self.after, [
            '/etc/systemd/system/mmf.service\t0100644',
            '/etc/systemd/system/local-fs.target.wants/mmf.service\t0120777\t/etc/systemd/system/mmf.service',
            '/etc/systemd/system/retarget.service\t0120777\t/usr/lib/systemd/system/x.service',
            '/etc/systemd/system/masked.service\t0120777\t/dev/null',
            '/etc/systemd/system\t040755'])
        proc = self.run_helper()
        self.assert_refreshed()
        self.assertTrue(self.gone('etc/systemd/system/mmf.service'))
        self.assertTrue(self.gone('etc/systemd/system/local-fs.target.wants/mmf.service'))
        self.assertTrue(self.gone('etc/systemd/system/masked.service'))
        # A link the package shipped elsewhere was pointed somewhere else.
        self.assertEqual(os.readlink(self.upper / 'etc/systemd/system/retarget.service'),
                         '/usr/lib/systemd/system/user-choice.service')
        self.assertIn('retired package copy /etc/systemd/system/mmf.service', proc.stdout)

    def test_files_changed_after_the_install_stay(self):
        self.write(self.upper, 'etc/edited.conf', 'user')
        self.package('edited', self.before, ['/etc/edited.conf\t0100644'])
        self.run_helper()
        self.assertEqual((self.upper / 'etc/edited.conf').read_text(), 'user')

    def test_conffiles_are_judged_by_their_recorded_md5(self):
        self.write(self.upper, 'etc/pristine.conf', 'default')
        self.write(self.upper, 'etc/custom.conf', 'user')
        digest = hashlib.md5(b'default').hexdigest()
        # Installed after both were written: opkg keeps a changed conffile.
        self.package('conf', self.after, ['/etc/pristine.conf\t0100644', '/etc/custom.conf\t0100644'],
                     conffiles=[('/etc/pristine.conf', digest), ('/etc/custom.conf', digest)])
        self.run_helper()
        self.assertTrue(self.gone('etc/pristine.conf'))
        self.assertEqual((self.upper / 'etc/custom.conf').read_text(), 'user')

    def test_maintainer_script_whiteouts_and_links_are_retired(self):
        alias = self.whiteout('etc/systemd/system/alias.service')
        self.whiteout('etc/systemd/system/user-removed.service')
        self.link('etc/systemd/system/sysinit.target.wants/resolved.service',
                  '/usr/lib/systemd/system/resolved.service')
        self.link('etc/systemd/system/multi-user.target.wants/enabled.service',
                  '/usr/lib/systemd/system/enabled.service')
        self.link('etc/systemd/system/hidden.service', '/dev/null')
        self.package('tuning', self.before + 3300, ['/etc/systemd/system/same.conf\t0100644'], scripts={
            'postinst': 'rm -f $D/etc/systemd/system/alias.service\n'
                        'rm -f ${D}/etc/systemd/system/hidden.service >/dev/null\n'
                        'ln -snf /usr/lib/systemd/system/resolved.service \\\n'
                        '    $D/etc/systemd/system/sysinit.target.wants/resolved.service\n'
                        'systemctl $OPTS enable enabled.service\n'})
        self.package('edited', self.before, ['/etc/edited.conf\t0100644'], scripts={
            'postinst': 'rm -f "$D/etc/systemd/system/user-removed.service"\n'})
        self.assertTrue(alias.exists() or os.path.lexists(alias))
        self.run_helper()
        self.assertTrue(self.gone('etc/systemd/system/alias.service'))
        self.assertTrue(self.gone('etc/systemd/system/sysinit.target.wants/resolved.service'))
        # Removed long after that package's install: the user's.
        self.assertTrue(os.path.lexists(self.upper / 'etc/systemd/system/user-removed.service'))
        # systemctl enable and masks name no path: they stay.
        self.assertTrue((self.upper / 'etc/systemd/system/multi-user.target.wants/enabled.service').is_symlink())
        self.assertEqual(os.readlink(self.upper / 'etc/systemd/system/hidden.service'), '/dev/null')

    def test_script_paths_changed_after_the_last_package_run_stay(self):
        self.package('tuning', int(time.time()), ['/etc/systemd/system/same.conf\t0100644'], scripts={
            'postinst': 'rm -f $D/etc/systemd/system/alias.service\n'
                        'ln -snf /usr/lib/systemd/system/resolved.service \\\n'
                        '    $D/etc/systemd/system/sysinit.target.wants/resolved.service\n'})
        # ctime keeps whole seconds: make the changes land after the status.
        time.sleep(1.1)
        self.whiteout('etc/systemd/system/alias.service')
        self.link('etc/systemd/system/sysinit.target.wants/resolved.service',
                  '/usr/lib/systemd/system/resolved.service')
        self.run_helper()
        self.assertTrue(os.path.lexists(self.upper / 'etc/systemd/system/alias.service'))
        self.assertTrue((self.upper / 'etc/systemd/system/sysinit.target.wants/resolved.service').is_symlink())

    def test_copies_identical_to_this_image_are_retired(self):
        self.write(self.upper, 'etc/systemd/system/same.conf', 'image')
        self.write(self.upper, 'etc/systemd/system/changed.conf', 'user')
        chmod = self.write(self.upper, 'etc/systemd/system/chmod.conf', 'image')
        chmod.chmod(0o600)
        self.link('etc/systemd/system/shipped.wants/u.service', '/usr/lib/systemd/system/u.service')
        self.run_helper()
        self.assertTrue(self.gone('etc/systemd/system/same.conf'))
        self.assertTrue(self.gone('etc/systemd/system/shipped.wants/u.service'))
        self.assertEqual((self.upper / 'etc/systemd/system/changed.conf').read_text(), 'user')
        self.assertTrue(chmod.exists())

    def test_paths_of_packages_outside_the_image_stay(self):
        self.write(self.upper, 'etc/plugin.conf')
        self.write(self.upper, 'etc/shared.conf')
        self.package('plugin', self.after, ['/etc/plugin.conf\t0100644', '/etc/shared.conf\t0100644'])
        self.package('tuning', self.after, ['/etc/shared.conf\t0100644'])
        self.run_helper()
        self.assertTrue((self.upper / 'etc/plugin.conf').exists())
        self.assertTrue((self.upper / 'etc/shared.conf').exists())

    def test_settings_without_package_records_stay(self):
        self.write(self.upper, 'etc/hostname', 'kvm')
        self.link('etc/systemd/system/sockets.target.wants/dropbear.socket',
                  '/usr/lib/systemd/system/dropbear.socket')
        self.package('ssh', self.after, ['/usr/lib/systemd/system/dropbear.socket\t0100644'],
                     scripts={'prerm': 'systemctl disable dropbear.socket\n'})
        self.run_helper()
        self.assertEqual((self.upper / 'etc/hostname').read_text(), 'kvm')
        self.assertTrue((self.upper / 'etc/systemd/system/sockets.target.wants/dropbear.socket').is_symlink())

    def test_unchanged_image_keeps_etc_copies(self):
        self.write(self.upper, 'etc/systemd/system/mmf.service')
        self.package('tuning', self.after, ['/etc/systemd/system/mmf.service\t0100644'])
        self.marker.write_text('r53\n')
        self.run_helper()
        self.assertTrue((self.upper / 'etc/systemd/system/mmf.service').exists())

    def test_same_build_refresh_reads_records_before_returning_them(self):
        self.write(self.upper, 'etc/systemd/system/mmf.service')
        (self.database / '.baseline-build-id').write_text('r53\n')
        self.package('tuning', self.after, ['/etc/systemd/system/mmf.service\t0100644'])
        self.marker.write_text('r53\n')
        self.pending.write_text('r53\n')
        self.run_helper()
        self.assertTrue(self.gone('etc/systemd/system/mmf.service'))
        self.assertIn('Package: tuning\nVersion: 2\n', (self.database / 'status').read_text())

    def test_unusual_slot_names_are_not_read(self):
        other = self.upper / 'data/pkg-state/slots/a b/opkg'
        (other / 'info').mkdir(parents=True)
        (other / 'status').write_text(f'Package: tuning\nInstalled-Time: {self.after}\n\n')
        (other / 'info/tuning.list').write_text('/etc/odd.conf\t0100644\n')
        self.write(self.upper, 'etc/odd.conf')
        self.run_helper()
        self.assertTrue((self.upper / 'etc/odd.conf').exists())

    def test_unreadable_records_keep_etc_and_finish_the_refresh(self):
        self.write(self.upper, 'etc/systemd/system/mmf.service')
        self.package('tuning', self.after, ['/etc/systemd/system/mmf.service\t0100644'])
        # Make the record file unreadable so even standalone BusyBox awk fails
        # (Ubuntu's busybox sh runs its built-in awk without consulting PATH).
        unreadable = self.database / 'info/tuning.list'
        unreadable.chmod(0o000)
        self.addCleanup(lambda: unreadable.exists() and unreadable.chmod(0o644))
        # Also stub awk for root runs where chmod 000 remains readable.
        real = shutil.which('awk', path=self.path().split(':', 1)[1])
        (self.bin / 'awk').write_text('#!/bin/sh\n[ -z "$IMAGE_STATUS" ] || exit 2\nexec %s "$@"\n' % real)
        (self.bin / 'awk').chmod(0o755)
        proc = self.run_script()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assert_refreshed()
        self.assertTrue((self.upper / 'etc/systemd/system/mmf.service').exists())
        self.assertIn('kept /etc package copies', proc.stderr)


BUSYBOX = os.environ.get('ONEKVM_TEST_BUSYBOX') or shutil.which('busybox')
APPLETS = ('awk', 'cat', 'cmp', 'cp', 'find', 'grep', 'md5sum', 'mkdir', 'mv', 'readlink', 'rm',
           'rmdir', 'stat')


def busybox_variant(base):
    """Run a test class under BusyBox sh and applets, as in the initramfs.

    ONEKVM_TEST_BUSYBOX may name the target build's BusyBox, with a loader."""

    @unittest.skipUnless(BUSYBOX, 'busybox not found')
    class Variant(base):
        def setUp(self):
            super().setUp()
            command = shlex.split(BUSYBOX)
            self.shell = command + ['sh']
            self.applets = self.base / 'applets'
            self.applets.mkdir()
            for applet in APPLETS:
                tool = self.applets / applet
                tool.write_text('#!/bin/sh\nexec %s %s "$@"\n' % (shlex.join(command), applet))
                tool.chmod(0o755)

        def path(self):
            return str(self.bin) + ':' + str(self.applets) + ':' + os.environ['PATH']

    Variant.__name__ = Variant.__qualname__ = base.__name__ + 'BusyBox'
    return Variant


ImageOverlayBusyBoxTests = busybox_variant(ImageOverlayTests)
EtcPackageCopyBusyBoxTests = busybox_variant(EtcPackageCopyTests)
