SUMMARY = "musl memcpy/memset bandwidth probe for C906"
DESCRIPTION = "Dynamically linked so the same binary measures whichever \
libc.so is loaded at runtime. Used for -O2 vs -O3 musl on NanoKVM PCIe."
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"

SRC_URI = "file://probe.c"
S = "${UNPACKDIR}"
B = "${WORKDIR}/build"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

INHIBIT_PACKAGE_DEBUG_SPLIT = "1"

do_configure[noexec] = "1"

do_compile() {
    mkdir -p ${B}
    ${CC} ${CFLAGS} ${LDFLAGS} -O2 -o ${B}/xtheadvector-memcpy-probe ${UNPACKDIR}/probe.c
}

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${B}/xtheadvector-memcpy-probe ${D}${bindir}/xtheadvector-memcpy-probe
}
