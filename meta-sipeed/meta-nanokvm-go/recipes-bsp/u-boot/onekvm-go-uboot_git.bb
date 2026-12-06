SUMMARY = "NanoKVM Go mainline U-Boot booting A/B slot FITs from the SD card"
LICENSE = "GPL-2.0-or-later"
LIC_FILES_CHKSUM = "file://Licenses/README;md5=2ca5f2c35c8cc335f0a19756634782f1"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
require recipes-bsp/u-boot/onekvm-u-boot-ax620e.inc

SRC_URI += " \
    file://0005-board-sipeed-add-the-nanokvm-go.patch \
    file://0006-board-nanokvm-go-show-the-boot-logo-and-keep-it-in-linux.patch \
    file://0007-board-nanokvm-go-boot-the-a-b-slot-from-fit-images.patch \
    file://0008-board-nanokvm-go-add-a-host-test-for-the-boot-slot-parser.patch \
    file://0009-doc-nanokvm-go-note-that-fit-signatures-are-not-checked.patch \
    file://0010-board-nanokvm-go-keep-u-boot-clear-of-the-kernel-s-no-map-regions.patch \
    file://0011-board-nanokvm-go-read-the-sd-card-at-50-mhz-with-sdma.patch \
    file://0012-doc-nanokvm-go-show-how-to-stop-the-watchdog-at-the-prompt.patch \
    file://0013-board-nanokvm-go-boot-without-delay-recover-from-the-prompt.patch \
    file://0014-board-nanokvm-go-accept-a-slot-dt-that-is-not-8-byte-aligned.patch \
    file://0015-board-nanokvm-go-boot-an-updated-slot-on-trial-and-fall-back.patch \
    file://0016-board-nanokvm-go-append-linux-arguments-from-uenv-txt.patch \
"

ONEKVM_UBOOT_BOARD = "NanoKVM Go"
ONEKVM_UBOOT_DEFCONFIG = "nanokvm_go_defconfig"
ONEKVM_UBOOT_HOST_TEST = "board/sipeed/nanokvm-go/boot_slot_test.c"
# The SPL enters U-Boot in place at 0x44000400 after its 1 KiB header.
# FAT_WRITE counts the attempts of a slot on trial.
ONEKVM_UBOOT_REQUIRED_CONFIG = "CONFIG_TARGET_NANOKVM_GO=y CONFIG_TEXT_BASE=0x44000400 CONFIG_SKIP_RELOCATE=y \
    CONFIG_ENV_IS_NOWHERE=y CONFIG_WDT_AXERA=y CONFIG_FIT=y CONFIG_FAT_WRITE=y"
ONEKVM_UBOOT_DEPLOY_SUBDIR = "onekvm-go-firmware"
