SUMMARY = "PicoKVM mainline SPL and U-Boot booting A/B slot FITs from the SD card"
DESCRIPTION = "Mainline U-Boot with the Rockchip RV1106 DDR blob as TPL. \
Deploys the SD boot loader (idbloader.img and u-boot.img) and the maskrom \
USB images that run SPL and U-Boot from RAM without writing the card."
LICENSE = "GPL-2.0-or-later & CLOSED"
LIC_FILES_CHKSUM = "file://Licenses/README;md5=2ca5f2c35c8cc335f0a19756634782f1"
COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

require recipes-bsp/u-boot/onekvm-u-boot-board.inc

SRC_URI += " \
    file://0001-arm-dts-add-the-rv1103b-devicetree-files.patch \
    file://0002-pinctrl-rockchip-add-rv1103b-support.patch \
    file://0003-clk-rockchip-add-rv1103b-clock-driver.patch \
    file://0004-tools-rkcommon-add-rv1103b-support.patch \
    file://0005-rockchip-spl-boot-order-add-spi-nand-support.patch \
    file://0006-spl-add-spi-nand-support-via-mtd-in-spl.patch \
    file://0007-rockchip-rv1103b-add-soc-support.patch \
    file://0008-omega4-rv1103b-add-the-initial-support.patch \
    file://0009-tools-rkcommon-add-rv1106-support.patch \
    file://0010-pinctrl-rockchip-add-rv1106-support.patch \
    file://0011-arm-dts-add-the-rv1103-rv1106-devicetree-files.patch \
    file://0012-clk-rockchip-add-rv1106-clock-driver.patch \
    file://0013-rockchip-rv1106-add-soc-support.patch \
    file://0014-luckfox-pico-add-the-initial-support.patch \
    file://0015-rockchip-support-legacy-images-when-booting-from-ram.patch \
    file://0016-board-luckfox-add-the-picokvm.patch \
    file://0017-rockchip-bootrom-stay-out-of-maskrom-when-loaded-over-usb.patch \
    file://0018-board-luckfox-picokvm-return-to-maskrom-when-asked.patch \
"

DEPENDS += "rockchip-rkbin-rv1106 python3-dtc-native python3-pyelftools-native python3-setuptools-native"
inherit python3native

ONEKVM_UBOOT_BOARD = "PicoKVM"
ONEKVM_UBOOT_DEFCONFIG = "picokvm_defconfig"
ONEKVM_UBOOT_HOST_TEST = "board/luckfox/picokvm/boot_slot_test.c"
# Binman packs the DDR blob as TPL into idbloader.img and the maskrom usb471
# image.
ONEKVM_UBOOT_TARGETS = "all"
ONEKVM_UBOOT_MAKE_ARGS = "PYTHON=python3 ROCKCHIP_TPL=${RECIPE_SYSROOT}${datadir}/rkbin/rv1106_ddr_924MHz_v1.15.bin"
# FAT_WRITE counts the attempts of a slot on trial.
ONEKVM_UBOOT_REQUIRED_CONFIG = 'CONFIG_TARGET_PICOKVM_RV1106=y CONFIG_ROCKCHIP_MASKROM_IMAGE=y CONFIG_ENV_IS_NOWHERE=y \
    CONFIG_FIT=y CONFIG_FAT_WRITE=y CONFIG_BOOTCOMMAND="onekvm_picokvm_boot"'
ONEKVM_UBOOT_DEPLOY_FILES = "idbloader.img u-boot.img u-boot-rockchip.bin u-boot-rockchip-usb471.bin \
    u-boot-rockchip-usb472.bin u-boot u-boot.map spl/u-boot-spl .config"
