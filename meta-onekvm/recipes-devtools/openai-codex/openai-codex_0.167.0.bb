SUMMARY = "OpenAI Codex CLI (optional IPK for NanoKVM)"
HOMEPAGE = "https://github.com/openai/codex"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://LICENSE;md5=a3b5a15be5a5ec6f92aa27af75fae5f2"
# Optional device package. The Codex runtime is intentionally not part of the
# default image; it is installed on devices with enough storage and memory.
COMPATIBLE_MACHINE = "^(onekvm-nanokvm|onekvm-nanokvm-pro|onekvm-nanokvm-go)$"
EXCLUDE_FROM_WORLD = "1"

V8_TARGET = "${@'aarch64-unknown-linux-musl' if d.getVar('TARGET_ARCH') == 'aarch64' else 'riscv64gc-unknown-linux-gnu'}"
V8_NEEDS_SHIM = "${@'0' if d.getVar('TARGET_ARCH') == 'aarch64' else '1'}"
V8_LIB_SHA256 = "${@'419a242557833151cf9dde82c12c8272c3c00015bfe7e340e48164a600d34039' if d.getVar('TARGET_ARCH') == 'aarch64' else '87fb9ce204630e088ba5a405972228820ac53a8cf455fa9462740ce0630fb719'}"
CODEX_PREBUILT = "${@'1' if d.getVar('TARGET_ARCH') == 'aarch64' else '0'}"

SRC_URI = "git://github.com/openai/codex.git;protocol=https;nobranch=1 \
    file://0001-code-mode-runtime-no-v8-sandbox.patch \
    file://0002-codex-core-avoid-if-let-guards.patch \
    file://0003-codex-tui-avoid-if-let-guards.patch \
    file://onekvm-mcp-stdio \
    ${@'file://v8-musl-compat.c' if d.getVar('V8_NEEDS_SHIM') == '1' else ''} \
    https://github.com/denoland/rusty_v8/releases/download/v152.2.0/librusty_v8_release_${V8_TARGET}.a.gz;name=v8lib;unpack=0 \
    https://github.com/denoland/rusty_v8/releases/download/v152.2.0/src_binding_release_${V8_TARGET}.rs;name=v8bind;unpack=0 \
    ${@'https://github.com/openai/codex/releases/download/rust-v0.167.0/codex-aarch64-unknown-linux-musl.tar.gz;name=codexbin;unpack=0' if d.getVar('CODEX_PREBUILT') == '1' else ''} \
    ${@'https://github.com/openai/codex/releases/download/rust-v0.167.0/codex-code-mode-host-aarch64-unknown-linux-musl.tar.gz;name=codexhost;unpack=0' if d.getVar('CODEX_PREBUILT') == '1' else ''} \
"
SRCREV = "086ccc833bc9cf01024ad2dd6af7dbd421b6bf9a"
SRC_URI[v8lib.sha256sum] = "${V8_LIB_SHA256}"
SRC_URI[v8bind.sha256sum] = "3e4d5fecdbe0f98a6017e69d7ca82519a77fb032c5eb5e4cdbecdd3e2ec519d5"
SRC_URI[codexbin.sha256sum] = "843489acb4d4b1079745c36b03c5963b887b83155af208fd53584e33ee8eb281"
SRC_URI[codexhost.sha256sum] = "6e99948fa20ca816a01f222a56afa261b321e00cbed611d76bb92c765fd11ec6"

inherit cargo pkgconfig useradd

CARGO_SRC_DIR = "codex-rs"

# Workspace pulls git crates (crossterm fork, mxc, nucleo). Vendor later.
CARGO_DISABLE_BITBAKE_VENDORING = "1"
CARGO_BUILD_FLAGS = "-v --target ${RUST_HOST_SYS} ${BUILD_MODE} --manifest-path=${CARGO_MANIFEST_PATH} -p codex-cli -p codex-code-mode-host"
do_compile[network] = "1"
do_configure[network] = "1"

DEPENDS += "openssl cmake-native pkgconfig-native"

# riscv64 uses the published gnu archive with musl compatibility shims;
# aarch64 has a native musl archive.
export RUSTY_V8_ARCHIVE = "${UNPACKDIR}/librusty_v8_release_${V8_TARGET}.a.gz"
export RUSTY_V8_SRC_BINDING_PATH = "${UNPACKDIR}/src_binding_release_${V8_TARGET}.rs"

# cargo.bbclass re-exports RUSTFLAGS after prepend; keep the riscv shim on the var.
RUSTFLAGS:append = "${@' -C link-arg=${WORKDIR}/v8-musl-compat.o -C link-arg=-no-pie' if d.getVar('V8_NEEDS_SHIM') == '1' else ''}"
# Thin LTO of rusty_v8 OOMs/kills the linker; ship without LTO.
export CARGO_PROFILE_RELEASE_LTO = "off"

do_compile() {
    install -d ${B}/target/${CARGO_TARGET_SUBDIR}
    if [ "${CODEX_PREBUILT}" = "1" ]; then
        tar -xzf ${UNPACKDIR}/codex-aarch64-unknown-linux-musl.tar.gz \
            -C ${B}/target/${CARGO_TARGET_SUBDIR}
        tar -xzf ${UNPACKDIR}/codex-code-mode-host-aarch64-unknown-linux-musl.tar.gz \
            -C ${B}/target/${CARGO_TARGET_SUBDIR}
        install -m0755 ${B}/target/${CARGO_TARGET_SUBDIR}/codex-aarch64-unknown-linux-musl \
            ${B}/target/${CARGO_TARGET_SUBDIR}/codex
        install -m0755 ${B}/target/${CARGO_TARGET_SUBDIR}/codex-code-mode-host-aarch64-unknown-linux-musl \
            ${B}/target/${CARGO_TARGET_SUBDIR}/codex-code-mode-host
    else
        if [ "${V8_NEEDS_SHIM}" = "1" ]; then
            ${CC} ${CFLAGS} -c ${UNPACKDIR}/v8-musl-compat.c -o ${WORKDIR}/v8-musl-compat.o
        fi
        cargo_do_compile
    fi
}

do_install() {
    install -Dm0755 ${B}/target/${CARGO_TARGET_SUBDIR}/codex ${D}${bindir}/codex
    install -Dm0755 ${B}/target/${CARGO_TARGET_SUBDIR}/codex-code-mode-host \
        ${D}${bindir}/codex-code-mode-host
    install -Dm0755 ${UNPACKDIR}/onekvm-mcp-stdio ${D}${bindir}/onekvm-mcp-stdio
}

USERADD_PACKAGES = "${PN}"
USERADD_DEPENDS += "onekvm-extension-host"
USERADD_PARAM:${PN} = "--system --home-dir /var/lib/codex --create-home --shell /bin/sh codex"
GROUPMEMS_PARAM:${PN} = "--group onekvm-extension --add codex"
RDEPENDS:${PN} += "onekvm-extension-mcp"

# Unstripped binaries are huge; skip dbg split. Not in the default image.
INHIBIT_PACKAGE_DEBUG_SPLIT = "1"
FILES:${PN} = "${bindir}/codex ${bindir}/codex-code-mode-host ${bindir}/onekvm-mcp-stdio"
INSANE_SKIP:${PN} += "already-stripped ldflags buildpaths"
PR = "r1"
