# Bind the actual root image to the DTB that travels with its boot slot.
# Never modify a kernel deploy artifact in place.
DEPENDS:append = "${@' dtc-native' if d.getVar('ONEKVM_ROOT_VERITY') == '1' else ''}"
ONEKVM_VERITY_ROOT ?= "${MACHINE}-image"
ONEKVM_VERITY_META = "${DEPLOY_DIR_IMAGE}/${ONEKVM_VERITY_ROOT}-${MACHINE}.rootfs.${ONEKVM_ROOT_FSTYPE}.verity"

onekvm_verity_dtb() {
    if [ "${ONEKVM_ROOT_VERITY}" = 1 ]; then
        descriptor=$(cat "${ONEKVM_VERITY_META}") || bbfatal "Missing root verity descriptor"
        fdtput -t s "$1" / onekvm,root-verity "$descriptor" ||
            bbfatal "Cannot bind the root hash to $1"
    fi
}
