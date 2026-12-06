require recipes-bsp/u-boot/u-boot-common.inc
require recipes-bsp/u-boot/u-boot.inc
require recipes-bsp/u-boot/onekvm-u-boot-upstream.inc

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
DEPENDS += "bc-native dtc-native gnutls-native python3-pyelftools-native"

FILESEXTRAPATHS:prepend := "${COREBASE}/meta/recipes-bsp/u-boot/files:"
SRC_URI += " \
    file://u-boot-riscv-isa_clear.cfg \
    ${@bb.utils.contains('TUNE_FEATURES', 'a', 'file://u-boot-riscv-isa_a.cfg', '', d)} \
    ${@bb.utils.contains('TUNE_FEATURES', 'f', 'file://u-boot-riscv-isa_f.cfg', '', d)} \
    ${@bb.utils.contains('TUNE_FEATURES', 'd', 'file://u-boot-riscv-isa_d.cfg', '', d)} \
    ${@bb.utils.contains_any('TUNE_FEATURES', 'b zbb', 'file://u-boot-riscv-isa_zbb.cfg', '', d)} \
    ${@bb.utils.contains('TUNE_FEATURES', 'zicbom', 'file://u-boot-riscv-isa_zicbom.cfg', '', d)} \
"
