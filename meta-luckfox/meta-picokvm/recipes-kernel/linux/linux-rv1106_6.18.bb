SUMMARY = "Linux 6.18 for Rockchip RV1106 (Luckfox PicoKVM)"
HOMEPAGE = "https://github.com/onekvm/linux-6.18-rv1106"

require recipes-kernel/linux/linux-onekvm-mainline.inc

COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

SRC_URI += "git://github.com/onekvm/linux-6.18-rv1106.git;protocol=https;branch=bringup/rk-peripherals;destsuffix=linux \
           file://onekvm-picokvm-nfs.cfg \
"
# The RV1106 camera, ISP, KMPP and crypto drivers are on bringup/rk-peripherals,
# not main yet. ONEKVM_DEBUG_WORKTREES=linux-6.18-rv1106 builds a local tree.
SRCREV = "37a350d89172e5470309050682cb3a74b0ebbb74"
LINUX_VERSION = "6.18.57"

KBUILD_DEFCONFIG = "multi_v7_defconfig"
ONEKVM_KERNEL_FRAGMENT = "arch/arm/configs/rv1106_onekvm.config"

do_configure:append() {
    "${S}/scripts/kconfig/merge_config.sh" -m -O "${B}" \
        "${B}/.config" \
        "${UNPACKDIR}/onekvm-picokvm-nfs.cfg"
    oe_runmake -C "${S}" O="${B}" ARCH="${ARCH}" olddefconfig
    for option in USB_CONFIGFS_F_UVC USB_F_UVC; do
        grep -qx "CONFIG_$option=y" "${B}/.config" || bbfatal "PicoKVM camera passthrough requires built-in CONFIG_$option"
    done
    for option in BLK_DEV_LOOP BLK_DEV_DM DM_VERITY SQUASHFS SQUASHFS_ZLIB; do
        grep -qx "CONFIG_$option=y" "${B}/.config" || bbfatal "PicoKVM RAUC bundles require built-in CONFIG_$option"
    done
}
