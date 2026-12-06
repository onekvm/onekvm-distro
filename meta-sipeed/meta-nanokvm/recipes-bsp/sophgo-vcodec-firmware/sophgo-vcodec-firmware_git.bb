SUMMARY = "Sophgo SG2002 video codec firmware"
HOMEPAGE = "https://github.com/sophgo/ramdisk"
LICENSE = "CLOSED"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

PV = "2026.06.30+git"
SRC_URI = " \
    git://github.com/sophgo/ramdisk.git;protocol=https;branch=sg200x-dev;subpath=rootfs/common_musl_riscv64/usr/share/fw_vcodec;destsuffix=firmware \
"
SRCREV = "1ec8fcb63a358c17c369bac38eb42dc16f30a3bb"
S = "${UNPACKDIR}/firmware"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -Dm0644 "${S}/coda980.bin" \
        "${D}${datadir}/fw_vcodec/coda980.bin"
    install -Dm0644 "${S}/monet.bin" \
        "${D}${datadir}/fw_vcodec/monet.bin"
}

FILES:${PN} = "${datadir}/fw_vcodec/*.bin"
