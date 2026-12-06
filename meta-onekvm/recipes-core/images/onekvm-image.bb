SUMMARY = "Minimal OneKVM OpenEmbedded migration image"
DESCRIPTION = "Read-only OneKVM root image; board layers add their boot media"
LICENSE = "MIT"
PR = "r1"

require onekvm-image-common.inc

IMAGE_FEATURES += "read-only-rootfs"
IMAGE_FSTYPES = "squashfs"
