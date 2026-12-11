SUMMARY = "OneKVM NanoKVM Go read-only A/B root filesystem"
LICENSE = "GPL-3.0-only"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"
require recipes-core/images/onekvm-image-common.inc
require recipes-core/images/onekvm-low-memory-image.inc
inherit onekvm-device-root
IMAGE_FSTYPES = "${ONEKVM_ROOT_FSTYPE} tar.zst"
# zstd 19 with 512 KiB blocks is about 14% smaller than gzip at the same boot
# time on a Go. 1 MiB blocks delay boot by about 2.6 s there.
EXTRA_IMAGECMD:squashfs = "-comp zstd -Xcompression-level 19 -b 512K"
# U-Boot loads the kernel from the FAT partition and RAUC bundles carry their
# own, so the kernel image that kernel-base recommends is never read here.
PACKAGE_EXCLUDE += "kernel-image-*"

# The initramfs mounts the slot below an overlay on userdata. U-Boot loads
# kernel and DTB from the FAT partition, so the root carries no boot images.
ONEKVM_FSTAB_BOOT = "/dev/mmcblk1p1 /boot vfat defaults,noatime,nofail,fmask=0177,dmask=0077 0 2"
ONEKVM_FSTAB_TMP_SIZE = ""
ONEKVM_ROOT_MOUNT_POINTS = "/boot /mnt/.rofs /media/userdata"
ONEKVM_ROOT_SLOT_BYTES = "134217728"
