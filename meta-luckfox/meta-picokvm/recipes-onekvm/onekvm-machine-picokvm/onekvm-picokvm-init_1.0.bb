SUMMARY = "PicoKVM initramfs entrypoint, boot screen and boot bar"
require picokvm-source.inc
require recipes-core/initramfs/onekvm-board-init.inc

ONEKVM_BOOT_SPLASH_ASSETS = "${S}/boot-splash/assets.h"
ONEKVM_BOOT_SPLASH_CFLAGS = "-std=c11 -Wall -Wextra -Werror"
RDEPENDS:${PN} = "busybox attr onekvm-boot-splash"
