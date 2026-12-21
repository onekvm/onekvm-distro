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

PACKAGE_INSTALL:append = "${@' onekvm-root-verity' if d.getVar('ONEKVM_ROOT_VERITY') == '1' else ''}"

# Reject old board sources before producing an image that bypasses verification
# or drops the end of the protected payload on its first A-to-B copy.
ROOTFS_POSTPROCESS_COMMAND:append = "${@' onekvm_check_verity_init;' if d.getVar('ONEKVM_ROOT_VERITY') == '1' else ''}"
onekvm_check_verity_init() {
    test -x ${IMAGE_ROOTFS}${sbindir}/onekvm-root-verity || bbfatal "Missing root verity mapper"
    case "${MACHINE}" in
        onekvm-nanokvm|onekvm-nanokvm-pro)
            grep -q 'onekvm-root-verity size' ${IMAGE_ROOTFS}/init.d/15-nanokvm-firstboot ||
                bbfatal "Root verity needs the updated NanoKVM firstboot script" ;;
        onekvm-nanokvm-go|onekvm-picokvm)
            grep -q 'onekvm-root-verity open' ${IMAGE_ROOTFS}/init &&
            grep -q ONEKVM_VERITY_BYTES ${IMAGE_ROOTFS}${nonarch_libdir}/onekvm/carrier-expand.sh ||
                bbfatal "Root verity needs updated board init and carrier expansion scripts" ;;
    esac
}
