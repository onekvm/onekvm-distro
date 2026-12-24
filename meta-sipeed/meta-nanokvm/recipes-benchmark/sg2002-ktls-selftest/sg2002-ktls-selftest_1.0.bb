SUMMARY = "On-demand SG2002 kTLS Crypto API interoperability checks"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://sg2002_ktls_selftest.c;beginline=1;endline=1;md5=fcab174c20ea2e2bc0be64b493708266"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
EXCLUDE_FROM_WORLD = "1"
SRC_URI = "file://sg2002_ktls_selftest.c"
S = "${UNPACKDIR}"

inherit onekvm-kernel-module

do_configure() {
    install -Dm0644 ${S}/sg2002_ktls_selftest.c ${B}/sg2002_ktls_selftest.c
    echo 'obj-m += sg2002_ktls_selftest.o' > ${B}/Makefile
}

do_install() {
    install -Dm0644 ${B}/sg2002_ktls_selftest.ko \
        ${D}${ONEKVM_KERNEL_MODULE_DIR}/sg2002_ktls_selftest.ko
}

RDEPENDS:${PN} += "onekvm-device-nanokvm-kernel-module-spacc-offload"
