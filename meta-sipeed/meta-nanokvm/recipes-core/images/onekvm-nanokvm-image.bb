SUMMARY = "OneKVM NanoKVM read-only SD root filesystem"
DESCRIPTION = "Production SquashFS root for the SG2002 NanoKVM A/B SD layout"
LICENSE = "GPL-3.0-only"
PR = "r1"

require recipes-core/images/onekvm-image-common.inc
inherit onekvm-device-root

IMAGE_INSTALL:append = " iproute2 i2c-tools"
IMAGE_FSTYPES = "squashfs"
ONEKVM_ROOT_SLOT_BYTES = "134217728"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"

require recipes-core/images/onekvm-image.inc
require recipes-core/images/onekvm-low-memory-image.inc
