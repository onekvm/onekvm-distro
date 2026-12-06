SUMMARY = "EEMBC CoreMark tuned for Cortex-A7"
DESCRIPTION = "CoreMark built with -O3 and loop unrolling for the Cortex-A7, \
using Thumb-2 and NEON VFPv4."
HOMEPAGE = "https://github.com/onekvm/coremark"
LICENSE = "Apache-2.0 & LicenseRef-EEMBC-AUA"
LIC_FILES_CHKSUM = "file://LICENSE.md;md5=0a18b17ae63deaa8a595035f668aebe1"

SRC_URI = "git://github.com/onekvm/coremark.git;branch=main;protocol=https"
SRCREV = "1f483d5b8316753a742cbf5590caf5bd0a4e4777"

inherit pkgconfig

COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

# CC leaves out OE's target flags (-O2, stack protector), so only the flags
# below decide how CoreMark is built.
COREMARK_PORT_CFLAGS = "-O3 -funroll-all-loops -finline-limit=500 -fgcse-sm -fno-schedule-insns -fno-code-hoisting -fno-stack-protector -U_FORTIFY_SOURCE"
COREMARK_A7_CFLAGS = "-mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -mthumb"

do_configure[noexec] = "1"

do_compile() {
    oe_runmake compile \
        CC="${CCACHE}${HOST_PREFIX}gcc --sysroot=${STAGING_DIR_TARGET}" \
        PORT_CFLAGS="${COREMARK_PORT_CFLAGS}" \
        XCFLAGS="${COREMARK_A7_CFLAGS}" \
        LFLAGS_END="${TARGET_LINK_HASH_STYLE} -lrt"
}

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${S}/coremark.exe ${D}${bindir}/coremark-a7
}
