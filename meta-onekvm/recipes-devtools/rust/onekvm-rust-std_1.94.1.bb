# Official prebuilt standard library for the built-in Rust target that
# onekvm-rust-toolchain.bbclass selects. Rust recipes depend on it instead of
# compiling libstd-rs. It only provides the sysroot; nothing installs it.
SUMMARY = "Official Rust standard library for the target"
HOMEPAGE = "https://www.rust-lang.org/"
LICENSE = "MIT | Apache-2.0"
LIC_FILES_CHKSUM = "file://COPYRIGHT;md5=11a3899825f4376896e438c8c753f8dc"

# Checksums from https://static.rust-lang.org/dist/channel-rust-${PV}.toml.
# Keep the names in sync with ONEKVM_RUST_STD_TARGETS.
SRC_URI = "https://static.rust-lang.org/dist/rust-std-${PV}-${ONEKVM_RUST_STD_TARGET}.tar.xz;name=${ONEKVM_RUST_STD_TARGET}"
SRC_URI[aarch64-unknown-linux-musl.sha256sum] = "f9192506a2bef2d2b79a1865200c9df3d4da598ba6b72af978fe0dbe8a2dbfac"
SRC_URI[armv7-unknown-linux-musleabi.sha256sum] = "46d13262e587b1dccaba86cb3a746d236c46dae6122a350426a1b6ed8e3e8421"
SRC_URI[armv7-unknown-linux-musleabihf.sha256sum] = "c45faf161e256b8f0d0e38c7049c2de9d18504a6ce46649c4c42997c5d83150c"
SRC_URI[riscv64gc-unknown-linux-musl.sha256sum] = "de9fcd9fc4e710ec74108dc3237a78f24fb4c1c6fdbc3a70682e73589933e5e5"
SRC_URI[x86_64-unknown-linux-musl.sha256sum] = "5a233ab503d58a3fb65bf7ecaa1b82f821f799dfd94a2613215317097ad43547"

S = "${UNPACKDIR}/rust-std-${PV}-${ONEKVM_RUST_STD_TARGET}"

inherit rust-common nopackages

python () {
    if not d.getVar('ONEKVM_RUST_STD_TARGET'):
        raise bb.parse.SkipRecipe('no official Rust standard library for %s' % d.getVar('RUST_HOST_SYS'))
}

do_configure[noexec] = "1"
do_compile[noexec] = "1"

# Programs link the system musl and libgcc_s (-crt-static), so the
# self-contained C runtime and the dynamic libstd are left out.
do_install () {
    install -d ${D}${rustlibdir}
    install -m 0644 \
        ${S}/rust-std-${ONEKVM_RUST_STD_TARGET}/lib/rustlib/${ONEKVM_RUST_STD_TARGET}/lib/*.rlib \
        ${S}/rust-std-${ONEKVM_RUST_STD_TARGET}/lib/rustlib/${ONEKVM_RUST_STD_TARGET}/lib/*.rmeta \
        ${D}${rustlibdir}/
}

INHIBIT_SYSROOT_STRIP = "1"
