SUMMARY = "PicoKVM initramfs: boot screen, Recovery and slot root"
require recipes-core/images/onekvm-initramfs-image.inc
COMPATIBLE_MACHINE = "^onekvm-picokvm$"

# The shared Recovery hook runs from the PicoKVM init; it needs blockdev.
# fsck.fat repairs a boot partition left dirty by a power cut.
PACKAGE_INSTALL = "busybox base-passwd onekvm-picokvm-init onekvm-recovery-initramfs util-linux-blockdev dosfstools"
IMAGE_FSTYPES = "cpio.gz"
IMAGE_ROOTFS_SIZE = "8192"
NO_RECOMMENDATIONS = "1"

# The kernel opens /dev/console for /init before anything mounts devtmpfs.
ROOTFS_POSTPROCESS_COMMAND += "picokvm_initramfs_console; "
picokvm_initramfs_console() {
    install -d -m 0755 ${IMAGE_ROOTFS}/dev
    mknod -m 0600 ${IMAGE_ROOTFS}/dev/console c 5 1
}
