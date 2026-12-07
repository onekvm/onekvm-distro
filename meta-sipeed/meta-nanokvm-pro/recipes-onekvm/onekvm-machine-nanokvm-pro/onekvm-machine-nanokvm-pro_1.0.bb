SUMMARY = "OneKVM NanoKVM Pro machine identity"
LICENSE = "GPL-3.0-only"
PR = "r12"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

require pro-source.inc
SRC_URI += " \
    file://machine \
    file://onekvm-machine-nanokvm-pro-detect \
    file://onekvm-machine-nanokvm-pro-detect.service \
    file://onekvm-machine-nanokvm-pro-cpufreq.service \
    file://ax630c-temperature.json \
    file://gpio-atx-pro.json \
    file://50-onekvm-machine-nanokvm-pro.conf \
    file://collect-diagnostics \
    file://diagnostics-job \
    file://onekvm-diagnostics@.service \
    file://handle-pro-sd-failure \
"
ONEKVM_EDID_MACHINE = "pro"
require recipes-onekvm/onekvm-machine/onekvm-machine-files.inc
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

inherit systemd

SYSTEMD_SERVICE:${PN} = "onekvm-machine-nanokvm-pro-detect.service onekvm-machine-nanokvm-pro-cpufreq.service \
    onekvm-machine-nanokvm-pro-ethernet.service"

do_compile[noexec] = "1"

do_install() {
    install -Dm0755 ${S}/src/onekvm-machine-nanokvm-pro-edid \
        ${D}${libexecdir}/onekvm/capture-chip-init.d/20-pro-chip-info
    install -Dm0644 ${S}/systemd/onekvm-machine-nanokvm-pro-ethernet.service \
        ${D}${systemd_system_unitdir}/onekvm-machine-nanokvm-pro-ethernet.service
    install -d ${D}${datadir}/onekvm
    install -m 0644 ${UNPACKDIR}/machine ${D}${datadir}/onekvm/machine
    install -d ${D}${datadir}/onekvm/device-backends
    install -m 0644 ${UNPACKDIR}/ax630c-temperature.json \
        ${D}${datadir}/onekvm/device-backends/ax630c-temperature.json
    install -Dm0644 ${UNPACKDIR}/gpio-atx-pro.json \
        ${D}${datadir}/onekvm/gpio-atx/pro.json
    install -Dm0644 ${UNPACKDIR}/50-onekvm-machine-nanokvm-pro.conf \
        ${D}${systemd_system_unitdir}/onekvm.service.d/50-onekvm-machine-nanokvm-pro.conf
    install -d ${D}${libexecdir}/onekvm
    install -m 0755 ${UNPACKDIR}/collect-diagnostics ${D}${libexecdir}/onekvm/collect-diagnostics
    install -m 0755 ${UNPACKDIR}/diagnostics-job ${D}${libexecdir}/onekvm/diagnostics-job
    install -Dm0644 ${UNPACKDIR}/onekvm-diagnostics@.service \
        ${D}${systemd_system_unitdir}/onekvm-diagnostics@.service
    install -m 0755 ${UNPACKDIR}/onekvm-machine-nanokvm-pro-detect \
        ${D}${libexecdir}/onekvm/onekvm-machine-nanokvm-pro-detect
    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${UNPACKDIR}/onekvm-machine-nanokvm-pro-detect.service \
        ${D}${systemd_system_unitdir}/onekvm-machine-nanokvm-pro-detect.service
    install -m 0644 ${UNPACKDIR}/onekvm-machine-nanokvm-pro-cpufreq.service \
        ${D}${systemd_system_unitdir}/onekvm-machine-nanokvm-pro-cpufreq.service
    install -m 0755 ${UNPACKDIR}/handle-pro-sd-failure ${D}${libexecdir}/onekvm/handle-slot-failure
}

RPROVIDES:${PN} += "onekvm-machine"
RDEPENDS:${PN} += "zip coreutils busybox util-linux-flock onekvm-capture-firmware onekvm-capture-chip-init"
FILES:${PN} = " \
    ${libexecdir}/onekvm/capture-chip-init.d \
    ${systemd_system_unitdir}/onekvm-machine-nanokvm-pro-ethernet.service \
    ${datadir}/onekvm/machine \
    ${datadir}/onekvm/device-backends/ax630c-temperature.json \
    ${datadir}/onekvm/gpio-atx/pro.json \
    ${systemd_system_unitdir}/onekvm.service.d/50-onekvm-machine-nanokvm-pro.conf \
    ${libexecdir}/onekvm/onekvm-machine-nanokvm-pro-detect \
    ${libexecdir}/onekvm/collect-diagnostics \
    ${libexecdir}/onekvm/diagnostics-job \
    ${systemd_system_unitdir}/onekvm-diagnostics@.service \
    ${systemd_system_unitdir}/onekvm-machine-nanokvm-pro-detect.service \
    ${systemd_system_unitdir}/onekvm-machine-nanokvm-pro-cpufreq.service \
    ${libexecdir}/onekvm/handle-slot-failure \
"

# Replaces the generic onekvm-rauc-health handler that reboots after
# rejecting the slot.
inherit update-alternatives
ALTERNATIVE:${PN} = "handle-slot-failure"
ALTERNATIVE_LINK_NAME[handle-slot-failure] = "${libexecdir}/onekvm/handle-slot-failure"
ALTERNATIVE_PRIORITY[handle-slot-failure] = "100"
