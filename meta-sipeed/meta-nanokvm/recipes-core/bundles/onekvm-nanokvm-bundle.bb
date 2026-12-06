SUMMARY = "Signed OneKVM NanoKVM rootfs and FIT update"
PR = "r2"
require recipes-core/bundles/onekvm-rauc-bundle.inc

SRC_URI = "file://nanokvm-bundle-hook.sh"

RAUC_BUNDLE_COMPATIBLE = "OneKVM NanoKVM"
RAUC_BUNDLE_DESCRIPTION = "OneKVM NanoKVM A/B rootfs and kernel update"
RAUC_BUNDLE_SLOTS = "rootfs"
RAUC_SLOT_rootfs = "onekvm-nanokvm-image"
RAUC_SLOT_rootfs[fstype] = "squashfs"
RAUC_SLOT_rootfs[hooks] = "post-install"

RAUC_BUNDLE_HOOKS[file] = "nanokvm-bundle-hook.sh"
RAUC_BUNDLE_EXTRA_DEPENDS = "onekvm-nanokvm-boot-image onekvm-recovery"
RAUC_BUNDLE_EXTRA_FILES = " \
    onekvm-nanokvm-boot-a-${MACHINE}.itb \
    onekvm-nanokvm-boot-b-${MACHINE}.itb \
    onekvm-nanokvm-build-id \
    onekvm-recovery.zip \
"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"

# Match the small offline Recovery extractor. Rootfs compression is independent.
BUNDLE_ARGS += ' --mksquashfs-args="-comp gzip" '
