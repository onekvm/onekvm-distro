SUMMARY = "Linux 6.18 for Rockchip RV1106 (Luckfox PicoKVM)"
HOMEPAGE = "https://www.kernel.org/"

require recipes-kernel/linux/linux-onekvm-mainline.inc

COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

require recipes-kernel/linux/onekvm-ktls-tx.inc

SRC_URI += " \
    file://0002-linux-rv1106-platform-support.patch \
    file://0003-media-rockchip-kmpp.patch \
    file://0004-crypto-rockchip-gcm-for-ktls-tx.patch \
    file://0005-crypto-rockchip-gcm-for-ktls-rx.patch \
    file://0006-media-rockchip-cif-return-capture-buffers-once.patch \
    file://onekvm-picokvm-nfs.cfg \
"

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
    for option in BLK_DEV_LOOP BLK_DEV_DM DM_VERITY DM_VERITY_FEC SQUASHFS SQUASHFS_ZLIB; do
        grep -qx "CONFIG_$option=y" "${B}/.config" || bbfatal "PicoKVM RAUC bundles require built-in CONFIG_$option"
    done
}
