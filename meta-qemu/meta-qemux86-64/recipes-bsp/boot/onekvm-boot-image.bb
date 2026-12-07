SUMMARY = "OneKVM kernel, initramfs and DTB boot-slot image"
LICENSE = "GPL-3.0-only"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

inherit deploy nopackages

ONEKVM_BOOT_SLOT_SIZE ?= "64M"

INHIBIT_DEFAULT_DEPS = "1"
S = "${UNPACKDIR}"

do_compile[noexec] = "1"
do_install[noexec] = "1"
deltask do_populate_sysroot

do_deploy[depends] += "\
    virtual/kernel:do_deploy \
    ${INITRAMFS_IMAGE}:do_image_complete \
    e2fsprogs-native:do_populate_sysroot \
"

do_deploy() {
    slot_dir=${WORKDIR}/boot-slot
    generic=${WORKDIR}/onekvm-boot-image.ext4

    rm -rf "$slot_dir"
    install -d "$slot_dir/dtb"
    install -m 0644 ${DEPLOY_DIR_IMAGE}/${KERNEL_IMAGETYPE} "$slot_dir/bzImage"
    install -m 0644 \
        ${DEPLOY_DIR_IMAGE}/${INITRAMFS_IMAGE}-${MACHINE}.cpio.gz \
        "$slot_dir/initramfs.cpio.gz"
    printf 'set onekvm_build_id=%s\n' "${ONEKVM_BUILD_ID}" >"$slot_dir/slot.cfg"
    printf '%s\n' "${ONEKVM_BUILD_ID}" >"$slot_dir/build-id"

    for dtb in ${KERNEL_DEVICETREE}; do
        dtb_name=$(basename "$dtb")
        install -m 0644 ${DEPLOY_DIR_IMAGE}/$dtb_name "$slot_dir/dtb/$dtb_name"
    done

    rm -f "$generic"
    dd if=/dev/zero of="$generic" bs=1M count=${@d.getVar('ONEKVM_BOOT_SLOT_SIZE').removesuffix('M')}
    mkfs.ext4 -F -L onekvm_boot \
        -U 6f6e656b-766d-4000-8000-000000000000 \
        -d "$slot_dir" "$generic"

    install -m 0644 "$generic" ${DEPLOYDIR}/onekvm-boot-image-${MACHINE}.ext4

    cp "$generic" ${DEPLOYDIR}/onekvm-boot-a-${MACHINE}.ext4
    tune2fs -U 6f6e656b-766d-4000-8000-00000000000a \
        -L boot_a ${DEPLOYDIR}/onekvm-boot-a-${MACHINE}.ext4

    cp "$generic" ${DEPLOYDIR}/onekvm-boot-b-${MACHINE}.ext4
    tune2fs -U 6f6e656b-766d-4000-8000-00000000000b \
        -L boot_b ${DEPLOYDIR}/onekvm-boot-b-${MACHINE}.ext4
}

do_deploy[cleandirs] += "${WORKDIR}/boot-slot"
addtask deploy after do_compile before do_build

COMPATIBLE_MACHINE = "^onekvm-qemux86-64$"
