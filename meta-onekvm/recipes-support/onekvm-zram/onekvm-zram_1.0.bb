SUMMARY = "OneKVM compressed RAM swap"
DESCRIPTION = "Loads the zram kernel module and creates compressed swap. Size is read from onekvm-cli (system.zram_size_mb in config.json)."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"
PR = "r2"

SRC_URI = " \
    file://onekvm-zram \
    file://onekvm-zram.service \
"

inherit systemd

do_compile[noexec] = "1"

do_install() {
    install -Dm0755 ${UNPACKDIR}/onekvm-zram \
        ${D}${libexecdir}/onekvm/zram
    install -Dm0644 ${UNPACKDIR}/onekvm-zram.service \
        ${D}${systemd_system_unitdir}/onekvm-zram.service
}

SYSTEMD_SERVICE:${PN} = "onekvm-zram.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

RDEPENDS:${PN} = " \
    kmod \
    onekvm-cli \
    onekvm-kernel-module-zram \
    util-linux-mkswap \
    util-linux-swaponoff \
"
FILES:${PN} += "${libexecdir}/onekvm"
