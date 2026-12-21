SUMMARY = "Signed NanoKVM Pro SD A/B rootfs and kernel update"
require recipes-core/bundles/onekvm-rauc-bundle.inc
SRC_URI = "file://pro-sd-bundle-hook.sh"
RAUC_BUNDLE_COMPATIBLE = "OneKVM NanoKVM Pro"
RAUC_BUNDLE_DESCRIPTION = "NanoKVM Pro SD grouped kernel, initramfs and rootfs update"
RAUC_BUNDLE_SLOTS = "rootfs"
RAUC_SLOT_rootfs = "onekvm-nanokvm-pro-sd-image"
RAUC_SLOT_rootfs[fstype] = "${ONEKVM_ROOT_FSTYPE}"
# RAUC maps no image type to .erofs; slots are raw partitions either way.
RAUC_SLOT_rootfs[imagetype] = "raw"
RAUC_SLOT_rootfs[hooks] = "post-install"
RAUC_BUNDLE_HOOKS[file] = "pro-sd-bundle-hook.sh"
RAUC_BUNDLE_HOOKS[hooks] = "install-check"
RAUC_BUNDLE_EXTRA_DEPENDS = "onekvm-nanokvm-pro-sd-boot onekvm-recovery"
RAUC_BUNDLE_EXTRA_FILES = "pro-sd-Image pro-sd.dtb pro-sd-initramfs.uimg pro-sd-boot-a.scr pro-sd-boot-b.scr pro-emmc-boot-a.scr pro-emmc-boot-b.scr pro-sd-build-id onekvm-recovery.zip"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"

# Match the small offline Recovery extractor. Rootfs compression is independent.
BUNDLE_ARGS += ' --mksquashfs-args="-comp gzip" '

inherit onekvm-verity-dtb
ONEKVM_VERITY_ROOT = "${RAUC_SLOT_rootfs}"

python do_configure:append() {
    import os
    if d.getVar('ONEKVM_ROOT_VERITY') == '1':
        onekvm.verity.bind_dtb(os.path.join(d.getVar('BUNDLE_DIR'), 'pro-sd.dtb'),
                               d.getVar('ONEKVM_VERITY_META'))
}
