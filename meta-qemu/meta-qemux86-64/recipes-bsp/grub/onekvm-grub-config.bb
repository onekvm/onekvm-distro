SUMMARY = "OneKVM GRUB configuration and initial RAUC environment"
LICENSE = "MIT"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

FILESEXTRAPATHS:prepend := "${THISDIR}/../../files/wic:"
SRC_URI = "file://onekvm-grub.cfg"
S = "${UNPACKDIR}"

DEPENDS = "grub-native"
RPROVIDES:${PN} += "virtual-grub-bootconf"

inherit allarch deploy
require conf/image-uefi.conf

do_compile() {
    grub-editenv ${B}/onekvm-grubenv create
    grub-editenv ${B}/onekvm-grubenv set \
        'ORDER=A B' A_OK=1 A_TRY=0 B_OK=0 B_TRY=0
}

do_install() {
    install -Dm0644 ${UNPACKDIR}/onekvm-grub.cfg \
        ${D}${EFI_FILES_PATH}/grub.cfg
}

do_deploy() {
    install -Dm0644 ${B}/onekvm-grubenv ${DEPLOYDIR}/onekvm-grubenv
}

FILES:${PN} = "${EFI_FILES_PATH}/grub.cfg"
addtask deploy after do_compile before do_build

COMPATIBLE_MACHINE = "^onekvm-qemux86-64$"
