SUMMARY = "Signed NanoKVM Go A/B root and boot image update"
require recipes-core/bundles/onekvm-rauc-bundle.inc
SRC_URI = "file://go-bundle-hook.sh"
RAUC_BUNDLE_COMPATIBLE = "OneKVM NanoKVM Go"
RAUC_BUNDLE_DESCRIPTION = "NanoKVM Go kernel, initramfs and root update"
RAUC_BUNDLE_SLOTS = "rootfs"
RAUC_SLOT_rootfs = "onekvm-nanokvm-go-image"
RAUC_SLOT_rootfs[fstype] = "${ONEKVM_ROOT_FSTYPE}"
RAUC_SLOT_rootfs[hooks] = "post-install"
RAUC_BUNDLE_HOOKS[file] = "go-bundle-hook.sh"
RAUC_BUNDLE_HOOKS[hooks] = "install-check"
RAUC_BUNDLE_EXTRA_DEPENDS = "onekvm-nanokvm-go-boot-image"
RAUC_BUNDLE_EXTRA_FILES = "onekvm-go-boot/boot.itb onekvm-go-boot/build-id"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"

# The Go kernel reads SquashFS only with zlib; RAUC mounts the bundle itself.
BUNDLE_ARGS += ' --mksquashfs-args="-comp gzip" '
