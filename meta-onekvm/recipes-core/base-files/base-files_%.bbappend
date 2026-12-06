FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# OE base-files already fetches file://motd; the layer supplies the OneKVM version.
SRC_URI += "file://fstab file://locale.conf file://locale.sh file://20-onekvm-login-status.sh"

do_install:append() {
    install -m 0644 ${UNPACKDIR}/fstab ${D}${sysconfdir}/fstab
    install -m 0644 ${UNPACKDIR}/locale.conf ${D}${sysconfdir}/locale.conf
    install -d ${D}${sysconfdir}/profile.d
    install -m 0644 ${UNPACKDIR}/locale.sh ${D}${sysconfdir}/profile.d/10-onekvm-locale.sh
    install -m 0644 ${UNPACKDIR}/20-onekvm-login-status.sh ${D}${sysconfdir}/profile.d/20-onekvm-login-status.sh
}

CONFFILES:${PN} += "${sysconfdir}/locale.conf ${sysconfdir}/profile.d/10-onekvm-locale.sh ${sysconfdir}/profile.d/20-onekvm-login-status.sh"
