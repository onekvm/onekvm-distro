SUMMARY = "Event-driven OneKVM LAN discovery reporter"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://LICENSE;md5=1ebbd3e34237af26da5dc08a4e440464"
SRC_URI = " \
    file://LICENSE \
    file://onekvm-discovery-monitor.c \
    file://discovery-schedule.h \
    file://onekvm-discovery \
    file://onekvm-discovery.service \
    file://onekvm-discovery.timer \
    file://org.onekvm.Discovery.conf \
"
S = "${UNPACKDIR}"

inherit pkgconfig systemd useradd
DEPENDS += "systemd"
RDEPENDS:${PN} = "bash curl dbus onekvm-cli util-linux-flock busybox"

USERADD_PACKAGES = "${PN}"
GROUPADD_PARAM:${PN} = "--system onekvm-discovery"
USERADD_PARAM:${PN} = "--system --gid onekvm-discovery --home-dir / --no-create-home --shell /sbin/nologin onekvm-discovery"

do_configure[noexec] = "1"
do_compile() {
    ${CC} ${CPPFLAGS} ${CFLAGS} -Wall -Wextra ${S}/onekvm-discovery-monitor.c \
        ${LDFLAGS} $(pkg-config --cflags --libs libsystemd) -o ${B}/onekvm-discovery-monitor
}

do_install() {
    install -Dm0755 ${UNPACKDIR}/onekvm-discovery ${D}${bindir}/onekvm-discovery
    install -Dm0755 ${B}/onekvm-discovery-monitor ${D}${libexecdir}/onekvm-discovery-monitor
    install -Dm0644 ${UNPACKDIR}/onekvm-discovery.service ${D}${systemd_system_unitdir}/onekvm-discovery.service
    install -Dm0644 ${UNPACKDIR}/onekvm-discovery.timer ${D}${systemd_system_unitdir}/onekvm-discovery.timer
    install -Dm0644 ${UNPACKDIR}/org.onekvm.Discovery.conf ${D}${datadir}/dbus-1/system.d/org.onekvm.Discovery.conf
}

# Apply the new user's read permissions before systemd starts the reporter.
pkg_postinst:${PN}() {
    if [ -z "$D" ] && systemctl is-active --quiet dbus.service; then
        systemctl reload dbus.service
    fi
}

SYSTEMD_SERVICE:${PN} = "onekvm-discovery.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

FILES:${PN} += "${libexecdir}/onekvm-discovery-monitor ${systemd_system_unitdir}/onekvm-discovery.timer ${datadir}/dbus-1/system.d/org.onekvm.Discovery.conf"
