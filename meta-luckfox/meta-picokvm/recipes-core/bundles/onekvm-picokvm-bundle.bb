SUMMARY = "Signed PicoKVM A/B root and boot image update"
require recipes-core/bundles/onekvm-rauc-bundle.inc
SRC_URI = "file://picokvm-bundle-hook.sh"
RAUC_BUNDLE_COMPATIBLE = "OneKVM PicoKVM"
RAUC_BUNDLE_DESCRIPTION = "PicoKVM kernel, initramfs and root update"
RAUC_BUNDLE_SLOTS = "rootfs"
RAUC_SLOT_rootfs = "onekvm-picokvm-image"
RAUC_SLOT_rootfs[fstype] = "squashfs"
RAUC_SLOT_rootfs[hooks] = "post-install"
RAUC_BUNDLE_HOOKS[file] = "picokvm-bundle-hook.sh"
RAUC_BUNDLE_HOOKS[hooks] = "install-check"
RAUC_BUNDLE_EXTRA_DEPENDS = "onekvm-picokvm-boot-image"
RAUC_BUNDLE_EXTRA_FILES = "onekvm-picokvm-boot-onekvm-picokvm.img onekvm-picokvm-build-id"
COMPATIBLE_MACHINE = "^onekvm-picokvm$"

# RAUC mounts the bundle with the kernel's SquashFS zlib support.
BUNDLE_ARGS += ' --mksquashfs-args="-comp gzip" '
