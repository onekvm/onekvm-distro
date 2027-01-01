SUMMARY = "Optional NanoKVM device module services"
DESCRIPTION = "Detect PCIe Wi-Fi at startup and provide optional Bluetooth, audio and touchscreen services"
LICENSE = "GPL-3.0-only"
PR = "r2"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

FILESEXTRAPATHS:prepend := "${THISDIR}/files/optional-modules:"

SRC_URI = " \
    file://onekvm-nanokvm-wifi \
    file://45-nanokvm-wifi.conf \
    file://onekvm-device-nanokvm-wifi.service \
    file://onekvm-device-nanokvm-bluetooth.service \
    file://onekvm-device-nanokvm-audio-input.service \
    file://onekvm-device-nanokvm-audio-output.service \
    file://onekvm-device-nanokvm-touch.service \
    file://onekvm-device-nanokvm-optional-modules.conf \
"
S = "${UNPACKDIR}"

inherit systemd

COMPATIBLE_MACHINE = "onekvm-nanokvm"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -Dm0755 ${UNPACKDIR}/onekvm-nanokvm-wifi \
        ${D}${libexecdir}/onekvm/onekvm-nanokvm-wifi
    install -Dm0644 ${UNPACKDIR}/45-nanokvm-wifi.conf \
        ${D}${systemd_system_unitdir}/onekvm.service.d/45-nanokvm-wifi.conf
    for unit in \
        onekvm-device-nanokvm-wifi.service \
        onekvm-device-nanokvm-bluetooth.service \
        onekvm-device-nanokvm-audio-input.service \
        onekvm-device-nanokvm-audio-output.service \
        onekvm-device-nanokvm-touch.service; do
        install -Dm0644 ${UNPACKDIR}/$unit \
            ${D}${systemd_system_unitdir}/$unit
    done

    install -Dm0644 ${UNPACKDIR}/onekvm-device-nanokvm-optional-modules.conf \
        ${D}${sysconfdir}/modprobe.d/onekvm-device-nanokvm-optional-modules.conf

}

SYSTEMD_SERVICE:${PN} = " \
    onekvm-device-nanokvm-wifi.service \
    onekvm-device-nanokvm-bluetooth.service \
    onekvm-device-nanokvm-audio-input.service \
    onekvm-device-nanokvm-audio-output.service \
    onekvm-device-nanokvm-touch.service \
"
SYSTEMD_AUTO_ENABLE:${PN} = "disable"
FILES:${PN} += "${libexecdir}/onekvm/onekvm-nanokvm-wifi ${systemd_system_unitdir}/onekvm.service.d/45-nanokvm-wifi.conf"

RDEPENDS:${PN} = " \
    kmod \
    onekvm-device-nanokvm-kernel-modules \
    onekvm-video-soph-mmf-modules \
    onekvm-device-nanokvm-wireless-modules \
    onekvm-device-nanokvm-aic8800-modules \
    iw hostapd wpa-supplicant wpa-supplicant-cli \
"
