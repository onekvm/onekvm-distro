SUMMARY = "OneKVM PicoKVM machine identity"
require picokvm-source.inc
ONEKVM_EDID_MACHINE = "picokvm"
require recipes-onekvm/onekvm-machine/onekvm-machine-files.inc
PR = "r3"

# The SoC sensor (RV1106 TSADC) for the Web UI system status.
SRC_URI += "file://rv1106-temperature.json"
# Support bundle for the Web UI and the panel, shared with the other machines.
SRC_URI += "file://collect-diagnostics file://diagnostics-job file://onekvm-diagnostics@.service"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${datadir}/onekvm
    install -m 0644 ${S}/machine ${D}${datadir}/onekvm/machine
    install -m 0644 ${S}/machine.json ${D}${datadir}/onekvm/machine.json
    install -Dm 0644 ${UNPACKDIR}/rv1106-temperature.json \
        ${D}${datadir}/onekvm/device-backends/rv1106-temperature.json
    # The initramfs runs this from the slot root to complete the A/B layout
    # of a newly written card, copy root A to root B and create userdata
    # (mmcblk1p4).
    install -Dm 0755 ${S}/picokvm-prepare-storage \
        ${D}${libexecdir}/onekvm/picokvm-prepare-storage
    # p1 (FAT) at /boot: the boot images, boot-slot and Recovery files.
    install -Dm 0644 ${S}/boot.mount ${D}${systemd_system_unitdir}/boot.mount
    install -d ${D}${systemd_system_unitdir}/local-fs.target.wants
    ln -snf ../boot.mount ${D}${systemd_system_unitdir}/local-fs.target.wants/boot.mount
    install -Dm 0755 ${UNPACKDIR}/collect-diagnostics ${D}${libexecdir}/onekvm/collect-diagnostics
    install -Dm 0755 ${UNPACKDIR}/diagnostics-job ${D}${libexecdir}/onekvm/diagnostics-job
    install -Dm 0644 ${UNPACKDIR}/onekvm-diagnostics@.service \
        ${D}${systemd_system_unitdir}/onekvm-diagnostics@.service
}

RPROVIDES:${PN} += "onekvm-machine"
RDEPENDS:${PN} += "e2fsprogs-mke2fs util-linux-blkid util-linux-sfdisk util-linux-partx util-linux-hexdump onekvm-storage-layout"
# Two minutes into a good boot, clear the Recovery boot counter.
RDEPENDS:${PN} += "onekvm-boot-success"
RDEPENDS:${PN} += "zip coreutils busybox util-linux-flock"
FILES:${PN} = " \
    ${datadir}/onekvm/machine \
    ${datadir}/onekvm/machine.json \
    ${datadir}/onekvm/device-backends/rv1106-temperature.json \
    ${libexecdir}/onekvm/picokvm-prepare-storage \
    ${systemd_system_unitdir}/boot.mount \
    ${systemd_system_unitdir}/local-fs.target.wants/boot.mount \
    ${libexecdir}/onekvm/collect-diagnostics \
    ${libexecdir}/onekvm/diagnostics-job \
    ${systemd_system_unitdir}/onekvm-diagnostics@.service \
"
