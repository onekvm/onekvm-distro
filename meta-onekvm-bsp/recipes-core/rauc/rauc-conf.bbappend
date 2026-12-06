# NanoKVM Go and PicoKVM: RAUC's custom backend for the boot-slot and
# boot-trial files their U-Boot reads from the FAT boot partition. The
# machine's rauc-conf bbappend sets the installed path and the board name for
# messages; other machines are left unchanged.
ONEKVM_FAT_BOOTCHOOSER ??= ""
ONEKVM_FAT_BOOTCHOOSER_BOARD ??= ""
ONEKVM_FAT_BOOTCHOOSER_FILES := "${THISDIR}/files"

onekvm_install_fat_bootchooser() {
    install -d ${D}$(dirname ${ONEKVM_FAT_BOOTCHOOSER})
    sed 's/@BOARD@/${ONEKVM_FAT_BOOTCHOOSER_BOARD}/g' ${UNPACKDIR}/onekvm-fat-bootchooser \
        >${D}${ONEKVM_FAT_BOOTCHOOSER}
    chmod 0755 ${D}${ONEKVM_FAT_BOOTCHOOSER}
}

python () {
    path = d.getVar('ONEKVM_FAT_BOOTCHOOSER')
    if path:
        d.prependVar('FILESEXTRAPATHS', d.getVar('ONEKVM_FAT_BOOTCHOOSER_FILES') + ':')
        d.appendVar('SRC_URI', ' file://onekvm-fat-bootchooser')
        d.appendVar('do_install', '\n    onekvm_install_fat_bootchooser\n')
        d.appendVar('FILES:' + d.getVar('PN'), ' ' + path)
}
