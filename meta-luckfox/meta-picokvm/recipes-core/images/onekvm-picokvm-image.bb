SUMMARY = "OneKVM PicoKVM read-only A/B root filesystem"
DESCRIPTION = "SquashFS root for the Luckfox PicoKVM stock SD slots (system_a/b)"
LICENSE = "GPL-3.0-only"
PR = "r1"

require recipes-core/images/onekvm-image-common.inc
inherit onekvm-device-root

IMAGE_INSTALL:append = " iproute2 onekvm-device-screen-display"
# The initramfs mounts the slot read-only below an overlay whose upper is on
# userdata, so /data and every later change stay on userdata.
IMAGE_FSTYPES = "squashfs"
# The 256 MiB root slots of the SD layout (storage-layout picokvm-sd).
ONEKVM_ROOT_SLOT_BYTES = "268435456"
ONEKVM_ROOT_MOUNT_POINTS = "/mnt/.rofs /media/userdata"

COMPATIBLE_MACHINE = "^onekvm-picokvm$"

require recipes-core/images/onekvm-image.inc
require recipes-core/images/onekvm-low-memory-image.inc
