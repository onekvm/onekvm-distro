SUMMARY = "OneKVM A/B slot health confirmation"
LICENSE = "MIT"
PR = "r8"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"

SRC_URI = "git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main"
SRCREV = "fcdffeff47b9e97aaa39612b226f59c6601cf2ae"

inherit allarch systemd
inherit update-alternatives

# Machine packages replace this generic handler with a higher-priority
# alternative at the same path.
ALTERNATIVE:${PN} = "handle-slot-failure"
ALTERNATIVE_LINK_NAME[handle-slot-failure] = "${libexecdir}/onekvm/handle-slot-failure"

do_compile[noexec] = "1"

do_install() {
    install -Dm0755 ${S}/rauc-health/check-slot-health \
        ${D}${libexecdir}/onekvm/check-slot-health
    install -Dm0755 ${S}/rauc-health/handle-slot-failure \
        ${D}${libexecdir}/onekvm/handle-slot-failure
    install -Dm0644 ${S}/rauc-health/onekvm-rauc-health.service \
        ${D}${systemd_system_unitdir}/onekvm-rauc-health.service
    install -Dm0644 ${S}/rauc-health/onekvm-rauc-failure.service \
        ${D}${systemd_system_unitdir}/onekvm-rauc-failure.service
    # The boot counter is cleared only once slot health has confirmed the slot.
    install -Dm0644 ${S}/rauc-health/onekvm-boot-success.service.d/50-rauc-health.conf \
        ${D}${systemd_system_unitdir}/onekvm-boot-success.service.d/50-rauc-health.conf
    install -Dm0644 ${S}/rauc-health/onekvm-boot-success.timer.d/50-rauc-health.conf \
        ${D}${systemd_system_unitdir}/onekvm-boot-success.timer.d/50-rauc-health.conf
    install -Dm0755 ${S}/boot-success/clear-boot-retry \
        ${D}${libexecdir}/onekvm/clear-boot-retry
    install -Dm0644 ${S}/boot-success/onekvm-boot-success.service \
        ${D}${systemd_system_unitdir}/onekvm-boot-success.service
    install -Dm0644 ${S}/boot-success/onekvm-boot-success.timer \
        ${D}${systemd_system_unitdir}/onekvm-boot-success.timer
}

# onekvm-boot-success clears the Recovery boot counter two minutes into a
# normal boot and needs no RAUC; machines without A/B slots can use it alone.
PACKAGES =+ "onekvm-boot-success"
SUMMARY:onekvm-boot-success = "OneKVM boot attempt counter cleanup"
DESCRIPTION:onekvm-boot-success = "Clears the Recovery boot attempt counter two minutes after the system boots."
SYSTEMD_PACKAGES = "${PN} onekvm-boot-success"

# The static failure handler is invoked only by OnFailure. Listing it here
# would make the generated package postinst start it during every upgrade.
SYSTEMD_SERVICE:${PN} = "onekvm-rauc-health.service"
SYSTEMD_SERVICE:onekvm-boot-success = "onekvm-boot-success.timer"

SYSTEMD_AUTO_ENABLE:${PN} = "enable"
SYSTEMD_AUTO_ENABLE:onekvm-boot-success = "enable"

RDEPENDS:${PN} = "onekvm-cli rauc onekvm-boot-success"
FILES:onekvm-boot-success = " \
    ${libexecdir}/onekvm/clear-boot-retry \
    ${systemd_system_unitdir}/onekvm-boot-success.service \
    ${systemd_system_unitdir}/onekvm-boot-success.timer \
"
FILES:${PN} += " \
    ${libexecdir}/onekvm \
    ${systemd_system_unitdir}/onekvm-rauc-failure.service \
    ${systemd_system_unitdir}/onekvm-boot-success.service.d \
    ${systemd_system_unitdir}/onekvm-boot-success.timer.d \
"

pkg_postinst:${PN}() {
    rm -f $D${sysconfdir}/systemd/system/multi-user.target.wants/onekvm-rauc-health.service
}
