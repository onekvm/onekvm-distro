SUMMARY = "OneKVM NanoKVM Pro eMMC root filesystem"
DESCRIPTION = "Shared Pro read-only A/B userspace, persistence and Recovery for SD and eMMC."
LICENSE = "GPL-3.0-only"
PR = "r1"

require recipes-core/images/onekvm-image-common.inc
inherit onekvm-device-root

# AES is built into the Pro kernel. Keep its matching capability package in
# the baseline: old upgrade hosts cannot accept an empty supplemental IPK.
IMAGE_INSTALL:append = " iproute2 onekvm-kernel-module-crypto-aes"
IMAGE_FSTYPES = "${ONEKVM_ROOT_FSTYPE}"
# U-Boot loads the kernel from the FAT partition and RAUC bundles carry their
# own, so the kernel image that kernel-base recommends is never read here.
PACKAGE_EXCLUDE += "kernel-image-*"
# The Pro kernel reads EROFS without xattrs; the root carries none. zstd boots
# as fast as SquashFS gzip did or faster on a Pro Desk and leaves the most slot room
# among the fast choices; LZMA is smaller but delays Core by about 4 s.
ONEKVM_EROFS_ARGS ?= "-zzstd,level=15 -C65536 -Efragments,ztailpacking -x-1"
EXTRA_IMAGECMD:erofs = "${ONEKVM_EROFS_ARGS}"
# SquashFS zstd 19 with 1 MiB blocks is about 17% smaller than gzip at the same
# boot time on a Pro Desk; xz is smaller still but delays Core by 4 s or more.
EXTRA_IMAGECMD:squashfs = "-comp zstd -Xcompression-level 19 -b 1M"

# The image file stops at the end of this filesystem. Do not grow it to the
# whole 58G user area.
IMAGE_ROOTFS_SIZE = "524288"
IMAGE_ROOTFS_EXTRA_SPACE = "65536"

# /tmp stays on the overlay; the root carries the /boot mount point.
ONEKVM_FSTAB_TMP_SIZE = ""
ONEKVM_ROOT_MOUNT_POINTS = "/boot"
ONEKVM_ROOT_SLOT_BYTES = "134217728"

COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"

require recipes-core/images/onekvm-low-memory-image.inc
