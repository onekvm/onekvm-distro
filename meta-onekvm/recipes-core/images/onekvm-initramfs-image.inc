# Settings every OneKVM initramfs image shares: only the packages the recipe
# lists in PACKAGE_INSTALL, no image features, locales or kernel image. The
# recipe sets the size and compression.
LICENSE = "GPL-3.0-only"

inherit image

IMAGE_FEATURES = ""
IMAGE_LINGUAS = ""
IMAGE_NAME_SUFFIX = ""
IMAGE_ROOTFS_EXTRA_SPACE = "0"
PACKAGE_EXCLUDE = "kernel-image-*"
