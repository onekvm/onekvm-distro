FILESEXTRAPATHS:prepend:onekvm-nanokvm-pro := "${THISDIR}/systemd:"
SRC_URI:append:onekvm-nanokvm-pro = " file://30-onekvm-nanokvm-pro-show-status.conf"

do_install:append:onekvm-nanokvm-pro() {
    install -m 0644 ${UNPACKDIR}/30-onekvm-nanokvm-pro-show-status.conf \
        ${D}${sysconfdir}/systemd/system.conf.d/30-onekvm-nanokvm-pro-show-status.conf
}

FILES:${PN}:append:onekvm-nanokvm-pro = " \
    ${sysconfdir}/systemd/system.conf.d/30-onekvm-nanokvm-pro-show-status.conf \
"
