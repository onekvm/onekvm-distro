# Single-core boot ordering; opt in through onekvm-single-core.inc
# (docs/en/nanokvm-early-boot.md). The core is fully busy until OneKVM is up:
# optional helpers start afterwards, using only idle CPU time during boot.
# Boot work nothing on these boards uses is dropped: GPT root discovery,
# cloud metadata, offline updates, VM SSH, systemd factory reset, disk
# encryption password agents and fusectl (FUSE loads on open). The journal
# stays in /run, so there is nothing to flush; the mqueue and debugfs mounts
# have no users (message queues work without the mount). machined, importd
# and the storage providers stay for the container extension.
FILESEXTRAPATHS:prepend:onekvm-single-core := "${THISDIR}/systemd:"

SRC_URI:append:onekvm-single-core = " \
    file://50-onekvm-after-ready.conf \
    file://50-onekvm-remount-only-ro.conf \
"

do_install:append:onekvm-single-core() {
    for unit in systemd-resolved.service systemd-timesyncd.service systemd-networkd-persistent-storage.service; do
        install -Dm0644 ${UNPACKDIR}/50-onekvm-after-ready.conf \
            ${D}${systemd_system_unitdir}/$unit.d/50-onekvm-after-ready.conf
    done
    for generator in gpt-auto imds import factory-reset ssh system-update; do
        rm -f ${D}${nonarch_libdir}/systemd/system-generators/systemd-$generator-generator
    done
    rm -f \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-ask-password.socket \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-creds.socket \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-factory-reset.socket \
        ${D}${systemd_system_unitdir}/sockets.target.wants/systemd-mute-console.socket \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/systemd-ask-password-console.path \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/sys-fs-fuse-connections.mount \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/systemd-journal-flush.service \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/dev-mqueue.mount \
        ${D}${systemd_system_unitdir}/sysinit.target.wants/sys-kernel-debug.mount \
        ${D}${systemd_system_unitdir}/multi-user.target.wants/systemd-ask-password-wall.path
    install -Dm0644 ${UNPACKDIR}/50-onekvm-remount-only-ro.conf \
        ${D}${systemd_system_unitdir}/systemd-remount-fs.service.d/50-onekvm-remount-only-ro.conf
}

FILES:${PN}:append:onekvm-single-core = " \
    ${systemd_system_unitdir}/systemd-resolved.service.d/50-onekvm-after-ready.conf \
    ${systemd_system_unitdir}/systemd-timesyncd.service.d/50-onekvm-after-ready.conf \
    ${systemd_system_unitdir}/systemd-networkd-persistent-storage.service.d/50-onekvm-after-ready.conf \
    ${systemd_system_unitdir}/systemd-remount-fs.service.d/50-onekvm-remount-only-ro.conf \
"
