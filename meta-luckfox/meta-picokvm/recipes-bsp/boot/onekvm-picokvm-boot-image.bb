SUMMARY = "OneKVM PicoKVM Rockchip FIT boot image"
LICENSE = "GPL-3.0-only"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

FILESEXTRAPATHS:prepend := "${THISDIR}/${BPN}:"

SRC_URI = " \
    file://oe-picokvm-fit-image.sh \
"
S = "${UNPACKDIR}"

inherit deploy

DEPENDS = "u-boot-tools-native dtc-native python3-native"
do_deploy[depends] += "virtual/kernel:do_deploy virtual/kernel:do_shared_workdir"
do_deploy[depends] += "u-boot-tools-native:do_populate_sysroot dtc-native:do_populate_sysroot python3-native:do_populate_sysroot"
do_deploy[vardeps] += "ONEKVM_BUILD_ID"

do_compile[noexec] = "1"
do_install[noexec] = "1"

inherit onekvm-verity-dtb
do_deploy[depends] += "${@d.getVar('ONEKVM_VERITY_ROOT') + ':do_image_complete' if d.getVar('ONEKVM_ROOT_VERITY') == '1' else ''}"

do_deploy() {
    install -d ${DEPLOYDIR}

    # The Image with the initramfs (INITRAMFS_IMAGE_BUNDLE).
    kernel=${DEPLOY_DIR_IMAGE}/${KERNEL_IMAGETYPE}-initramfs-${MACHINE}.bin
    dtb=${DEPLOY_DIR_IMAGE}/rv1106-luckfox-pico.dtb
    if [ "${ONEKVM_ROOT_VERITY}" = 1 ]; then
        cp "$dtb" ${WORKDIR}/slot.dtb
        dtb=${WORKDIR}/slot.dtb
        onekvm_verity_dtb "$dtb"
    fi

    # System.map and .config give the address the Image is linked for.
    KERNEL_BUILDDIR=${STAGING_KERNEL_BUILDDIR} \
    MKIMAGE=${STAGING_BINDIR_NATIVE}/mkimage \
    DTC=${STAGING_BINDIR_NATIVE}/dtc \
    PYTHON=${STAGING_BINDIR_NATIVE}/python3-native/python3 \
        sh ${UNPACKDIR}/oe-picokvm-fit-image.sh \
        ${DEPLOYDIR}/onekvm-picokvm-boot-${MACHINE}.img \
        "$kernel" "$dtb" "${ONEKVM_BUILD_ID}"

    printf '%s\n' "${ONEKVM_BUILD_ID}" \
        >${DEPLOYDIR}/onekvm-picokvm-build-id
}

addtask deploy after do_unpack before do_build

COMPATIBLE_MACHINE = "^onekvm-picokvm$"
