FILESEXTRAPATHS:prepend:onekvm-nanokvm-go := "${THISDIR}/files:"

SRC_URI:append:onekvm-nanokvm-go = " file://system-nanokvm-go.conf"

# The bootchooser is shared with PicoKVM (meta-onekvm-bsp).
ONEKVM_FAT_BOOTCHOOSER:onekvm-nanokvm-go = "${libexecdir}/onekvm/go-bootchooser"
ONEKVM_FAT_BOOTCHOOSER_BOARD:onekvm-nanokvm-go = "NanoKVM Go"

do_install:append:onekvm-nanokvm-go() {
    install -Dm0644 ${UNPACKDIR}/system-nanokvm-go.conf ${D}${sysconfdir}/rauc/system.conf
}
