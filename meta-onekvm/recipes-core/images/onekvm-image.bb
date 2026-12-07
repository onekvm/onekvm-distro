SUMMARY = "Minimal OneKVM OpenEmbedded migration image"
DESCRIPTION = "Read-only OneKVM root image; board layers add their boot media"
LICENSE = "GPL-3.0-only"
PR = "r1"

require onekvm-image-common.inc

IMAGE_FEATURES += "read-only-rootfs"
IMAGE_FSTYPES = "squashfs"
