# Global Cargo policy. Keep recipe-specific Cargo configuration isolated; only
# sccache's content-addressed objects are shared between recipes and machines.
# Never change profiles, RUSTFLAGS, LTO, or incremental compilation settings.
ONEKVM_RUST_CACHE ?= "1"
ONEKVM_RUST_CACHE_DIR ?= "${@os.path.join(os.path.dirname(d.getVar('SSTATE_DIR')), 'sccache')}"
ONEKVM_RUST_CACHE_SIZE ?= "200G"

# Storage policy and server addresses do not change compiler output. Tuning
# them must not invalidate every Rust task's signature.
BB_BASEHASH_IGNORE_VARS:append = " ONEKVM_RUST_CACHE_DIR ONEKVM_RUST_CACHE_SIZE SCCACHE_DIR SCCACHE_CACHE_SIZE SCCACHE_SERVER_UDS SCCACHE_IDLE_TIMEOUT"

python () {
    # cargo_common also builds the compiler/bootstrap. cargo-native itself
    # inherits cargo but bootstraps from a snapshot, so must also be excluded.
    # sccache's own recipe explicitly opts out.
    # cargo_common also covers Cargo invoked by another build system (librsvg,
    # for example), not just recipes using cargo_do_compile directly.
    if not bb.data.inherits_class('cargo_common', d):
        return
    if d.getVar('PN') == 'cargo-native' or d.getVar('BPN') == 'rust':
        return
    if not bb.utils.to_boolean(d.getVar('ONEKVM_RUST_CACHE')):
        return

    # BitBake's crate fetcher always unpacks to UNPACKDIR/cargo_home/bitbake,
    # independently of CARGO_HOME. Leave vendored recipes at that location.
    if d.getVar('CARGO_DISABLE_BITBAKE_VENDORING') == '1':
        d.setVar('CARGO_HOME', '${WORKDIR}/cargo-home')
    d.appendVarFlag('do_configure', 'prefuncs', ' onekvm_cargo_cache_save')
    d.appendVarFlag('do_configure', 'postfuncs', ' onekvm_cargo_cache_restore')

    if d.getVar('RUSTC_WRAPPER'):
        bb.warn('%s: existing RUSTC_WRAPPER; skipping sccache' % d.getVar('PN'))
        return
    d.appendVar('DEPENDS', ' sccache-native')
    for name, value in {
        'RUSTC_WRAPPER': '${STAGING_BINDIR_NATIVE}/sccache',
        'SCCACHE_DIR': '${ONEKVM_RUST_CACHE_DIR}',
        'SCCACHE_CACHE_SIZE': '${ONEKVM_RUST_CACHE_SIZE}',
        # A short filesystem socket works across BitBake task network
        # namespaces. Per-recipe servers do not share another task's lifetime.
        'SCCACHE_SERVER_UDS': '${TMPDIR}/sccache/${PN}.sock',
        # Instrumented Rust/LTO may bypass caching and exceed the idle timeout.
        # This task owns the server and stops it explicitly in its postfunc.
        'SCCACHE_IDLE_TIMEOUT': '0',
    }.items():
        d.setVar(name, value)
        d.setVarFlag(name, 'export', '1')
    d.appendVarFlag('do_compile', 'prefuncs', ' onekvm_sccache_inputs onekvm_sccache_start')
    d.appendVarFlag('do_compile', 'postfuncs', ' onekvm_sccache_finish')
}

python onekvm_sccache_inputs () {
    import hashlib
    from pathlib import Path

    # OE resolves named custom targets through RUST_TARGET_PATH. sccache only
    # hashes a target JSON when --target explicitly names its path; it otherwise
    # treats the name as a built-in target. Salt Cargo's environment with the
    # actual specifications, without rewriting any rustc arguments. sccache
    # includes CARGO_* variables in Rust cache keys.
    digest = hashlib.sha256()
    for directory in (d.getVar('RUST_TARGET_PATH') or '').split(os.pathsep):
        if not directory:
            continue
        for path in sorted(Path(directory).glob('*.json')):
            digest.update(path.name.encode() + b'\0')
            digest.update(path.read_bytes() + b'\0')

    # OE can rebuild libstd independently of rustc. Neither Cargo nor sccache
    # may assume that the compiler's standard libraries are immutable here.
    libraries = []
    if d.getVar('STAGING_DIR_HOST') and d.getVar('rustlibdir'):
        libraries.append(Path(d.getVar('STAGING_DIR_HOST')) / d.getVar('rustlibdir').lstrip('/'))
    if d.getVar('STAGING_LIBDIR_NATIVE') and d.getVar('RUST_BUILD_SYS'):
        libraries.append(Path(d.getVar('STAGING_LIBDIR_NATIVE')) / 'rustlib' / d.getVar('RUST_BUILD_SYS') / 'lib')
    for index, directory in enumerate(libraries):
        for path in sorted(directory.glob('*')):
            if path.suffix not in ('.rlib', '.rmeta', '.so') or not path.is_file():
                continue
            digest.update(('%d/%s\0' % (index, path.name)).encode())
            with path.open('rb') as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b''):
                    digest.update(chunk)

    fingerprint = digest.hexdigest()
    if d.getVar('B'):
        import shutil
        marker = Path(d.getVar('B')) / '.onekvm-rust-cache-inputs'
        if marker.exists() and marker.read_text() != fingerprint:
            bb.note('Rust target or standard libraries changed; invalidating Cargo artifacts')
            shutil.rmtree(marker.parent / 'target', ignore_errors=True)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(fingerprint)
    d.setVar('CARGO_ONEKVM_RUST_TARGET_HASH', fingerprint)
    d.setVarFlag('CARGO_ONEKVM_RUST_TARGET_HASH', 'export', '1')
}

onekvm_cargo_cache_save () {
    if [ "${B}" != "${S}" ]; then
        if [ -d "${B}/target.keep" ]; then
            # A failed configure can leave the saved target behind. Preserve it
            # on retry, even if configure created an empty replacement target.
            rm -rf "${B}/target"
        elif [ -d "${B}/target" ]; then
            mv "${B}/target" "${B}/target.keep"
        fi
    fi
}

onekvm_cargo_cache_restore () {
    if [ "${B}" != "${S}" ] && [ -d "${B}/target.keep" ]; then
        rm -rf "${B}/target"
        mv "${B}/target.keep" "${B}/target"
    fi
}

onekvm_sccache_start () {
    install -d "${TMPDIR}/sccache" "${SCCACHE_DIR}"
    rm -f "${T}/sccache-stats.json"
    # Recover a server left by a failed task. Same-recipe compile tasks are
    # serialized by BitBake; other recipes and machines use different sockets.
    "${RUSTC_WRAPPER}" --stop-server >/dev/null 2>&1 || true
    "${RUSTC_WRAPPER}" --start-server
}

onekvm_sccache_finish () {
    if ! "${RUSTC_WRAPPER}" --show-stats --stats-format json > "${T}/sccache-stats.json"; then
        rm -f "${T}/sccache-stats.json"
        bbwarn "Compiler completed; sccache statistics are unavailable"
    fi
    "${RUSTC_WRAPPER}" --show-stats || true
    # An already-exited optional cache must not invalidate a successful compile.
    "${RUSTC_WRAPPER}" --stop-server >/dev/null 2>&1 || true
}
