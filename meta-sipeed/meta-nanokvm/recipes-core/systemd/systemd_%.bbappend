# The single-core boot ordering is shared with PicoKVM
# (meta-onekvm-bsp systemd-single-core-boot.inc).
FILESEXTRAPATHS:prepend:onekvm-nanokvm := "${THISDIR}/files:"

# The MMC is in the initramfs: coldplug only network devices, right away.
ONEKVM_UDEV_COLDPLUG_AFTER:onekvm-nanokvm = ""
ONEKVM_UDEV_COLDPLUG_ARGS:onekvm-nanokvm = "--type=devices --action=add --subsystem-match=net --settle"
ONEKVM_UDEV_SUBSYSTEM_TRIGGER:onekvm-nanokvm = ""

RDEPENDS:${PN}:append:onekvm-nanokvm = " ${PN}-analyze"
# NanoKVM uses a fixed console; Pro retains the normal getty generator.
PACKAGECONFIG:remove:onekvm-nanokvm = "serial-getty-generator"

SRC_URI:append:onekvm-nanokvm = " \
    file://50-pid-max.conf \
    file://onekvm-device-nanokvm-serial-console.service \
    file://00-onekvm-nanokvm.preset \
"

do_install:append:onekvm-nanokvm() {
    install -Dm0644 ${UNPACKDIR}/50-pid-max.conf \
        ${D}${sysconfdir}/sysctl.d/50-pid-max.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-device-nanokvm-serial-console.service \
        ${D}${systemd_system_unitdir}/onekvm-device-nanokvm-serial-console.service
    install -d ${D}${systemd_system_unitdir}/getty.target.wants
    ln -snf ../onekvm-device-nanokvm-serial-console.service \
        ${D}${systemd_system_unitdir}/getty.target.wants/onekvm-device-nanokvm-serial-console.service
    install -Dm0644 ${UNPACKDIR}/00-onekvm-nanokvm.preset \
        ${D}${systemd_unitdir}/system-preset/00-onekvm-nanokvm.preset
}

FILES:${PN}:append:onekvm-nanokvm = " \
    ${sysconfdir}/sysctl.d/50-pid-max.conf \
    ${systemd_unitdir}/system-preset/00-onekvm-nanokvm.preset \
    ${systemd_system_unitdir}/onekvm-device-nanokvm-serial-console.service \
    ${systemd_system_unitdir}/getty.target.wants/onekvm-device-nanokvm-serial-console.service \
"
