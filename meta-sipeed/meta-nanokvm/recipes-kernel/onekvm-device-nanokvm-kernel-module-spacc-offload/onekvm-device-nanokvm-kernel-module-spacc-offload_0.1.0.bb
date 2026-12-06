SUMMARY = "NanoKVM SG2002 SPACC AES-GCM offload modules"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://6.18/onekvm_crypto_offload.c;beginline=1;endline=1;md5=fcab174c20ea2e2bc0be64b493708266"
PR = "r3"

FILESEXTRAPATHS:prepend := "${THISDIR}:"

SRC_URI = " \
    git://github.com/onekvm/linux-sg2002-cryptodma.git;protocol=https;branch=main \
    file://onekvm-nanokvm-cryptodma.conf \
    file://onekvm-nanokvm-cryptodma-softdep.conf \
    file://70-onekvm-crypto-offload.rules \
"
SRCREV = "ca2255a335aa3f6e4ee887056d2d041620e35f3d"

inherit onekvm-kernel-module useradd

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"

# 5.10: public cipher API, CTR-SG batch, SPACC platform fallback.
# 5.15: crypto/internal/cipher.h, MODULE_IMPORT_NS identifier, ECB batch.
# 6.18: linux/unaligned.h, MODULE_IMPORT_NS string, noop_llseek, CTR-SG batch.
do_configure() {
    kv="${KERNEL_VERSION}"
    case "$kv" in
        6.*) src=6.18 ;;
        5.15*) src=5.15 ;;
        5.10*) src=5.10 ;;
        *) bbfatal "onekvm-cryptodma: no sources for kernel ${kv} (have 5.10/, 5.15/, 6.18/)" ;;
    esac
    install -d ${B}
    install -m 0644 \
        ${S}/${src}/Makefile \
        ${S}/${src}/onekvm_ghash_ipc.h \
        ${S}/${src}/onekvm_sg2002_cryptodma.h \
        ${S}/${src}/onekvm_sg2002_ghash_opt.c \
        ${S}/${src}/onekvm_crypto_offload.c \
        ${B}/
    if [ -f "${S}/${src}/onekvm_crypto_primitives.h" ]; then
        install -m0644 ${S}/${src}/onekvm_crypto_primitives.h ${B}/
    fi
}

do_install() {
    install -Dm0644 ${UNPACKDIR}/70-onekvm-crypto-offload.rules \
        ${D}${nonarch_base_libdir}/udev/rules.d/70-onekvm-crypto-offload.rules
    module_dir=${D}${ONEKVM_KERNEL_MODULE_DIR}
    install -d "$module_dir"
    install -m 0644 \
        ${B}/onekvm_sg2002_ghash_opt.ko \
        ${B}/onekvm_crypto_offload.ko \
        "$module_dir/"

    install -Dm0644 ${UNPACKDIR}/onekvm-nanokvm-cryptodma.conf \
        ${D}${nonarch_libdir}/modules-load.d/onekvm-device-nanokvm-cryptodma.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-nanokvm-cryptodma-softdep.conf \
        ${D}${nonarch_libdir}/modprobe.d/onekvm-device-nanokvm-cryptodma.conf
}

RDEPENDS:${PN} = " \
    kmod \
    onekvm-kernel-modules-base \
    onekvm-kernel-module-crypto-aes \
    onekvm-device-nanokvm-kernel-module-cvitek-spacc \
"
RPROVIDES:${PN} += " \
    onekvm-device-nanokvm-kernel-module-cryptodma \
    kernel-module-onekvm-sg2002-ghash-opt \
    kernel-module-onekvm-crypto-offload \
"
RREPLACES:${PN} += "onekvm-device-nanokvm-kernel-module-cryptodma"
RCONFLICTS:${PN} += "onekvm-device-nanokvm-kernel-module-cryptodma"
FILES:${PN} += " \
    ${nonarch_libdir}/modules-load.d \
    ${nonarch_libdir}/modprobe.d \
"

INHIBIT_PACKAGE_STRIP = "1"

USERADD_PACKAGES = "${PN}"
GROUPADD_PARAM:${PN} = "--system onekvm-crypto"
FILES:${PN} += "${nonarch_base_libdir}/udev/rules.d/70-onekvm-crypto-offload.rules"
