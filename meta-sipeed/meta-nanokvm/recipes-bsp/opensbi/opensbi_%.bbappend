# NanoKVM Cube and PCIe use OE OpenSBI as a generic payload wrapper around
# the vendor U-Boot raw binary. FSBL still consumes the sophgo filenames.

RISCV_SBI_PLAT:onekvm-nanokvm = "generic"
RISCV_SBI_PAYLOAD:onekvm-nanokvm = "${SOPHGO_UBOOT_RAW_BINARY}"
RISCV_SBI_FDT:onekvm-nanokvm = "${SOPHGO_UBOOT_DTB}"

EXTRA_OEMAKE:append:onekvm-nanokvm = " \
    PLATFORM_RISCV_ISA=rv64imafdc_zicsr_zifencei \
    PLATFORM_RISCV_ABI=lp64d \
"

# The stock dependency only matches a payload name containing u-boot.bin.
SOPHGO_OPENSBI_BOOT_DEPENDS = ""
SOPHGO_OPENSBI_BOOT_DEPENDS:onekvm-nanokvm = "u-boot:do_deploy"
do_compile[depends] += "${SOPHGO_OPENSBI_BOOT_DEPENDS}"

do_deploy:append:onekvm-nanokvm() {
    firmware=$(echo ${D}/share/opensbi/*/${RISCV_SBI_PLAT}/firmware)
    install -m 0644 "$firmware/fw_dynamic.bin" \
        "${DEPLOYDIR}/${SOPHGO_OPENSBI_DYNAMIC}"
    install -m 0644 "$firmware/fw_dynamic.elf" \
        "${DEPLOYDIR}/${SOPHGO_OPENSBI_DYNAMIC_ELF}"
    install -m 0644 "$firmware/fw_payload.bin" \
        "${DEPLOYDIR}/${SOPHGO_OPENSBI_PAYLOAD}"
    install -m 0644 "$firmware/fw_payload.elf" \
        "${DEPLOYDIR}/${SOPHGO_OPENSBI_PAYLOAD_ELF}"
    ln -sfn "${SOPHGO_OPENSBI_DYNAMIC}" "${DEPLOYDIR}/fw_dynamic.bin"
    ln -sfn "${SOPHGO_OPENSBI_PAYLOAD}" "${DEPLOYDIR}/fw_payload_uboot.bin"
}
