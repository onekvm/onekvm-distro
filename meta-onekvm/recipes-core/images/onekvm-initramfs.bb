SUMMARY = "Minimal OneKVM initramfs for a read-only SquashFS root"
PR = "r1"
require recipes-core/images/onekvm-initramfs-image.inc

PACKAGE_INSTALL = "\
    initramfs-framework-base \
    onekvm-initramfs-partlabel \
    initramfs-module-rootfs \
    initramfs-module-overlayroot \
    ${VIRTUAL-RUNTIME_base-utils} \
    base-passwd \
    attr \
"

IMAGE_FSTYPES = "${INITRAMFS_FSTYPES}"
IMAGE_ROOTFS_SIZE = "8192"
