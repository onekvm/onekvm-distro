SUMMARY = "OneKVM PicoKVM A/B SD install image"
DESCRIPTION = "MBR, the mainline SPL and U-Boot, the used part of the 128 MiB \
FAT boot partition with slot A's FIT and recovery.zip, and root A at its \
installed offset (onekvm-build-storage-image.py, profile picokvm-sd). The \
first boot completes the A/B layout, copies root A and slot A's FIT to slot B \
and creates userdata, which holds the root overlay, /data and /mnt/storage, \
on a new card."
# The SPL image carries the Rockchip DDR blob.
LICENSE = "GPL-3.0-only & CLOSED"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit deploy nopackages python3native

# The rootfs is an image output, not a reusable sysroot. Recompose from the
# current root slot and slot FIT instead of restoring an older complete disk.
do_compile[nostamp] = "1"
SSTATE_SKIP_CREATION:task-deploy = "1"
DEPENDS = "dosfstools-native mtools-native coreutils-native"
S = "${UNPACKDIR}"
B = "${WORKDIR}/build"
do_configure[noexec] = "1"
do_install[noexec] = "1"
do_compile[depends] += " \
    onekvm-picokvm-image:do_image_complete \
    onekvm-picokvm-boot-image:do_deploy \
    onekvm-picokvm-uboot:do_deploy \
    onekvm-recovery:do_deploy \
    onekvm-storage-layout:do_deploy \
"

do_compile() {
    build_id=$(cat ${DEPLOY_DIR_IMAGE}/onekvm-picokvm-build-id)
    case "$build_id" in
        ''|*[!A-Za-z0-9._-]*)
            bbfatal "invalid build id: $build_id"
            ;;
    esac
    loader=${DEPLOY_DIR_IMAGE}/onekvm-picokvm-uboot
    fit=${DEPLOY_DIR_IMAGE}/onekvm-picokvm-boot-${MACHINE}.img
    rootfs=${DEPLOY_DIR_IMAGE}/onekvm-picokvm-image-${MACHINE}.rootfs.squashfs
    recovery=${DEPLOY_DIR_IMAGE}/onekvm-recovery.zip
    # U-Boot reads the FIT to 0x02000000 and bootm loads the DT to 0x08300000:
    # at most 0x06300000 bytes.
    [ "$(stat -L -c %s $fit)" -le 103809024 ] || bbfatal "the slot FIT is too large"
    rm -rf ${B}/out ${B}/fat
    mkdir -p ${B}/out ${B}/fat
    # The whole installed boot partition: FAT32, 128 MiB, hidden sectors =
    # its start. The image carries only its used part.
    boot=${B}/fat/boot.vfat
    truncate -s 128M $boot
    mkfs.vfat --invariant -F 32 -h 32768 -n ONEKVMBOOT $boot >/dev/null
    printf 'A\n' >${B}/fat/boot-slot
    printf 'picokvm-sd\n' >${B}/fat/image-format
    printf '%s\n' "$build_id" >${B}/fat/build-id
    printf 'The first boot from slot A copies root A and boot-a.itb to slot B.\n' >${B}/fat/install-b
    for pair in "$fit boot-a.itb" "${B}/fat/boot-slot boot-slot" "$recovery recovery.zip" \
        "${B}/fat/image-format image-format" "${B}/fat/build-id build-id"; do
        set -- $pair
        mcopy -i $boot $1 ::$2
    done
    mmd -i $boot ::onekvm
    mcopy -i $boot ${B}/fat/install-b ::onekvm/install-b
    for pair in "$fit boot-a.itb" "$recovery recovery.zip"; do
        set -- $pair
        mtype -i $boot ::$2 | cmp -s - $1 || bbfatal "FAT copy differs: $2"
    done
    name=onekvm-picokvm-sd-$build_id.img
    # idbloader at sector 64 and u-boot.img at sector 16384, before p1.
    ${PYTHON} ${DEPLOY_DIR_IMAGE}/onekvm-build-storage-image.py ${ONEKVM_VERITY_ARG} --profile picokvm-sd \
        --boot $boot --rootfs $rootfs --output ${B}/out/$name --build-id $build_id \
        --raw $loader/idbloader.img@32768 --raw $loader/u-boot.img@8388608
    cat >>${B}/out/$name.manifest <<EOF
fit_sha256=$(sha256sum $fit | cut -d' ' -f1)
recovery_sha256=$(sha256sum $recovery | cut -d' ' -f1)
EOF
    rm -rf ${B}/fat
}

do_deploy() {
    install -d ${DEPLOYDIR}
    cp --sparse=always ${B}/out/* ${DEPLOYDIR}/
    cd ${DEPLOYDIR}
    name=$(basename ${B}/out/*.img)
    ln -snf $name onekvm-picokvm-sd.img
    ln -snf $name.sha256 onekvm-picokvm-sd.img.sha256
    ln -snf $name.manifest onekvm-picokvm-sd.img.manifest
}
addtask deploy after do_compile before do_build
