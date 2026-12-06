"""A new Pro bundle must reject the previous geometry before slot writes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[2] / 'meta-sipeed/meta-nanokvm-pro/recipes-core/bundles/files/pro-sd-bundle-hook.sh'
BOOTCHOOSER = Path(__file__).resolve().parents[2] / 'meta-sipeed/meta-nanokvm-pro/recipes-core/rauc/files/onekvm-pro-sd-bootchooser'

class BundleLayoutTests(unittest.TestCase):
    def check(self, missing_library=False, **settings):
        with tempfile.TemporaryDirectory() as work:
            directory = Path(work)
            library = directory / 'storage.sh'
            library.write_text('''onekvm_storage_select() {
    storage_media=${TEST_MEDIA:-pro-sd}
    root_a=/dev/mmcblk2p2; root_b=/dev/mmcblk2p3
    return 0
}
onekvm_storage_validate() { return ${TEST_VALIDATE:-0}; }
cat() {
    case "$1" in
        */mmcblk2p2/size) printf '%s\\n' "${TEST_A:-262144}" ;;
        */mmcblk2p3/size) printf '%s\\n' "${TEST_B:-262144}" ;;
        *) return 1 ;;
    esac
}
''')
            if missing_library:
                library.unlink()
            script = directory / 'hook.sh'
            script.write_text(HOOK.read_text().replace('/usr/lib/onekvm/storage-layout.sh', str(library)))
            return subprocess.run(['sh', str(script), 'install-check'],
                                  env={**os.environ, **settings}, capture_output=True, text=True)

    def test_accepts_both_pro_media_with_128_mib_slots(self):
        for media in ('pro-sd', 'pro-emmc'):
            with self.subTest(media=media):
                self.assertEqual(self.check(TEST_MEDIA=media).returncode, 0)

    def test_rejects_old_or_mixed_geometry(self):
        for sizes in (('1048576', '1048576'), ('262144', '1048576'), ('1048576', '262144'), ('262143', '262144')):
            with self.subTest(sizes=sizes):
                result = self.check(TEST_A=sizes[0], TEST_B=sizes[1])
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('repartition older layouts offline first', result.stderr)

    def test_rejects_missing_storage_library(self):
        result = self.check(missing_library=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('Missing Pro storage layout library', result.stderr)

    def test_rejects_wrong_media_and_invalid_storage(self):
        self.assertNotEqual(self.check(TEST_MEDIA='nanokvm').returncode, 0)
        self.assertNotEqual(self.check(TEST_VALIDATE='1').returncode, 0)


class ProBootchooserTests(unittest.TestCase):
    def test_emmc_activation_updates_fat_script_without_writing_raw_disk(self):
        with tempfile.TemporaryDirectory() as work:
            directory = Path(work)
            boot = directory / 'boot'
            boot.mkdir()
            (boot / 'boot-a.scr').write_bytes(b'SLOT-A-SCRIPT')
            (boot / 'boot-b.scr').write_bytes(b'SLOT-B-SCRIPT')
            (boot / 'boot.scr').write_bytes(b'SLOT-A-SCRIPT')
            (boot / 'state-A').write_text('good\n')
            (boot / 'state-B').write_text('bad\n')
            raw_disk = directory / 'mmcblk0'
            raw_disk.write_bytes(b'')
            os.chmod(raw_disk, 0o444)

            library = directory / 'storage.sh'
            library.write_text(f'''onekvm_storage_select() {{
    storage_media=pro-emmc
    disk={raw_disk}
    return 0
}}
onekvm_storage_validate() {{ return 0; }}
''')
            script = directory / 'bootchooser.sh'
            script.write_text(BOOTCHOOSER.read_text().replace('/usr/lib/onekvm/storage-layout.sh', str(library)))

            result = subprocess.run(
                ['sh', str(script), 'set-primary', 'B'],
                env={**os.environ, 'ONEKVM_BOOT_DIR': str(boot)},
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((boot / 'boot.scr').read_bytes(), b'SLOT-B-SCRIPT')
            self.assertEqual((boot / 'state-B').read_text().strip(), 'good')
            self.assertEqual(raw_disk.read_bytes(), b'')

            primary = subprocess.run(
                ['sh', str(script), 'get-primary'],
                env={**os.environ, 'ONEKVM_BOOT_DIR': str(boot)},
                capture_output=True, text=True,
            )
            self.assertEqual(primary.returncode, 0, primary.stderr)
            self.assertEqual(primary.stdout.strip(), 'B')


if __name__ == '__main__':
    unittest.main()
