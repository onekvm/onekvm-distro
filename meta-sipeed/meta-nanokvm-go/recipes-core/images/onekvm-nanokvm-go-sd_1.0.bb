SUMMARY = "NanoKVM Go A/B SD image with Go AArch64 SPL, BL31 and U-Boot"
DESCRIPTION = "SD card image that grows to the A/B layout on first boot"
LICENSE = "GPL-3.0-only & CLOSED"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"
inherit deploy python3native
# The rootfs is an image output, not a reusable sysroot. Recompose from the
# current root slot and slot FIT instead of restoring an older complete disk.
do_compile[nostamp] = "1"
SSTATE_SKIP_CREATION:task-deploy = "1"
DEPENDS = "dosfstools-native mtools-native coreutils-native squashfs-tools-native"
B = "${WORKDIR}/build"
do_fetch[noexec] = "1"
do_unpack[noexec] = "1"
do_configure[noexec] = "1"

# Linux arguments U-Boot appends from uEnv.txt on the boot FAT. Users edit
# that file; updates never replace it.
ONEKVM_GO_EXTRA_BOOTARGS ?= "systemd.show_status=error"

do_compile[depends] += "onekvm-nanokvm-go-image:do_image_complete onekvm-nanokvm-go-boot-image:do_deploy \
    onekvm-nanokvm-go-firmware:do_deploy onekvm-storage-layout:do_deploy onekvm-machine-nanokvm-go:do_deploy"
do_compile[vardeps] += "ONEKVM_GO_EXTRA_BOOTARGS"
do_compile() {
    rootfs=${DEPLOY_DIR_IMAGE}/onekvm-nanokvm-go-image-${MACHINE}.rootfs.${ONEKVM_ROOT_FSTYPE}
    build_id=$(cat ${DEPLOY_DIR_IMAGE}/onekvm-go-boot/build-id)
    case "$build_id" in
        ''|*[!A-Za-z0-9._-]*) bbfatal "invalid Go build ID: $build_id" ;;
    esac
    # Slot health compares the FIT's build ID with the root's.
    test "$(unsquashfs -processors 1 -cat "$rootfs" usr/share/onekvm/build-id 2>/dev/null)" = "$build_id" ||
        bbfatal "the Go root and boot images come from different builds"
    policy_flag=
    if unsquashfs -processors 1 -cat "$rootfs" usr/share/onekvm/network-policy-v1 >/dev/null 2>&1 &&
       unsquashfs -processors 1 -cat "$rootfs" usr/share/onekvm/extension-network-policy-v1 >/dev/null 2>&1; then
        policy_flag=--network-policy
    fi
    rm -f ${B}/onekvm-nanokvm-go-sd.img ${B}/onekvm-nanokvm-go-sd.img.manifest
    ${PYTHON} ${DEPLOY_DIR_IMAGE}/onekvm-go-scripts/build-sd.py $policy_flag ${ONEKVM_VERITY_ARG} \
        --firmware ${DEPLOY_DIR_IMAGE}/onekvm-go-firmware-boot --boot ${DEPLOY_DIR_IMAGE}/onekvm-go-boot \
        --rootfs "$rootfs" --image-builder ${DEPLOY_DIR_IMAGE}/onekvm-build-storage-image.py \
        --build-id "$build_id" --extra-bootargs "${ONEKVM_GO_EXTRA_BOOTARGS}" \
        --output ${B}/onekvm-nanokvm-go-sd.img
}
do_deploy() {
    install -d ${DEPLOYDIR}
    cp --sparse=always ${B}/onekvm-nanokvm-go-sd.img ${DEPLOYDIR}/
    install -m 0644 ${B}/onekvm-nanokvm-go-sd.img.manifest ${DEPLOYDIR}/
    cd ${DEPLOYDIR}
    sha256sum onekvm-nanokvm-go-sd.img >onekvm-nanokvm-go-sd.img.sha256
}
addtask deploy after do_compile before do_build
