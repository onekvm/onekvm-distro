SUMMARY = "NanoKVM Go initramfs with Wi-Fi NFS and hardware watchdog"
require recipes-core/images/onekvm-initramfs-image.inc
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"
# The shared Recovery hook runs from the Go init; it needs blockdev.
PACKAGE_INSTALL = "busybox base-passwd onekvm-nanokvm-go-init onekvm-recovery-initramfs util-linux-blockdev"
PACKAGE_INSTALL:append = "${@' onekvm-recovery-boot util-linux-blkid' if d.getVar('ONEKVM_RECOVERY_CONSOLE_INSTALL') == '1' else ''}"
IMAGE_FSTYPES = "cpio.gz"
IMAGE_ROOTFS_SIZE = "16384"
NO_RECOMMENDATIONS = "1"
