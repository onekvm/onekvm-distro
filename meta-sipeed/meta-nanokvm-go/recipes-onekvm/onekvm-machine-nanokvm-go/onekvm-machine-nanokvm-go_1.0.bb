SUMMARY = "NanoKVM Go machine identity and peripherals"
require go-source.inc
ONEKVM_EDID_MACHINE = "go"
require recipes-onekvm/onekvm-machine/onekvm-machine-files.inc
inherit deploy systemd

# Support bundle for the Web UI and the panel, shared with the other machines.
SRC_URI += "file://collect-diagnostics file://diagnostics-job file://onekvm-diagnostics@.service"
SRC_URI += "file://handle-go-slot-failure file://50-go-nfs.conf"

SYSTEMD_SERVICE:${PN} = "onekvm-go-nfs-network.service onekvm-go-grow-root.service onekvm-go-cpufreq.service"
do_compile[noexec] = "1"
do_install() {
    install -d ${D}/mnt/storage ${D}/data
    install -Dm0755 ${S}/grow-root ${D}${libexecdir}/onekvm/go-grow-root
    install -Dm0644 ${S}/grow-root.service ${D}${systemd_system_unitdir}/onekvm-go-grow-root.service
    install -Dm0644 ${S}/machine.json ${D}${datadir}/onekvm/machine.json
    printf 'nanokvm-go\n' >${D}${datadir}/onekvm/machine
    install -Dm0644 ${S}/50-machine.conf ${D}${systemd_system_unitdir}/onekvm.service.d/50-machine-go.conf
    install -Dm0755 ${S}/trackpad-prepare ${D}${libexecdir}/onekvm/go-trackpad-prepare
    install -Dm0644 ${S}/trackpad-prepare.service ${D}${systemd_system_unitdir}/onekvm-go-trackpad-prepare.service
    install -Dm0644 ${S}/watchdog.conf ${D}${systemd_system_unitdir}/onekvm-watchdog.service.d/50-go.conf
    install -Dm0644 ${S}/watchdog-order.conf ${D}${sysconfdir}/systemd/system/onekvm-watchdog.service.d/10-after-onekvm.conf
    install -Dm0644 ${S}/reset.service ${D}${systemd_system_unitdir}/onekvm-go-reset.service
    install -Dm0644 ${S}/cpufreq.service ${D}${systemd_system_unitdir}/onekvm-go-cpufreq.service
    install -Dm0644 ${S}/reboot.conf ${D}${systemd_system_unitdir}/onekvm-reboot.timer.d/50-go.conf
    install -Dm0644 ${S}/nfs-network.service ${D}${systemd_system_unitdir}/onekvm-go-nfs-network.service
    install -Dm0644 ${S}/99-peripherals.rules ${D}${nonarch_base_libdir}/udev/rules.d/99-onekvm-go.rules
    install -Dm0755 ${UNPACKDIR}/collect-diagnostics ${D}${libexecdir}/onekvm/collect-diagnostics
    install -Dm0755 ${UNPACKDIR}/diagnostics-job ${D}${libexecdir}/onekvm/diagnostics-job
    install -Dm0644 ${UNPACKDIR}/onekvm-diagnostics@.service ${D}${systemd_system_unitdir}/onekvm-diagnostics@.service
    install -m 0755 ${UNPACKDIR}/handle-go-slot-failure ${D}${libexecdir}/onekvm/handle-slot-failure
    install -Dm0644 ${UNPACKDIR}/50-go-nfs.conf ${D}${systemd_system_unitdir}/onekvm-rauc-health.service.d/50-go-nfs.conf
}

# Boot FIT, firmware and SD image recipes run these scripts from the pinned
# machine source instead of reading the host workspace directly.
do_deploy() {
    install -d ${DEPLOYDIR}/onekvm-go-scripts
    install -m0755 ${S}/package-boot.py ${S}/package-fit.py \
        ${S}/package-firmware.py ${S}/build-sd.py ${DEPLOYDIR}/onekvm-go-scripts/
}
addtask deploy after do_install before do_build
RPROVIDES:${PN} += "onekvm-machine"
RDEPENDS:${PN} = "onekvm-nanokvm-go-boot busybox iproute2 util-linux-findmnt util-linux-sfdisk util-linux-partx e2fsprogs-resize2fs zip coreutils util-linux-flock"
FILES:${PN} += "/mnt/storage /data ${libexecdir}/onekvm ${datadir}/onekvm ${systemd_system_unitdir} ${nonarch_base_libdir}/udev ${sysconfdir}/systemd/system/onekvm-watchdog.service.d"

# Replaces the generic onekvm-rauc-health handler; the Go resets through its
# watchdog timer instead of systemctl reboot.
inherit update-alternatives
ALTERNATIVE:${PN} = "handle-slot-failure"
ALTERNATIVE_LINK_NAME[handle-slot-failure] = "${libexecdir}/onekvm/handle-slot-failure"
ALTERNATIVE_PRIORITY[handle-slot-failure] = "100"
