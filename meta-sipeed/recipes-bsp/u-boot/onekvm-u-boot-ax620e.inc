require recipes-bsp/u-boot/onekvm-u-boot-board.inc

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# AX620E SoC support shared by NanoKVM Go and NanoKVM Pro. Each board recipe
# adds its own patches.
SRC_URI += " \
    file://0001-arm-axera-add-the-ax620e-soc-family.patch \
    file://0002-gpio-add-the-axera-ax620e-gpio-driver.patch \
    file://0003-watchdog-add-the-axera-ax620e-watchdog-driver.patch \
    file://0004-mmc-sdhci-cadence-support-the-axera-ax620e-sd-controller.patch \
"

# The SPL loads U-Boot after its 1 KiB header into a 2 MiB window and enters
# it in place; its watchdog is never serviced in the background.
ONEKVM_UBOOT_MAX_SIZE = "2096128"
ONEKVM_UBOOT_FORBIDDEN_CONFIG = "CONFIG_WATCHDOG=y CONFIG_WATCHDOG_AUTOSTART=y"
