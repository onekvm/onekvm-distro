SUMMARY = "Linux 6.18 for Axera AX620E (NanoKVM Pro / Go)"
HOMEPAGE = "https://www.kernel.org/"

require recipes-kernel/linux/linux-onekvm-mainline.inc

COMPATIBLE_MACHINE = "^(onekvm-nanokvm-pro|onekvm-nanokvm-go)$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

SRC_URI += "file://0002-linux-ax620e-platform-support.patch"

KERNEL_LOCALVERSION = "-onekvm-${ONEKVM_AX620E_KERNEL_REV}"

python () {
    import hashlib
    import oe.patch

    # The debug revision class supplies the worktree commit for EXTERNALSRC.
    if d.getVar('ONEKVM_AX620E_KERNEL_REV'):
        return

    # A BSP patch change must give the new kernel its own module directory.
    revision = hashlib.sha256(d.getVarFlag('SRC_URI', 'sha256sum').encode())
    for patch in oe.patch.src_patches(d, expand=False):
        _, _, path, _, _, _ = bb.fetch2.decodeurl(patch)
        bb.parse.mark_dependency(d, path)
        with open(path, 'rb') as source:
            revision.update(hashlib.sha256(source.read()).digest())
    d.setVar('ONEKVM_AX620E_KERNEL_REV', revision.hexdigest()[:7])
}

KBUILD_DEFCONFIG:onekvm-nanokvm-pro = "ax630c_nanokvm_pro_defconfig"
KBUILD_DEFCONFIG:onekvm-nanokvm-go = "ax620q_nanokvm_go_defconfig"
# Pro is the board defconfig, not arm64 defconfig plus a fragment.
ONEKVM_KERNEL_FRAGMENT:onekvm-nanokvm-pro = ""
ONEKVM_KERNEL_FRAGMENT:onekvm-nanokvm-go = ""

SRC_URI:append:onekvm-nanokvm-pro = " file://ax630c-nanokvm-pro-trim.cfg file://0007-mmc-axera-sd-tuning-retry.patch"
SRC_URI:append:onekvm-nanokvm-pro = " file://0008-arm64-dts-ax630c-bind-pro-jenc-vcmd.patch"
SRC_URI:append:onekvm-nanokvm-go = " file://ax620q-nanokvm-go-trim.cfg"

# The Desk SPI panel must create /dev/fb0 before the screen service starts.
# SSD1307 has no DT node yet and autoloads by modalias once one is added.
# udev may be disabled on the appliance; load media before normal services.
# CSI-2, VIN, VC8000E and TDP come from onekvm-ax620e-media-modules.
KERNEL_MODULE_AUTOLOAD:append:onekvm-nanokvm-pro = " fb_jd9853 lt6911 hantro-vpu"

do_configure:append:onekvm-nanokvm-pro() {
    # onekvm-usb-msd.cfg forces gadget, configfs and exfat built-in.
    ${S}/scripts/kconfig/merge_config.sh -m -O ${B} \
        ${B}/.config \
        ${UNPACKDIR}/ax630c-nanokvm-pro-trim.cfg
    oe_runmake -C ${S} O=${B} ARCH=${ARCH} olddefconfig
    for option in BLK_DEV_INITRD RD_GZIP SQUASHFS SQUASHFS_ZLIB OVERLAY_FS EXT4_FS BLK_DEV_DM DM_VERITY DM_VERITY_FEC; do
        grep -qx "CONFIG_$option=y" ${B}/.config || \
            bbfatal "Pro SD boot requires built-in CONFIG_$option"
    done
}

# Check the modular video stack as well as built-in boot/Recovery requirements.
do_compile:prepend:onekvm-nanokvm-pro() {
    for option in LT6911 VIDEO_AX620E_EXTERNAL_MEDIA; do
        grep -qx "CONFIG_$option=m" ${B}/.config || \
            bbfatal "Pro video requires modular CONFIG_$option"
    done
    # The osdrv-ax620e modules use the same names as the in-tree drivers.
    for option in VIDEO_AX630C_CSI2RX VIDEO_AX630C_VIN VIDEO_AX630C_VC8000E VIDEO_AX630C_TDP; do
        ! grep -q "^CONFIG_$option=" ${B}/.config || \
            bbfatal "Pro builds CONFIG_$option out of tree; disable the in-tree driver"
    done
    grep -qx 'CONFIG_AXERA_WATCHDOG=y' ${B}/.config || \
        bbfatal "Pro requires the hardware watchdog"
    grep -qx 'CONFIG_MODULE_UNLOAD=y' ${B}/.config || \
        bbfatal "Pro development image requires CONFIG_MODULE_UNLOAD"
    for option in NF_TABLES_INET NF_TABLES_IPV4 NF_TABLES_IPV6; do
        grep -qx "CONFIG_$option=y" ${B}/.config || bbfatal "Pro network sharing requires CONFIG_$option"
    done
    for option in NFT_NAT NFT_MASQ NFT_FIB NFT_FIB_IPV4 NFT_FIB_IPV6; do
        grep -qx "CONFIG_$option=m" ${B}/.config || bbfatal "Pro network sharing requires modular CONFIG_$option"
    done
    for option in USB_CONFIGFS_ECM USB_F_ECM USB_U_ETHER; do
        grep -qx "CONFIG_$option=y" ${B}/.config || bbfatal "Pro USB network sharing requires built-in CONFIG_$option"
    done
    for option in USB_CONFIGFS_F_UVC USB_F_UVC; do
        grep -qx "CONFIG_$option=y" ${B}/.config || bbfatal "Pro camera passthrough requires built-in CONFIG_$option"
    done
    for option in CRYPTO_SKCIPHER AXERA_DMAPER SND_SOC_AX630C_HDMI; do
        grep -qx "CONFIG_$option=y" ${B}/.config || bbfatal "Pro crypto offload requires CONFIG_$option"
    done
    grep -qx 'CONFIG_CRYPTO_DEV_AXERA_EIP130=m' ${B}/.config || \
        bbfatal "Pro requires the EIP-130 module"
    for option in CMDLINE_PARTITION F2FS_FS SQUASHFS SQUASHFS_ZSTD RD_ZSTD EROFS_FS EROFS_FS_BACKED_BY_FILE EROFS_FS_ZIP EROFS_FS_ZIP_LZMA EROFS_FS_ZIP_DEFLATE OVERLAY_FS EXT4_FS DM_VERITY DM_VERITY_FEC BLK_DEV_INITRD CC_OPTIMIZE_FOR_PERFORMANCE ARM64_ERRATUM_843419 STACKPROTECTOR_STRONG FORTIFY_SOURCE STRICT_KERNEL_RWX STRICT_MODULE_RWX; do
        grep -qx "CONFIG_$option=y" ${B}/.config || bbfatal "Pro A/B/Recovery requires built-in CONFIG_$option"
    done
    grep -qx '# CONFIG_RANDOMIZE_BASE is not set' ${B}/.config || \
        bbfatal "Pro performance profile must not force KPTI through KASLR"
    for option in DEBUG_MISC RCU_TRACE VT SND_PROC_FS BT_RFCOMM BT_BNEP RD_BZIP2 RD_LZMA RD_XZ RD_LZO RD_LZ4; do
        grep -qx "# CONFIG_$option is not set" ${B}/.config || bbfatal "Pro trim must disable CONFIG_$option"
    done
    for option in SCSI BLK_DEV_SD USB_STORAGE; do
        grep -qx "CONFIG_$option=m" ${B}/.config || bbfatal "Pro host-disk CONFIG_$option must remain modular"
    done
    grep -qx 'CONFIG_NR_CPUS=2' ${B}/.config || bbfatal "Pro has exactly two CPU cores"
}

# Recovery carries the matching panel modules outside the initramfs.
do_deploy:append:onekvm-nanokvm-pro() {
    install -m0644 ${B}/drivers/staging/fbtft/fbtft.ko ${DEPLOYDIR}/pro-recovery-fbtft.ko
    install -m0644 ${B}/drivers/staging/fbtft/fb_jd9853.ko ${DEPLOYDIR}/pro-recovery-fb_jd9853.ko
}

KERNEL_MODULE_AUTOLOAD:append:onekvm-nanokvm-go = " lt7911_manage fb_st7789p3 hynitron-cst816x hantro-vpu ax620e-codec designware_i2s snd-soc-simple-card xhci-plat-hcd usb-storage sd_mod"

# OE passes an uncompressed cpio through CONFIG_INITRAMFS_SOURCE at make time,
# after Kconfig ran with an empty source. Keep the embedded cpio compressed:
# the Go loader inflates the outer capsule into a bounded Image window. zstd
# makes the slot FIT about a quarter smaller than gzip and boots as fast.
KERNEL_EXTRA_ARGS:append:onekvm-nanokvm-go = " CONFIG_INITRAMFS_COMPRESSION_ZSTD=y"

do_configure:append:onekvm-nanokvm-go() {
    ${S}/scripts/kconfig/merge_config.sh -m -O ${B} \
        ${B}/.config \
        ${UNPACKDIR}/ax620q-nanokvm-go-trim.cfg
    oe_runmake -C ${S} O=${B} ARCH=${ARCH} olddefconfig
}

do_compile:prepend:onekvm-nanokvm-go() {
    for option in ARM64 ARM_PSCI_FW SMP BLK_DEV_INITRD RD_ZSTD MMC_SDHCI_CADENCE PWRSEQ_SIMPLE I2C_DESIGNWARE_CORE I2C_DESIGNWARE_PLATFORM SPI_DW_MMIO PWM_AXERA BACKLIGHT_PWM USB_DWC3_AXERA USB_CONFIGFS_F_HID USB_CONFIGFS_F_UVC USB_F_UVC AXERA_WATCHDOG AXERA_DMAPER SND_SOC_AX630C_HDMI EXT4_FS SQUASHFS SQUASHFS_ZLIB SQUASHFS_ZSTD F2FS_FS OVERLAY_FS VFAT_FS NFS_FS NFS_V3 V4L_MEM2MEM_DRIVERS VIDEO_HANTRO_AX630C CPUFREQ_DT CPU_FREQ_GOV_ONDEMAND CMA DMA_CMA; do
        grep -qx "CONFIG_$option=y" ${B}/.config || bbfatal "Go boot/peripherals require built-in CONFIG_$option"
    done
    for option in LT7911 FB_TFT_ST7789P3 TOUCHSCREEN_HYNITRON_CST816X IIO_ST_ACCEL_I2C_3AXIS VIDEO_AX620E_EXTERNAL_MEDIA VIDEO_HANTRO SND_SOC_AX620E_CODEC SND_DESIGNWARE_I2S SND_SIMPLE_CARD CRYPTO_DEV_AXERA_EIP130; do
        grep -qx "CONFIG_$option=m" ${B}/.config || bbfatal "Go peripherals require modular CONFIG_$option"
    done
    # CSI-2, VIN, VC8000E and TDP come from onekvm-ax620e-media-modules.
    for option in DEBUG_MISC RCU_TRACE PCI VT IOMMU_SUPPORT USB_NET_DRIVERS USB_CONFIGFS_RNDIS HID_SUPPORT SERIO PTP_1588_CLOCK_KVM RD_BZIP2 RD_LZMA RD_XZ RD_LZO RD_LZ4 VIDEO_AX630C_CSI2RX VIDEO_AX630C_VIN VIDEO_AX630C_VC8000E VIDEO_AX630C_TDP; do
        grep -qx "# CONFIG_$option is not set" ${B}/.config || bbfatal "Go trim must disable CONFIG_$option"
    done
    for option in SCSI BLK_DEV_SD USB_STORAGE; do
        grep -qx "CONFIG_$option=m" ${B}/.config || bbfatal "Go host-disk CONFIG_$option must remain modular"
    done
    grep -qx 'CONFIG_NR_CPUS=2' ${B}/.config || bbfatal "Go has exactly two CPU cores"
}

# The provider supports both Pro and Go; share its optional storage policy.
require recipes-kernel/linux/onekvm-storage-modules.inc
