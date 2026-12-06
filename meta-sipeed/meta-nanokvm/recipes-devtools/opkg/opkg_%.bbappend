FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# Package changes take the NanoKVM userdata write lease.
SRC_URI:append:onekvm-nanokvm:class-target = " file://opkg-userdata"

do_install:append:onekvm-nanokvm:class-target() {
    install -d ${D}${libexecdir}/onekvm
    mv ${D}${bindir}/opkg ${D}${libexecdir}/onekvm/opkg
    install -m0755 ${UNPACKDIR}/opkg-userdata ${D}${bindir}/opkg
    install -d ${D}${datadir}/onekvm
    printf '1\n' >${D}${datadir}/onekvm/opkg-userdata-write-protocol
}

FILES:${PN}:append:onekvm-nanokvm = " ${libexecdir}/onekvm/opkg ${datadir}/onekvm/opkg-userdata-write-protocol"
