import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / 'core-release-record.py'


def write_build(root, machine, executable, features='firewall-needed'):
    """Write a private Core build archive for one machine."""
    name = f'onekvm-core-0.2.0-g0123456789ab-{machine}-standard'
    manifest = {
        'schema': 1, 'name': name, 'version': '0.2.0-g0123456789ab',
        'machine': machine, 'edition': 'standard',
        'target': 'aarch64-unknown-linux-musl', 'tune_features': 'aarch64 crc cortexa53',
        'core_revision': '0123456789abcdef0123456789abcdef01234567',
        'executables': {'onekvm-server': hashlib.sha256(executable).hexdigest()},
    }
    build = root / machine
    build.mkdir()
    src = build / (name + '.tar.xz')
    with tarfile.open(src, 'w:xz') as archive:
        for path, payload in {
            'manifest.json': json.dumps(manifest).encode(),
            'features': features.encode() + b'\n',
            'THIRD-PARTY-NOTICES.txt': b'Core for one machine (standard edition)\nLicense text.\n',
            'bin/onekvm-server': executable,
        }.items():
            member = tarfile.TarInfo(f'{name}/{path}')
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
    src.with_suffix('.xz.sha256').write_text(hashlib.sha256(src.read_bytes()).hexdigest())
    return build, name


class CoreReleaseTests(unittest.TestCase):
    def test_machines_of_one_platform_share_the_first_archive(self):
        timestamp = '20261203T120000Z'
        tag = 'onekvm-0.2.0-preview-' + timestamp
        asset = 'onekvm-core-0.2.0-aarch64-cortexa53-musl.tar.xz'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / 'downloads'
            cache.mkdir()
            inc = root / 'record.inc'
            inc.write_text('# Core releases\n')
            builds = [write_build(root, 'onekvm-nanokvm-pro', b'layout one'),
                      write_build(root, 'onekvm-nanokvm-go', b'layout two')]
            for build, name in builds:
                subprocess.run([sys.executable, str(SCRIPT), str(build), name, str(inc), timestamp,
                                '--downloads', str(cache)], check=True, capture_output=True)
            first = (builds[0][0] / tag / asset).read_bytes()
            self.assertEqual((builds[1][0] / tag / asset).read_bytes(), first)
            self.assertEqual((cache / asset.replace('.tar.xz', f'-{tag}.tar.xz')).read_bytes(), first)
            checksum = hashlib.sha256(first).hexdigest()
            for _, name in builds:
                self.assertIn(f'ONEKVM_CORE_BIN_SHA256[{name}] = "{checksum}"', inc.read_text())

            build, name = write_build(root, 'onekvm-other', b'layout three', features='other')
            result = subprocess.run([sys.executable, str(SCRIPT), str(build), name, str(inc), timestamp,
                                     '--downloads', str(cache)], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('different Core build', result.stderr)
            self.assertNotIn(name, inc.read_text())

    def test_published_archive_uses_architecture_in_all_metadata(self):
        name = 'onekvm-core-0.2.0-g0123456789ab-onekvm-nanokvm-pro-standard'
        asset = 'onekvm-core-0.2.0-aarch64-cortexa53-musl'
        timestamp = '20261203T120000Z'
        tag = 'onekvm-0.2.0-preview-' + timestamp
        manifest = {
            'schema': 1, 'name': name, 'version': '0.2.0-g0123456789ab',
            'machine': 'onekvm-nanokvm-pro', 'edition': 'standard',
            'target': 'aarch64-unknown-linux-musl', 'tune_features': 'aarch64 crc cortexa53',
            'core_revision': '0123456789abcdef0123456789abcdef01234567',
        }
        executable = b'example Core executable'
        notices = b'\nThird-party license text.\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            src = root / (name + '.tar.xz')
            cache = root / 'downloads'
            cache.mkdir()
            inc = root / 'record.inc'
            inc.write_text('# Core releases\n')
            with tarfile.open(src, 'w:xz') as archive:
                for path, payload in {
                    'manifest.json': json.dumps(manifest).encode(),
                    'THIRD-PARTY-NOTICES.txt': b'Core for one machine (standard edition)\n' + notices,
                    'bin/onekvm-server': executable,
                }.items():
                    member = tarfile.TarInfo(f'{name}/{path}')
                    member.size = len(payload)
                    if path.startswith('bin/'):
                        member.mode = 0o755
                    archive.addfile(member, io.BytesIO(payload))
            original = src.read_bytes()
            src.with_suffix('.xz.sha256').write_text(hashlib.sha256(original).hexdigest())

            cmd = [sys.executable, str(SCRIPT), str(root), name, str(inc), timestamp,
                   '--downloads', str(cache)]
            subprocess.run(cmd, check=True, capture_output=True)
            published = root / tag / f'{asset}.tar.xz'
            public_bytes = published.read_bytes()
            subprocess.run(cmd, check=True, capture_output=True)
            self.assertEqual(published.read_bytes(), public_bytes)
            self.assertEqual(src.read_bytes(), original)
            self.assertEqual((cache / f'{asset}-{tag}.tar.xz').read_bytes(), public_bytes)
            checksum = hashlib.sha256(public_bytes).hexdigest()
            self.assertIn(f'ONEKVM_CORE_BIN_SHA256[{name}] = "{checksum}"', inc.read_text())
            self.assertIn(f'ONEKVM_CORE_BIN_PREVIEW_ROOT[{name}] = "{asset}"', inc.read_text())

            with tarfile.open(published, 'r:xz') as archive:
                self.assertTrue(all(path.startswith(asset + '/') for path in archive.getnames()))
                public_manifest = json.load(archive.extractfile(f'{asset}/manifest.json'))
                self.assertEqual(public_manifest['name'], asset)
                self.assertEqual(public_manifest['core_revision'], manifest['core_revision'])
                self.assertNotIn('machine', public_manifest)
                self.assertNotIn('edition', public_manifest)
                self.assertEqual(archive.extractfile(f'{asset}/bin/onekvm-server').read(), executable)
                self.assertEqual(archive.getmember(f'{asset}/bin/onekvm-server').mode, 0o755)
                notice = archive.extractfile(f'{asset}/THIRD-PARTY-NOTICES.txt').read()
                self.assertIn(b'aarch64-cortexa53-musl', notice.splitlines()[0])
                self.assertEqual(notice.split(b'\n', 1)[1], notices)


if __name__ == '__main__':
    unittest.main()
