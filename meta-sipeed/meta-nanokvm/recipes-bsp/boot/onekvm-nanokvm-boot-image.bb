SUMMARY = "OneKVM NanoKVM A/B FIT boot images"
LICENSE = "GPL-3.0-only"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

FILESEXTRAPATHS:prepend := "${THISDIR}/${BPN}:"

SRC_URI = " \
    file://oe-nanokvm-fit-image.sh \
"
S = "${UNPACKDIR}"

inherit deploy

DEPENDS = "u-boot-tools-native dtc-native lz4-native"
do_deploy[depends] += "onekvm-initramfs:do_image_complete"
do_deploy[depends] += "virtual/kernel:do_deploy"
do_deploy[depends] += "u-boot-tools-native:do_populate_sysroot dtc-native:do_populate_sysroot lz4-native:do_populate_sysroot"
do_deploy[vardeps] += "ONEKVM_BUILD_ID ONEKVM_LAZY_CMA_POOL_MIB"
# The DTB rewrite tool comes from the lazy CMA module recipe's deploy.
do_deploy[depends] += "${@'onekvm-device-nanokvm-kernel-module-lazy-cma:do_deploy' if (d.getVar('ONEKVM_LAZY_CMA_POOL_MIB') or '0') != '0' else ''}"

do_compile[noexec] = "1"
do_install[noexec] = "1"

inherit onekvm-verity-dtb
do_deploy[depends] += "${@d.getVar('ONEKVM_VERITY_ROOT') + ':do_image_complete' if d.getVar('ONEKVM_ROOT_VERITY') == '1' else ''}"

do_deploy() {
    install -d ${DEPLOYDIR}

    kernel=${DEPLOY_DIR_IMAGE}/Image
    dtb=${DEPLOY_DIR_IMAGE}/sg2002_licheervnano_sd.dtb
    initramfs=${DEPLOY_DIR_IMAGE}/onekvm-initramfs-${MACHINE}.${INITRAMFS_FSTYPES}

    # Lend the video/NPU carveout to Linux as a reusable CMA pool.  The tool
    # fails the build if the kernel layout no longer matches.
    if [ "${ONEKVM_LAZY_CMA_POOL_MIB}" != "0" ]; then
        python3 ${DEPLOY_DIR_IMAGE}/onekvm-lazy-cma-dtb.py \
            --pool-mib ${ONEKVM_LAZY_CMA_POOL_MIB} \
            "$dtb" ${WORKDIR}/sg2002_licheervnano_sd-lazy-cma.dtb
        dtb=${WORKDIR}/sg2002_licheervnano_sd-lazy-cma.dtb
    fi

    if [ "${ONEKVM_ROOT_VERITY}" = 1 ]; then
        cp "$dtb" ${WORKDIR}/slot.dtb
        dtb=${WORKDIR}/slot.dtb
        onekvm_verity_dtb "$dtb"
    fi

    MKIMAGE=${STAGING_BINDIR_NATIVE}/mkimage \
    DUMPIMAGE=${STAGING_BINDIR_NATIVE}/dumpimage \
    DTC=${STAGING_BINDIR_NATIVE}/dtc \
    LZ4_BIN=${STAGING_BINDIR_NATIVE}/lz4 \
        ${UNPACKDIR}/oe-nanokvm-fit-image.sh \
        ${DEPLOYDIR}/onekvm-nanokvm-boot-a-${MACHINE}.itb \
        "$kernel" "$initramfs" "$dtb" A 4f4b564d-02 "${ONEKVM_BUILD_ID}"

    MKIMAGE=${STAGING_BINDIR_NATIVE}/mkimage \
    DUMPIMAGE=${STAGING_BINDIR_NATIVE}/dumpimage \
    DTC=${STAGING_BINDIR_NATIVE}/dtc \
    LZ4_BIN=${STAGING_BINDIR_NATIVE}/lz4 \
        ${UNPACKDIR}/oe-nanokvm-fit-image.sh \
        ${DEPLOYDIR}/onekvm-nanokvm-boot-b-${MACHINE}.itb \
        "$kernel" "$initramfs" "$dtb" B 4f4b564d-03 "${ONEKVM_BUILD_ID}"

    printf '%s\n' "${ONEKVM_BUILD_ID}" \
        >${DEPLOYDIR}/onekvm-nanokvm-build-id
}

addtask deploy after do_unpack before do_build

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
