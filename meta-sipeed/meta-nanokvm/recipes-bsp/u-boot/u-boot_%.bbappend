FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

UBOOT_MACHINE:onekvm-nanokvm = "sipeed_licheerv_nano_defconfig"
SRC_URI:append:onekvm-nanokvm = " \
    file://0001-cvitek-bl33-header.patch \
    file://0002-cv1800b-sdhci-nanokvm-sd.patch \
    file://0003-riscv-cpu-always-bind-timer.patch \
    file://0004-nanokvm-keep-c906l-ram.patch \
    file://0005-licheerv-nano-ethaddr-from-chip-uid.patch \
    file://0006-licheerv-nano-reserve-c906l-in-lmb.patch \
    ${@bb.utils.contains('ONEKVM_NANOKVM_SD_25MHZ', '1', 'file://0007-nanokvm-limit-sd0-to-25mhz.patch', '', d)} \
    ${@bb.utils.contains('ONEKVM_NANOKVM_PCIE_DIAGNOSTICS', '1', 'file://0008-nanokvm-pcie-boot-stage.patch file://onekvm-nanokvm-pcie-diagnostic.cfg', 'file://onekvm-nanokvm-boot.cfg', d)} \
"

# FSBL and OpenSBI still consume the sophgo deploy names.
do_deploy:append:onekvm-nanokvm() {
    install -m 0644 ${B}/u-boot.bin "${DEPLOYDIR}/${SOPHGO_UBOOT_RAW_BINARY}"
    dtb=$(find ${B} -name 'sg2002-licheerv-nano-b.dtb' | head -n 1)
    test -n "$dtb"
    install -m 0644 "$dtb" "${DEPLOYDIR}/${SOPHGO_UBOOT_DTB}"
    install -m 0644 ${B}/.config "${DEPLOYDIR}/${SOPHGO_UBOOT_CONFIG}"
}
