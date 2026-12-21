# Wic and the grouped RAUC bundle need boot files bound to this exact
# SquashFS instance. Build them in IMGDEPLOYDIR before Wic reads the slots.
ONEKVM_ROOT_SLOT_BYTES = "${@int(d.getVar('ONEKVM_ROOTFS_SLOT_SIZE').removesuffix('M')) * 1048576}"
do_image_wic[prefuncs] += "onekvm_make_boot_slots"
do_image_wic[depends] += "\
    virtual/kernel:do_deploy \
    ${INITRAMFS_IMAGE}:do_image_complete \
    e2fsprogs-native:do_populate_sysroot \
    cpio-native:do_populate_sysroot gzip-native:do_populate_sysroot \
"

onekvm_make_boot_slots() {
    slot_dir=${WORKDIR}/boot-slot
    generic=${WORKDIR}/onekvm-boot-image.ext4

    rm -rf "$slot_dir"
    install -d "$slot_dir/dtb"
    install -m 0644 ${DEPLOY_DIR_IMAGE}/${KERNEL_IMAGETYPE} "$slot_dir/bzImage"
    install -m 0644 \
        ${DEPLOY_DIR_IMAGE}/${INITRAMFS_IMAGE}-${MACHINE}.cpio.gz \
        "$slot_dir/initramfs.cpio.gz"
    if [ "${ONEKVM_ROOT_VERITY}" = 1 ]; then
        # Linux accepts concatenated initramfs archives. Keep the descriptor
        # with the boot slot even when an older GRUB config selects it.
        install -Dm0644 "${IMGDEPLOYDIR}/${IMAGE_LINK_NAME}.squashfs.verity" \
            "${WORKDIR}/verity/etc/onekvm-root-verity"
        (cd "${WORKDIR}/verity" && printf '%s\n' etc/onekvm-root-verity | \
            cpio -o -H newc --owner 0:0 >"${T}/verity.cpio")
        gzip -n -c "${T}/verity.cpio" >>"$slot_dir/initramfs.cpio.gz"
    fi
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

    install -m 0644 "$generic" ${IMGDEPLOYDIR}/onekvm-boot-image-${MACHINE}.ext4

    cp "$generic" ${IMGDEPLOYDIR}/onekvm-boot-a-${MACHINE}.ext4
    tune2fs -U 6f6e656b-766d-4000-8000-00000000000a \
        -L boot_a ${IMGDEPLOYDIR}/onekvm-boot-a-${MACHINE}.ext4

    cp "$generic" ${IMGDEPLOYDIR}/onekvm-boot-b-${MACHINE}.ext4
    tune2fs -U 6f6e656b-766d-4000-8000-00000000000b \
        -L boot_b ${IMGDEPLOYDIR}/onekvm-boot-b-${MACHINE}.ext4
}
