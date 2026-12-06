SUMMARY = "OneKVM process watchdog"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"
PR = "r4"

SRC_URI = "git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main"
SRCREV = "9f3d583161bbdab4c8dfb9e171b6eed63f15aad7"

inherit pkgconfig systemd

DEPENDS += "systemd onekvm-core"

do_compile() {
    ${CC} ${CFLAGS} ${LDFLAGS} \
        ${S}/watchdog/onekvm-watchdog.c \
        -o ${B}/onekvm-watchdog \
        $(pkg-config --cflags --libs libsystemd)
}

do_install() {
    install -Dm0755 ${B}/onekvm-watchdog \
        ${D}${libexecdir}/onekvm/onekvm-watchdog
    install -Dm0644 ${S}/watchdog/onekvm-watchdog.service \
        ${D}${systemd_system_unitdir}/onekvm-watchdog.service
    install -Dm0644 ${S}/watchdog/onekvm-watchdog.service.d/10-after-onekvm.conf \
        ${D}${systemd_system_unitdir}/onekvm-watchdog.service.d/10-after-onekvm.conf
}

SYSTEMD_SERVICE:${PN} = "onekvm-watchdog.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

RDEPENDS:${PN} = "onekvm-core systemd"
FILES:${PN} += "${libexecdir}/onekvm ${systemd_system_unitdir}/onekvm-watchdog.service.d"
