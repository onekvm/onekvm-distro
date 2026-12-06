"""Exercise PGO artifact compatibility guards without starting BitBake."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import textwrap
import types
import unittest


class CorePgoTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = self.root / 'source'
        (self.source / 'rust').mkdir(parents=True)
        (self.source / 'sdk').mkdir()
        (self.source / 'rust' / 'main.rs').write_text('fn main() {}\n')
        self.profile = self.root / 'training.profdata'
        self.profile.write_bytes(b'profile fixture')
        self.values = {
            'ONEKVM_CORE_PGO_MODE': 'generate',
            'ONEKVM_CORE_PGO_PROFILE': str(self.profile),
            'S': str(self.source), 'B': str(self.root / 'build'),
            'WORKDIR': str(self.root), 'PATH': os.environ['PATH'],
            'RUSTC': 'rustc', 'MACHINE': 'onekvm-nanokvm',
            'RUST_HOST_SYS': 'riscv64-oe-linux-musl',
            'TUNE_FEATURES': 'riscv64', 'ONEKVM_EDITION': 'standard',
            'RUSTFLAGS': '-C opt-level=3 -C profile-generate=/run/onekvm-pgo',
            'CARGO_BUILD_FLAGS': '--release --features openssl-srtp',
        }
        bb = types.SimpleNamespace(
            fatal=lambda message: self.fail_build(message),
            process=types.SimpleNamespace(run=lambda *args, **kwargs: ('rustc test\nLLVM test', '')),
        )
        path = Path(__file__).resolve().parents[2] / 'meta-onekvm/classes/onekvm-core-pgo.bbclass'
        body = re.search(r'python onekvm_core_pgo_prepare\(\) \{\n(.*?)\n\}', path.read_text(), re.S).group(1)
        namespace = {'os': os, 'bb': bb, 'd': types.SimpleNamespace(getVar=self.values.get)}
        exec('def prepare():\n' + textwrap.indent(textwrap.dedent(body), '    '), namespace)
        self.prepare = namespace['prepare']
        self.identity = self.root / 'build' / 'onekvm-core-pgo-identity.json'

    @staticmethod
    def fail_build(message):
        raise ValueError(message)

    def train(self):
        self.prepare()
        manifest = json.loads(self.identity.read_text())
        manifest['profile_sha256'] = hashlib.sha256(self.profile.read_bytes()).hexdigest()
        self.profile.with_name(self.profile.name + '.json').write_text(json.dumps(manifest))
        self.values['ONEKVM_CORE_PGO_MODE'] = 'use'
        self.values['RUSTFLAGS'] = '-C opt-level=3 -C profile-use=' + str(self.profile)

    def test_off_does_not_invoke_compiler_or_create_identity(self):
        self.values['ONEKVM_CORE_PGO_MODE'] = 'off'
        self.prepare()
        self.assertFalse(self.identity.exists())

    def test_matching_profile_is_accepted_across_generate_and_use(self):
        self.train()
        self.prepare()

    def test_cargo_uses_rustc_on_path_when_rustc_variable_is_unset(self):
        self.values['RUSTC'] = None
        self.train()
        self.prepare()

    def test_wrong_machine_target_compiler_edition_or_features_are_rejected(self):
        self.train()
        sidecar = self.profile.with_name(self.profile.name + '.json')
        good = json.loads(sidecar.read_text())
        for key in ('machine', 'target', 'compiler', 'edition', 'tune_features', 'cargo_build_flags'):
            with self.subTest(key=key):
                sidecar.write_text(json.dumps(dict(good, **{key: 'wrong'})))
                with self.assertRaisesRegex(ValueError, key):
                    self.prepare()
        sidecar.write_text(json.dumps(good))

    def test_modified_profile_is_rejected(self):
        self.train()
        self.profile.write_bytes(b'wrong counters')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            self.prepare()

    def test_changed_rust_and_native_sources_are_rejected(self):
        self.train()
        for path in (self.source / 'rust/main.rs', self.source / 'sdk/native.h'):
            before = path.read_bytes() if path.exists() else None
            path.write_text('changed source')
            with self.assertRaisesRegex(ValueError, 'source_sha256'):
                self.prepare()
            if before is None:
                path.unlink()
            else:
                path.write_bytes(before)

    def test_different_rust_tuning_is_rejected(self):
        self.train()
        self.values['RUSTFLAGS'] += ' -C target-cpu=other'
        with self.assertRaisesRegex(ValueError, 'rust_flags'):
            self.prepare()


if __name__ == '__main__':
    unittest.main()
