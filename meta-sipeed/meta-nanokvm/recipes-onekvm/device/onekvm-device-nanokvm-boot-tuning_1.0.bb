SUMMARY = "NanoKVM boot ordering and coldplug tuning"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
PR = "r15"

require recipes-onekvm/single-core-boot/onekvm-single-core-boot-tuning.inc
FILESEXTRAPATHS:prepend := "${THISDIR}/files/boot-tuning:"

SRC_URI = " \
    file://prepare-onekvm-device-nanokvm-config \
    file://onekvm-device-nanokvm-config.service \
    file://onekvm-persistence.conf \
    file://onekvm-network-config-prepare-nanokvm.conf \
    file://99-zz-onekvm-initrd-mmc.rules \
    file://10-initrd.conf \
    file://dbus.socket.d-early.conf \
    file://onekvm-oled-mod.service \
    file://onekvm-zram-after-core.conf \
    file://onekvm-gpio-atx-after-core.conf \
    file://onekvm-startup-idle.conf \
    file://onekvm-extensions-startup-idle.conf \
    file://onekvm-nanokvm-userdata.service \
    file://onekvm-nanokvm-mtp.conf \
    file://onekvm-dropbearkey.conf \
    file://onekvm-dropbearkey \
    file://onekvm-system-state \
    file://onekvm-state-prepare@.service \
    file://onekvm-state-save@.service \
    file://onekvm-state-save@network.path \
    file://onekvm-state-save@rfkill.path \
    file://onekvm-state-network.conf \
    file://onekvm-state-rfkill.conf \
    file://onekvm-timesync-clock \
    file://onekvm-timesync-clock-prepare.service \
    file://onekvm-timesync-clock-save.path \
    file://onekvm-timesync-clock-save.service \
    file://onekvm-timesync-clock.conf \
"
S = "${UNPACKDIR}"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_install() {
    install -d -m0755 ${D}${localstatedir}/lib/systemd/rfkill ${D}${localstatedir}/lib/systemd/network
    install -Dm0755 ${UNPACKDIR}/onekvm-system-state ${D}${libexecdir}/onekvm/onekvm-system-state
    for unit in onekvm-state-prepare@.service onekvm-state-save@.service \
                onekvm-state-save@network.path onekvm-state-save@rfkill.path; do
        install -Dm0644 ${UNPACKDIR}/$unit ${D}${systemd_system_unitdir}/$unit
    done
    install -Dm0644 ${UNPACKDIR}/onekvm-state-network.conf \
        ${D}${systemd_system_unitdir}/systemd-networkd-persistent-storage.service.d/60-onekvm-state.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-state-rfkill.conf \
        ${D}${systemd_system_unitdir}/systemd-rfkill.service.d/60-onekvm-state.conf
    # The mount point must exist before userdata switches to read-only mode.
    install -d -m0755 ${D}${localstatedir}/lib/systemd/timesync
    install -Dm0755 ${UNPACKDIR}/onekvm-timesync-clock ${D}${libexecdir}/onekvm/onekvm-timesync-clock
    for unit in onekvm-timesync-clock-prepare.service onekvm-timesync-clock-save.path onekvm-timesync-clock-save.service; do
        install -Dm0644 ${UNPACKDIR}/$unit ${D}${systemd_system_unitdir}/$unit
    done
    install -Dm0644 ${UNPACKDIR}/onekvm-timesync-clock.conf \
        ${D}${systemd_system_unitdir}/systemd-timesyncd.service.d/60-onekvm-clock.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-nanokvm-mtp.conf \
        ${D}${systemd_system_unitdir}/onekvm-mtp.service.d/50-onekvm-userdata.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-dropbearkey.conf \
        ${D}${systemd_system_unitdir}/dropbearkey.service.d/50-onekvm-userdata.conf
    install -Dm0755 ${UNPACKDIR}/onekvm-dropbearkey ${D}${libexecdir}/onekvm/onekvm-dropbearkey
    install -Dm0644 ${UNPACKDIR}/onekvm-nanokvm-userdata.service \
        ${D}${systemd_system_unitdir}/onekvm-nanokvm-userdata.service
    install -d ${D}${systemd_system_unitdir}/onekvm-ready.target.wants
    ln -s ../onekvm-nanokvm-userdata.service \
        ${D}${systemd_system_unitdir}/onekvm-ready.target.wants/onekvm-nanokvm-userdata.service
    install -Dm0755 ${UNPACKDIR}/prepare-onekvm-device-nanokvm-config \
        ${D}${libexecdir}/onekvm/prepare-device-nanokvm-config
    install -Dm0644 ${UNPACKDIR}/onekvm-device-nanokvm-config.service \
        ${D}${systemd_system_unitdir}/onekvm-device-nanokvm-config.service

    install -Dm0644 ${UNPACKDIR}/onekvm-network-config-prepare-nanokvm.conf \
        ${D}${systemd_system_unitdir}/onekvm-network-config-prepare.service.d/20-onekvm-nanokvm-config.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-persistence.conf \
        ${D}${systemd_system_unitdir}/onekvm-persistence.service.d/20-onekvm-nanokvm-config.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-zram-after-core.conf \
        ${D}${systemd_system_unitdir}/onekvm-zram.service.d/20-onekvm-nanokvm-after-core.conf
    install -Dm0644 ${UNPACKDIR}/onekvm-gpio-atx-after-core.conf \
        ${D}${systemd_system_unitdir}/onekvm-device-gpio-atx.service.d/20-onekvm-nanokvm-after-core.conf
    for unit in onekvm-discovery.service onekvm-extension-host.service; do
        install -Dm0644 ${UNPACKDIR}/onekvm-startup-idle.conf \
            ${D}${systemd_system_unitdir}/$unit.d/20-onekvm-nanokvm-startup-idle.conf
    done
    install -Dm0644 ${UNPACKDIR}/onekvm-extensions-startup-idle.conf \
        ${D}${systemd_system_unitdir}/system-onekvm-extensions.slice.d/20-onekvm-nanokvm-startup-idle.conf
    install -Dm0644 ${UNPACKDIR}/99-zz-onekvm-initrd-mmc.rules \
        ${D}${sysconfdir}/udev/rules.d/99-zz-onekvm-initrd-mmc.rules
    for device in dev-mmcblk0.device dev-mmcblk0p1.device dev-mmcblk0p3.device dev-mmcblk0p4.device; do
        install -Dm0644 ${UNPACKDIR}/10-initrd.conf \
            ${D}${sysconfdir}/systemd/system/$device.d/10-initrd.conf
    done
    install -Dm0644 ${UNPACKDIR}/onekvm-oled-mod.service \
        ${D}${sysconfdir}/systemd/system/onekvm-oled-mod.service
    install -Dm0644 ${UNPACKDIR}/dbus.socket.d-early.conf \
        ${D}${sysconfdir}/systemd/system/dbus.socket.d/10-onekvm-early.conf
}

RDEPENDS:${PN} += "util-linux-setpriv onekvm-cli onekvm-persistence systemd onekvm-device-nanokvm-sdio-idle onekvm-extension-host"
FILES:${PN} += "${libexecdir}/onekvm ${systemd_system_unitdir} ${sysconfdir}/systemd/system ${sysconfdir}/udev/rules.d"
FILES:${PN} += "${localstatedir}/lib/systemd/timesync ${localstatedir}/lib/systemd/rfkill ${localstatedir}/lib/systemd/network"

# r2 installed 20-onekvm-nanokvm.conf, which sorted after Core's /run 10-onekvm.conf
# and blocked DNSSEC/mDNS. Remove the leftover on upgrade.
pkg_postinst:${PN}() {
    rm -f $D${sysconfdir}/systemd/system/systemd-networkd.service
    rm -f $D${sysconfdir}/systemd/system/systemd-resolved.service
    rm -f $D${sysconfdir}/systemd/system/onekvm-network-config-prepare.service
    rm -f $D${sysconfdir}/systemd/system/onekvm-device-nanokvm-network-udev.service
    rm -f $D${sysconfdir}/systemd/system/onekvm-device-nanokvm-block-udev.service
    rm -f $D${sysconfdir}/systemd/system/systemd-networkd.service.d/30-onekvm-nanokvm-network-udev.conf
    rm -f $D${sysconfdir}/systemd/resolved.conf.d/00-onekvm-nanokvm.conf
    for unit in systemd-journald.service systemd-sysctl.service \
        systemd-tmpfiles-setup.service systemd-tmpfiles-setup-dev.service \
        systemd-tmpfiles-setup-dev-early.service systemd-tmpfiles-clean.service \
        systemd-networkd.service systemd-network-generator.service \
        systemd-resolved.service systemd-udev-load-credentials.service \
        systemd-fsck-root.service 'systemd-fsck@.service' serial-getty@.service \
        getty@.service console-getty.service container-getty@.service 'systemd-imdsd@.service'; do
        rm -f $D${sysconfdir}/systemd/system/$unit.d/zz-no-import-credential.conf
    done
    rm -f $D${sysconfdir}/systemd/resolved.conf.d/20-onekvm-nanokvm.conf
    rm -f $D${sysconfdir}/systemd/system/systemd-udevd.service.d/60-onekvm-udevd-keep.conf
    rm -f $D${sysconfdir}/systemd/system/systemd-networkd.service.d/40-onekvm-networkd-early.conf
    rm -f $D${sysconfdir}/systemd/system/systemd-udevd.service.d/40-onekvm-udevd-parallel-sysinit.conf
    rm -f $D${sysconfdir}/systemd/system/sysinit.target.wants/systemd-udevd.service
    rm -f $D${sysconfdir}/systemd/system/sysinit.target.wants/onekvm-device-nanokvm-udev.target
    rm -f $D${sysconfdir}/systemd/system/onekvm.service.wants/onekvm-device-nanokvm-mmf-modules.service
    rm -f $D${sysconfdir}/systemd/system/onekvm-device-nanokvm-mmf-modules.service
    rm -f $D${sysconfdir}/systemd/system/local-fs.target.wants/onekvm-device-nanokvm-mmf-modules.service
    rm -f $D${sysconfdir}/systemd/system/onekvm.service.wants/onekvm-video-soph-mmf-modules.service
    rm -f $D${sysconfdir}/systemd/system/onekvm.service.wants/onekvm-device-nanokvm-block-udev.service
    rm -f $D${systemd_system_unitdir}/onekvm.service.wants/onekvm-device-nanokvm-block-udev.service
    rm -f $D${sysconfdir}/systemd/system/sysinit.target.wants/onekvm-device-nanokvm-block-udev.service
    rm -f $D${sysconfdir}/systemd/system/sysinit.target.wants/utmps.target \
        $D${systemd_system_unitdir}/sysinit.target.wants/utmps.target
    # r12/r13 masked resolved and added write-resolv. The shared systemd
    # policy now owns the unit; remove stale masks/sockets/helpers.
    rm -f $D${sysconfdir}/systemd/system/systemd-resolved-varlink.socket
    rm -f $D${sysconfdir}/systemd/system/systemd-resolved-monitor.socket
    rm -f $D${sysconfdir}/systemd/system/sysinit.target.wants/onekvm-write-resolv.service
    rm -f $D${sysconfdir}/systemd/system/sysinit.target.wants/onekvm-write-resolv.path
    rm -f $D${sysconfdir}/systemd/system/onekvm-write-resolv.service
    rm -f $D${sysconfdir}/systemd/system/onekvm-write-resolv.path
    rm -f $D${libexecdir}/onekvm/write-onekvm-resolv-conf
    mkdir -p $D${sysconfdir}/systemd/system/sysinit.target.wants
    ln -snf /usr/lib/systemd/system/systemd-resolved.service \
        $D${sysconfdir}/systemd/system/sysinit.target.wants/systemd-resolved.service
    mkdir -p $D${sysconfdir}/systemd/system/multi-user.target.wants
    ln -snf /usr/lib/systemd/system/utmps.target \
        $D${sysconfdir}/systemd/system/multi-user.target.wants/utmps.target

    if [ -f $D${sysconfdir}/fstab ]; then
        sed -i '/ \/mnt\/storage /d' $D${sysconfdir}/fstab
    fi
}
