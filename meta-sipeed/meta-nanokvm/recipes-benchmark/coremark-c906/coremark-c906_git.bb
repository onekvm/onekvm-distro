SUMMARY = "EEMBC CoreMark tuned for T-Head C906"
DESCRIPTION = "Same CoreMark sources as the stock package, built with -O3 and \
T-Head C906 extensions so the score is comparable to the datasheet 3.7/MHz figure."
HOMEPAGE = "https://github.com/onekvm/coremark"
LICENSE = "Apache-2.0 & LicenseRef-EEMBC-AUA"
LIC_FILES_CHKSUM = "file://LICENSE.md;md5=0a18b17ae63deaa8a595035f668aebe1"

SRC_URI = "git://github.com/onekvm/coremark.git;branch=main;protocol=https"
SRCREV = "1f483d5b8316753a742cbf5590caf5bd0a4e4777"

inherit pkgconfig

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

# Peak-style flags used in T-Head / Allwinner C906 Linux reports. Generic GCC 15
# does not have the old T-Head-only -msignedness-cmpiv family.
# Do not use CC's default -march=rv64imafdc: it overrides -mcpu=thead-c906 and
# the binary then has no xthead attributes (stock -O2 score territory).
COREMARK_PORT_CFLAGS = "-O3 -funroll-all-loops -finline-limit=500 -fgcse-sm -fno-schedule-insns -fno-code-hoisting -fno-stack-protector -U_FORTIFY_SOURCE"
# Explicit -march overrides -mcpu ISA, so keep _xtheadvector here too.
COREMARK_XTHEAD_CFLAGS = "-march=rv64imafdc_xtheadba_xtheadbb_xtheadbs_xtheadcmo_xtheadcondmov_xtheadfmemidx_xtheadfmv_xtheadint_xtheadmac_xtheadmemidx_xtheadmempair_xtheadsync_xtheadvector -mcpu=thead-c906"

do_configure[noexec] = "1"

do_compile() {
    oe_runmake compile \
        CC="${CCACHE}${HOST_PREFIX}gcc -mabi=lp64d --sysroot=${STAGING_DIR_TARGET}" \
        PORT_CFLAGS="${COREMARK_PORT_CFLAGS}" \
        XCFLAGS="${COREMARK_XTHEAD_CFLAGS}" \
        LFLAGS_END="${TARGET_LINK_HASH_STYLE} -lrt"
}

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${S}/coremark.exe ${D}${bindir}/coremark-c906
}
