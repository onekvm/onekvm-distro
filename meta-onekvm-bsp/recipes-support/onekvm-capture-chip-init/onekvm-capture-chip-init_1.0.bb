SUMMARY = "OneKVM capture chip initialization hooks runner"
DESCRIPTION = "Runs the capture chip hooks that machine and capture packages install before the capture modules and Core start"
HOMEPAGE = "https://github.com/onekvm/onekvm-system-lifecycle"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"

SRC_URI = "git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main"
SRCREV = "ffa12d678343314d69dd5d34544d46eaf3581f5c"

inherit allarch systemd

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -Dm0755 ${S}/capture-chip-init/onekvm-capture-chip-init \
        ${D}${libexecdir}/onekvm/onekvm-capture-chip-init
    install -Dm0644 ${S}/capture-chip-init/onekvm-capture-chip-init.service \
        ${D}${systemd_system_unitdir}/onekvm-capture-chip-init.service
}

FILES:${PN} = "${libexecdir}/onekvm/onekvm-capture-chip-init ${systemd_system_unitdir}/onekvm-capture-chip-init.service"
SYSTEMD_SERVICE:${PN} = "onekvm-capture-chip-init.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"
RDEPENDS:${PN} = "${VIRTUAL-RUNTIME_base-utils}"
