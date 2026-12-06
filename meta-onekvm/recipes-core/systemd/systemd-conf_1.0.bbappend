FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

PR = "r2"
SRC_URI += "file://10-onekvm-ntp.conf file://10-onekvm-wait-online.conf"

do_install:append() {
    install -Dm0644 ${UNPACKDIR}/10-onekvm-ntp.conf \
        ${D}${systemd_unitdir}/timesyncd.conf.d/10-onekvm-ntp.conf
    install -Dm0644 ${UNPACKDIR}/10-onekvm-wait-online.conf \
        ${D}${systemd_system_unitdir}/systemd-networkd-wait-online.service.d/10-onekvm.conf
}

FILES:${PN} += " \
    ${systemd_unitdir}/timesyncd.conf.d/10-onekvm-ntp.conf \
    ${systemd_system_unitdir}/systemd-networkd-wait-online.service.d/10-onekvm.conf \
"
