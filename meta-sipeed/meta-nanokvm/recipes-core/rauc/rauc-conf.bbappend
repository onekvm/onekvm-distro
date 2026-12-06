FILESEXTRAPATHS:prepend:onekvm-nanokvm := "${THISDIR}/files:"

SRC_URI:append:onekvm-nanokvm = " \
    file://system-nanokvm.conf \
    file://onekvm-nanokvm-bootchooser \
    file://deployment-rauc-pre-install \
"

RDEPENDS:${PN}:append:onekvm-nanokvm = " util-linux-flock"

do_install:append:onekvm-nanokvm() {
    install -d ${D}${sysconfdir}/rauc
    install -m 0644 ${UNPACKDIR}/system-nanokvm.conf \
        ${D}${sysconfdir}/rauc/system.conf
    install -Dm0755 ${UNPACKDIR}/onekvm-nanokvm-bootchooser \
        ${D}${sysconfdir}/rauc/nanokvm-bootchooser
    install -d ${D}${libexecdir}/onekvm
    ln -s ${sysconfdir}/rauc/nanokvm-bootchooser ${D}${libexecdir}/onekvm/nanokvm-bootchooser
    # The shared /etc can retain system.conf when an older image refreshes
    # image-owned /usr files. Keep the referenced hook with that configuration.
    install -Dm0755 ${UNPACKDIR}/deployment-rauc-pre-install \
        ${D}${sysconfdir}/rauc/deployment-rauc-pre-install
}

FILES:${PN}:append:onekvm-nanokvm = " ${libexecdir}/onekvm/nanokvm-bootchooser ${sysconfdir}/rauc/nanokvm-bootchooser ${sysconfdir}/rauc/deployment-rauc-pre-install"
