# The x86-64 test machine boots a qcow2 disk with GRUB under OVMF.
IMAGE_FSTYPES = "squashfs wic.qcow2"

IMAGE_EFI_BOOT_FILES = "onekvm-grubenv;EFI/BOOT/grubenv"
WKS_FILE_DEPENDS += "onekvm-boot-image onekvm-grub-config grub-efi"
do_image_wic[depends] += "onekvm-image:do_image_squashfs onekvm-boot-image:do_deploy onekvm-grub-config:do_deploy grub-efi:do_deploy"
EXTRA_IMAGEDEPENDS += "ovmf"

# The guest rootfs consumes the deployed desktop archive. The full build
# also produces the desktop's deployed license manifest and SPDX files.
do_rootfs[depends] += "onekvm-sim-desktop:do_image_complete"
do_build[depends] += "onekvm-sim-desktop:do_build"
ROOTFS_POSTPROCESS_COMMAND:prepend = "onekvm_install_sim_desktop "

onekvm_install_sim_desktop() {
    desktop_root="${IMAGE_ROOTFS}${datadir}/onekvm/sim/desktop"
    rm -rf "$desktop_root"
    install -d "$desktop_root"
    tar --extract --xz --numeric-owner --same-owner --same-permissions \
        --file="${DEPLOY_DIR_IMAGE}/onekvm-sim-desktop-${MACHINE}.tar.xz" \
        --directory="$desktop_root"
}
