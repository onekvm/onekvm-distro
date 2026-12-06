FILESEXTRAPATHS:prepend:onekvm-nanokvm-pro := "${THISDIR}/files:${THISDIR}/../bundles/files:"

SRC_URI:append:onekvm-nanokvm-pro = " file://system-nanokvm-pro.conf file://onekvm-pro-sd-bootchooser file://pro-sd-bundle-hook.sh"

do_install:append:onekvm-nanokvm-pro() {
    install -Dm0644 ${UNPACKDIR}/system-nanokvm-pro.conf ${D}${sysconfdir}/rauc/system.conf
    install -Dm0755 ${UNPACKDIR}/pro-sd-bundle-hook.sh ${D}${libexecdir}/onekvm/pro-bundle-hook
    install -Dm0755 ${UNPACKDIR}/onekvm-pro-sd-bootchooser ${D}${libexecdir}/onekvm/pro-sd-bootchooser
}

FILES:${PN}:append:onekvm-nanokvm-pro = " ${libexecdir}/onekvm/pro-sd-bootchooser ${libexecdir}/onekvm/pro-bundle-hook"

RDEPENDS:${PN}:append:onekvm-nanokvm-pro = " onekvm-storage-layout"
