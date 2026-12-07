SUMMARY = "PicoKVM boot ordering for the single core"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

# The NanoKVM single-core ordering (onekvm-device-nanokvm-boot-tuning): Core
# and the first Web login come first; discovery, the extension host,
# extensions and swap use only idle CPU time during boot.
require recipes-onekvm/single-core-boot/onekvm-single-core-boot-tuning.inc
SRC_URI = " \
    file://onekvm-startup-idle.conf \
    file://onekvm-extensions-startup-idle.conf \
    file://onekvm-zram-after-core.conf \
    file://dbus.socket.d-early.conf \
"
S = "${UNPACKDIR}"

COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_install() {
    for unit in onekvm-discovery.service onekvm-extension-host.service; do
        install -Dm0644 ${UNPACKDIR}/onekvm-startup-idle.conf \
            ${D}${systemd_system_unitdir}/$unit.d/20-onekvm-picokvm-startup-idle.conf
    done
    install -Dm0644 ${UNPACKDIR}/onekvm-extensions-startup-idle.conf \
        ${D}${systemd_system_unitdir}/system-onekvm-extensions.slice.d/20-onekvm-picokvm-startup-idle.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-zram-after-core.conf \
        ${D}${systemd_system_unitdir}/onekvm-zram.service.d/20-onekvm-picokvm-after-core.conf
    install -Dm0644 ${UNPACKDIR}/dbus.socket.d-early.conf \
        ${D}${systemd_system_unitdir}/dbus.socket.d/10-onekvm-picokvm-early.conf
}

FILES:${PN} = "${systemd_system_unitdir}"
