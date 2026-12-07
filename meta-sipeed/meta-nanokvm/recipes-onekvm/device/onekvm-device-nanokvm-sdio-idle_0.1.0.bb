SUMMARY = "Park an empty optional NanoKVM PCIe SDIO host after startup"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
FILESEXTRAPATHS:prepend := "${THISDIR}/files/sdio-idle:"
SRC_URI = "file://onekvm-sdio-idle file://onekvm-sdio-idle.service file://onekvm-sdio-idle.timer"
S = "${UNPACKDIR}"
COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
inherit systemd
SYSTEMD_SERVICE:${PN} = "onekvm-sdio-idle.timer"
RDEPENDS:${PN} = "busybox util-linux-flock"
do_configure[noexec] = "1"
do_compile[noexec] = "1"
do_install() {
    install -Dm0755 ${UNPACKDIR}/onekvm-sdio-idle ${D}${libexecdir}/onekvm/onekvm-sdio-idle
    install -Dm0644 ${UNPACKDIR}/onekvm-sdio-idle.service ${D}${systemd_system_unitdir}/onekvm-sdio-idle.service
    install -Dm0644 ${UNPACKDIR}/onekvm-sdio-idle.timer ${D}${systemd_system_unitdir}/onekvm-sdio-idle.timer
}
FILES:${PN} += "${libexecdir}/onekvm/onekvm-sdio-idle ${systemd_system_unitdir}"

pkg_prerm:${PN}() {
    if [ -z "$D" ] && [ "$1" = remove ]; then
        systemctl stop onekvm-sdio-idle.timer onekvm-sdio-idle.service || true
        ${libexecdir}/onekvm/onekvm-sdio-idle resume
    fi
}
