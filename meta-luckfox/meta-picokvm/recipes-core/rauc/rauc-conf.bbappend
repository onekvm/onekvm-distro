FILESEXTRAPATHS:prepend:onekvm-picokvm := "${THISDIR}/files:${THISDIR}/../bundles/files:"

# Recovery installs .fwup updates with the same bootchooser and bundle hook.
SRC_URI:append:onekvm-picokvm = " file://system-picokvm.conf file://picokvm-bundle-hook.sh"

# The bootchooser is shared with the NanoKVM Go (meta-onekvm-bsp).
ONEKVM_FAT_BOOTCHOOSER:onekvm-picokvm = "${libexecdir}/onekvm/picokvm-bootchooser"
ONEKVM_FAT_BOOTCHOOSER_BOARD:onekvm-picokvm = "PicoKVM"

do_install:append:onekvm-picokvm() {
    install -Dm0644 ${UNPACKDIR}/system-picokvm.conf ${D}${sysconfdir}/rauc/system.conf
    install -Dm0755 ${UNPACKDIR}/picokvm-bundle-hook.sh ${D}${libexecdir}/onekvm/picokvm-bundle-hook
}

FILES:${PN}:append:onekvm-picokvm = " ${libexecdir}/onekvm/picokvm-bundle-hook"
