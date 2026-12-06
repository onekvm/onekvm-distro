SUMMARY = "Shared compiler cache for OE Rust builds"
HOMEPAGE = "https://github.com/mozilla/sccache"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://LICENSE;md5=3b83ef96387f14655fc854ddc3c6bd57"

SRC_URI = "https://static.crates.io/crates/sccache/sccache-${PV}.crate;downloadfilename=sccache-${PV}.tar.gz"
SRC_URI[sha256sum] = "c1752380e12fac931de0fdc737d56805b8d4fb1124028bfbce44118c63c4565b"
S = "${UNPACKDIR}/sccache-${PV}"

inherit cargo cargo-update-recipe-crates native
require sccache-crates.inc

# Disk caching needs no remote-storage, TLS, or distributed-build features.
CARGO_BUILD_FLAGS += " --no-default-features --bin sccache"
# Building the cache must not depend on the cache (or wrap its rustc).
ONEKVM_RUST_CACHE = "0"

do_install () {
    install -Dm0755 ${B}/target/${CARGO_TARGET_SUBDIR}/sccache ${D}${bindir}/sccache
}
