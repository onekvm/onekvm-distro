FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI:append:onekvm-nanokvm = " file://devmem.cfg file://install.cfg"
