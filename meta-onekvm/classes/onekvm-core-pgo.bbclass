# Opt-in machine-specific instrumentation PGO. Cargo's O3/fat-LTO/one-CGU
# release profile remains authoritative in all three modes.
ONEKVM_CORE_PGO_MODE ?= "off"
ONEKVM_CORE_PGO_PROFILE ?= ""
# Instrumented builds link profiler_builtins from the standard library.
ONEKVM_RUST_NEEDS_PROFILER = "${@'1' if d.getVar('ONEKVM_CORE_PGO_MODE') == 'generate' else '0'}"

python () {
    mode = d.getVar('ONEKVM_CORE_PGO_MODE')
    if mode not in ('off', 'generate', 'use'):
        bb.fatal('ONEKVM_CORE_PGO_MODE must be off, generate or use')
    if mode == 'generate':
        # cc-rs parses this Rust option even when GCC will not inherit LLVM
        # instrumentation. An explicit path is required by that parser.
        # Training overrides the filename with LLVM_PROFILE_FILE at runtime.
        d.appendVar('RUSTFLAGS', ' -C profile-generate=/run/onekvm-pgo')
    elif mode == 'use':
        profile = d.getVar('ONEKVM_CORE_PGO_PROFILE')
        if not profile or not os.path.isabs(profile) or any(c.isspace() for c in profile):
            bb.fatal('PGO use requires an absolute ONEKVM_CORE_PGO_PROFILE without whitespace')
        for path in (profile, profile + '.json'):
            if not os.path.isfile(path):
                bb.fatal('Missing PGO input: ' + path)
            d.appendVarFlag('do_compile', 'file-checksums', ' ' + path + ':True')
        d.appendVar('RUSTFLAGS', ' -C profile-use=' + profile)
    # The official Rust release ships the llvm-profdata that matches its LLVM.
    if mode != 'off' and d.getVar('ONEKVM_RUST_TOOLCHAIN') == 'source':
        d.appendVar('DEPENDS', ' llvm-native')
}

python onekvm_core_pgo_prepare() {
    if d.getVar('ONEKVM_CORE_PGO_MODE') == 'off':
        return
    import hashlib
    import json
    import pathlib
    import re
    import shlex

    source = pathlib.Path(d.getVar('S'))
    digest = hashlib.sha256()
    for component in ('rust', 'sdk'):
        root = source / component
        for parent, directories, files in os.walk(root):
            directories[:] = sorted(name for name in directories if name not in ('target', '.git', 'node_modules'))
            for name in sorted(files):
                path = pathlib.Path(parent) / name
                if path.suffix not in ('.rs', '.toml', '.lock', '.c', '.h'):
                    continue
                digest.update(str(path.relative_to(source)).encode() + b'\0')
                digest.update(path.read_bytes())
                digest.update(b'\0')
    compiler, _ = bb.process.run(shlex.split(d.getVar('RUSTC') or 'rustc') + ['--version', '--verbose'],
                               env=dict(os.environ, PATH=d.getVar('PATH')))
    flags = re.sub(r'\s*-C\s+profile-(?:generate|use)(?:=\S+)?', '', d.getVar('RUSTFLAGS'))
    for variable in ('B', 'S', 'WORKDIR'):
        flags = flags.replace(d.getVar(variable), '<' + variable + '>')
    identity = {
        'schema': 1,
        'machine': d.getVar('MACHINE'),
        'target': d.getVar('RUST_HOST_SYS'),
        'tune_features': d.getVar('TUNE_FEATURES'),
        'rust_flags': flags.strip(),
        'cargo_build_flags': d.getVar('CARGO_BUILD_FLAGS'),
        'edition': d.getVar('ONEKVM_EDITION'),
        'compiler': compiler.strip(),
        'source_sha256': digest.hexdigest(),
    }
    if d.getVar('ONEKVM_CORE_PGO_MODE') == 'use':
        path = pathlib.Path(d.getVar('ONEKVM_CORE_PGO_PROFILE'))
        manifest = json.loads(path.with_name(path.name + '.json').read_text())
        for key, value in identity.items():
            if manifest.get(key) != value:
                bb.fatal('PGO profile identity mismatch: ' + key)
        if manifest.get('profile_sha256') != hashlib.sha256(path.read_bytes()).hexdigest():
            bb.fatal('PGO profile checksum mismatch')
    output = pathlib.Path(d.getVar('B')) / 'onekvm-core-pgo-identity.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(identity, indent=2) + '\n')
}
do_compile[prefuncs] += "onekvm_core_pgo_prepare"
