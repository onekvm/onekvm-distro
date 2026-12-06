SUMMARY = "Rockchip RV1106 DDR initialization blob"
DESCRIPTION = "The rkbin DDR blob (fwver v1.15, 924 MHz) that the stock PicoKVM \
idblock carries. Mainline U-Boot packs it as TPL; nothing is installed on \
the target."
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

RKBIN_REV = "cdb538868d20aafbb104265b450c6fc16b762b0a"
SRC_URI = "https://raw.githubusercontent.com/rockchip-linux/rkbin/${RKBIN_REV}/bin/rv11/rv1106_ddr_924MHz_v1.15.bin"
SRC_URI[sha256sum] = "79691e4456e27d143e1d2a01c142246b84d146b015d8868be2794765d08832da"
S = "${UNPACKDIR}"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -D -m 0644 ${UNPACKDIR}/rv1106_ddr_924MHz_v1.15.bin \
        ${D}${datadir}/rkbin/rv1106_ddr_924MHz_v1.15.bin
}

SYSROOT_DIRS += "${datadir}/rkbin"
PACKAGES = ""
