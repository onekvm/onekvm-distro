# Official Rust release that builds every Rust recipe instead of OE's
# rust-native and cargo-native, which compile the compiler, Cargo and LLVM from
# source (onekvm.conf selects this recipe as their provider). Keep PV equal to
# OE's Rust: libstd-rs still compiles that version's standard library for
# targets without an official one (onekvm-rust-toolchain.bbclass).
SUMMARY = "Official Rust compiler, Cargo and LLVM tools"
HOMEPAGE = "https://www.rust-lang.org/"
LICENSE = "MIT | Apache-2.0"
LIC_FILES_CHKSUM = "file://${ONEKVM_RUST_DIST}/COPYRIGHT;md5=11a3899825f4376896e438c8c753f8dc"

PROVIDES = "rust-native cargo-native"
# Cargo's HTTP CA bundle (cargo_common's http.cainfo), as with OE's Cargo.
DEPENDS = "ca-certificates-native"

ONEKVM_RUST_HOST = "x86_64-unknown-linux-gnu"
ONEKVM_RUST_DIST = "rustc-${PV}-${ONEKVM_RUST_HOST}"

# Checksums from https://static.rust-lang.org/dist/channel-rust-${PV}.toml
SRC_URI = " \
    https://static.rust-lang.org/dist/rustc-${PV}-${ONEKVM_RUST_HOST}.tar.xz;name=rustc \
    https://static.rust-lang.org/dist/cargo-${PV}-${ONEKVM_RUST_HOST}.tar.xz;name=cargo \
    https://static.rust-lang.org/dist/rust-std-${PV}-${ONEKVM_RUST_HOST}.tar.xz;name=std \
    https://static.rust-lang.org/dist/llvm-tools-${PV}-${ONEKVM_RUST_HOST}.tar.xz;name=llvm-tools \
"
SRC_URI[rustc.sha256sum] = "0a6b16ca476461c6238f48efcb74a7aa08a3983e61adf587f208ba48504d87e1"
SRC_URI[cargo.sha256sum] = "03595624775204f80ff3a67986f69c8918e4cd311877ced635108888013a1e39"
SRC_URI[std.sha256sum] = "74109ee2c19098f1d7122087dd338a8f643203b3ce678c9d58169db733e17a03"
SRC_URI[llvm-tools.sha256sum] = "058274dede890491d156aa9fe7da397e56c88f9b564bc15455f540f420d2ef9e"

S = "${UNPACKDIR}"

inherit native

python () {
    if d.getVar('BUILD_ARCH') != 'x86_64':
        raise bb.parse.SkipRecipe('official Rust is only selected for x86_64 build hosts')
}

do_configure[noexec] = "1"
do_compile[noexec] = "1"

# llvm-tools supplies the llvm-profdata that matches rustc's LLVM for PGO.
do_install () {
    install -d ${D}${prefix}
    for component in \
        rustc-${PV}-${ONEKVM_RUST_HOST}/rustc \
        cargo-${PV}-${ONEKVM_RUST_HOST}/cargo \
        rust-std-${PV}-${ONEKVM_RUST_HOST}/rust-std-${ONEKVM_RUST_HOST} \
        llvm-tools-${PV}-${ONEKVM_RUST_HOST}/llvm-tools-preview; do
        cp -R --no-preserve=ownership ${UNPACKDIR}/$component/. ${D}${prefix}/
        rm -f ${D}${prefix}/manifest.in
    done
}

INHIBIT_SYSROOT_STRIP = "1"
