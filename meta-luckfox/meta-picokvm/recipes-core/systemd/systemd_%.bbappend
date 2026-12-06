# PicoKVM has one Cortex-A7 core, and its initramfs mounts the root and
# userdata. Enumerate once after module loading, then udevd exits
# (onekvm-low-memory.inc). Only the subsystems that need udev here: the
# network link (networkd waits for it), the panel and its backlight and input
# for the screen extension, the serial console, the partitions' device units
# and video nodes. Network and panel go first. Enumerating every device took
# 28 s and 8 s of CPU on this core, and the link came up at 34 s. No
# subsystem pass.
ONEKVM_UDEV_SUBSYSTEM_TRIGGER:onekvm-picokvm = ""
ONEKVM_UDEV_COLDPLUG_ARGS:onekvm-picokvm = "--type=devices --action=add --prioritized-subsystem=net,graphics --subsystem-match=net --subsystem-match=graphics --subsystem-match=backlight --subsystem-match=input --subsystem-match=tty --subsystem-match=block --subsystem-match=video4linux --settle"

FILESEXTRAPATHS:prepend:onekvm-picokvm := "${THISDIR}/files:"
SRC_URI:append:onekvm-picokvm = " \
    file://50-onekvm-serial-console-after-ready.conf \
    file://00-onekvm-picokvm.preset \
"

# The single-core boot ordering is shared with NanoKVM
# (meta-onekvm-bsp systemd-single-core-boot.inc); the serial login also
# starts once OneKVM is up.
do_install:append:onekvm-picokvm() {
    install -Dm0644 ${UNPACKDIR}/50-onekvm-serial-console-after-ready.conf \
        ${D}${systemd_system_unitdir}/serial-getty@ttyS0.service.d/50-onekvm-after-ready.conf
    install -Dm0644 ${UNPACKDIR}/00-onekvm-picokvm.preset \
        ${D}${systemd_unitdir}/system-preset/00-onekvm-picokvm.preset
}

FILES:${PN}:append:onekvm-picokvm = " \
    ${systemd_unitdir}/system-preset/00-onekvm-picokvm.preset \
    ${systemd_system_unitdir}/serial-getty@ttyS0.service.d/50-onekvm-after-ready.conf \
"
