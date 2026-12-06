SUMMARY = "NanoKVM Go A/B SD and Wi-Fi NFS initramfs entrypoint"
require go-source.inc
require recipes-core/initramfs/onekvm-board-init.inc

RDEPENDS:${PN} = "onekvm-nanokvm-go-boot onekvm-boot-splash onekvm-storage-layout busybox attr util-linux-mount util-linux-sfdisk util-linux-partx f2fs-tools nfs-utils-mount kmod wpa-supplicant wpa-supplicant-cli onekvm-device-nanokvm-go-wireless-modules onekvm-device-nanokvm-go-wireless-firmware kernel-module-fb-st7789p3"
