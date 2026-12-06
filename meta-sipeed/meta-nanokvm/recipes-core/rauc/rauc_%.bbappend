FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# Installs and boot marks take the NanoKVM userdata write lease.
SRC_URI:append:onekvm-nanokvm:class-target = " file://0002-lease-nanokvm-userdata-for-mutations.patch"

do_install:append:onekvm-nanokvm:class-target() {
    install -d ${D}${datadir}/onekvm
    printf '1\n' >${D}${datadir}/onekvm/rauc-userdata-write-protocol
}

FILES:${PN}:append:onekvm-nanokvm = " ${datadir}/onekvm/rauc-userdata-write-protocol"
