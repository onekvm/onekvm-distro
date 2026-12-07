# Build Rust recipes with the official Rust release instead of compiling the
# compiler and the standard library, unless ONEKVM_RUST_TOOLCHAIN = "source".
# onekvm.conf then selects onekvm-rust-bin-native as rust-native and
# cargo-native. Target recipes use the matching built-in
# Rust target, for example aarch64-unknown-linux-musl instead of OE's
# aarch64-oe-linux-musl, and its official standard library (onekvm-rust-std)
# instead of libstd-rs.
#
# Programs still link the system musl and libgcc_s dynamically, as with OE's
# targets. The official ARMv7 library is generic ARM code; the recipe's own
# code keeps the tune's NEON and Thumb-2 instructions.
#
# libstd-rs is still compiled for a tune without an official library, and for
# a recipe that sets ONEKVM_RUST_NEEDS_PROFILER = "1" (instrumented PGO) when
# the official library lacks profiler_builtins.
#
# Inherited globally; the anonymous function runs after the recipe is parsed.

# Keep in sync with the checksums in onekvm-rust-std.
ONEKVM_RUST_STD_TARGETS = "aarch64-unknown-linux-musl armv7-unknown-linux-musleabi armv7-unknown-linux-musleabihf riscv64gc-unknown-linux-musl x86_64-unknown-linux-musl"
ONEKVM_RUST_STD_PROFILER_TARGETS = "aarch64-unknown-linux-musl x86_64-unknown-linux-musl"
ONEKVM_RUST_NEEDS_PROFILER ??= "0"
ONEKVM_RUST_STD_TARGET ??= ""
# Some cargo recipes also name libstd-rs directly in DEPENDS.
DEPENDS:remove:class-target = "${@'libstd-rs' if d.getVar('RUSTLIB_DEP') == 'onekvm-rust-std' else ''}"

def onekvm_rust_official_target(d):
    oe_target = rust_base_triple(d, 'HOST')
    arch = oe.rust.arch_to_rust_arch(d.getVar('HOST_ARCH'))
    if d.getVar('HOST_ARCH') == d.getVar('TARGET_ARCH') and target_is_armv7(d):
        arch = 'armv7'
    vendor = d.getVar('HOST_VENDOR') or '-unknown'
    if not oe_target.startswith(arch + vendor + '-'):
        return None
    system = oe_target[len(arch + vendor) + 1:]
    features = set(llvm_features(d).split(','))
    if arch == 'riscv64':
        if not {'+m', '+a', '+f', '+d', '+c'} <= features or d.getVar('TUNE_RISCV_ABI') not in (None, 'lp64d'):
            return None
        arch = 'riscv64gc'
    target = arch + '-unknown-' + system
    if target not in d.getVar('ONEKVM_RUST_STD_TARGETS').split():
        return None
    return target

python () {
    if (d.getVar('ONEKVM_RUST_TOOLCHAIN') != 'prebuilt'
            or not bb.data.inherits_class('rust-common', d)
            or d.getVar('CLASSOVERRIDE') != 'class-target'):
        return
    target = onekvm_rust_official_target(d)
    if not target:
        return
    d.setVar('RUST_HOST_SYS', target)
    d.setVar('RUST_TARGET_SYS', target)
    d.setVar('ONEKVM_RUST_STD_TARGET', target)

    # The official musl targets link statically by default.
    flags = ['-crt-static']
    if target.startswith('armv7-'):
        features = llvm_features(d).split(',')
        flags += [f for f in ('+neon', '+thumb-mode', '+vfp4') if f in features]
    d.appendVar('RUSTFLAGS', ' -Ctarget-feature=' + ','.join(flags))

    needs_profiler = d.getVar('ONEKVM_RUST_NEEDS_PROFILER') == '1'
    if needs_profiler and target not in d.getVar('ONEKVM_RUST_STD_PROFILER_TARGETS').split():
        return
    if d.getVar('RUSTLIB_DEP') == 'libstd-rs':
        d.setVar('RUSTLIB_DEP', 'onekvm-rust-std')
}
