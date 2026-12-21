SUMMARY = "Signed grouped OneKVM boot and rootfs update"
PR = "r1"
require recipes-core/bundles/onekvm-rauc-bundle.inc

SRC_URI = "file://bundle-hook.sh"

RAUC_BUNDLE_COMPATIBLE = "OneKVM x86_64"
RAUC_BUNDLE_DESCRIPTION = "OneKVM grouped kernel and SquashFS update"
RAUC_BUNDLE_SLOTS = "rootfs boot"

RAUC_SLOT_rootfs = "onekvm-image"
RAUC_SLOT_rootfs[fstype] = "squashfs"

RAUC_SLOT_boot = "onekvm-image"
RAUC_SLOT_boot[depends] = "onekvm-image:do_image_complete"
RAUC_SLOT_boot[type] = "boot"
RAUC_SLOT_boot[file] = "onekvm-boot-image-${MACHINE}.ext4"
RAUC_SLOT_boot[hooks] = "post-install"

RAUC_BUNDLE_HOOKS[file] = "bundle-hook.sh"

COMPATIBLE_MACHINE = "^onekvm-qemux86-64$"
