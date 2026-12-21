FILESEXTRAPATHS:prepend := "${THISDIR}/linux-yocto:"

require recipes-kernel/linux/onekvm-kernel-module-install.inc
require recipes-kernel/linux/onekvm-kernel-module-packages.inc
require recipes-kernel/linux/onekvm-storage-modules.inc

SRC_URI:append:qemux86-64 = " \
    file://onekvm-x86-trim.scc \
    file://onekvm-x86-trim.cfg \
    file://onekvm-kernel-modules.scc \
    file://onekvm-kernel-modules.cfg \
    file://onekvm-usb-msd.cfg \
    file://0001-usb-gadget-mass-storage-onekvm-msd.patch \
"
KERNEL_FEATURES:append:qemux86-64 = " onekvm-kernel-modules.scc onekvm-x86-trim.scc"

do_install:append:qemux86-64() {
    for module_dir in "${D}${nonarch_base_libdir}"/modules/*; do
        [ -d "$module_dir/kernel" ] || continue
        onekvm_package_grouped_kernel_modules "$module_dir"
    done
}

# The standard qemux86 metadata enables broad hardware groups that this
# fragment intentionally turns off. Validate the appliance contract below
# instead of reporting every now-unreachable child driver as a mismatch.
KCONF_AUDIT_LEVEL:qemux86-64 = "0"

do_validate_onekvm_x86_kernel_config() {
    [ "${MACHINE}" = "onekvm-qemux86-64" ] || exit 0

    for option in \
        CONFIG_BLK_DEV_DM CONFIG_BLK_DEV_LOOP CONFIG_CGROUPS CONFIG_DEVTMPFS \
        CONFIG_DM_VERITY CONFIG_DM_VERITY_FEC CONFIG_EFI CONFIG_EFI_PARTITION CONFIG_EXT4_FS \
        CONFIG_EXFAT_FS CONFIG_NAMESPACES CONFIG_OVERLAY_FS CONFIG_SECCOMP \
        CONFIG_SERIAL_8250 CONFIG_SQUASHFS CONFIG_TMPFS CONFIG_USB_CONFIGFS \
        CONFIG_USB_CONFIGFS_F_FS CONFIG_USB_CONFIGFS_F_HID \
        CONFIG_USB_CONFIGFS_MASS_STORAGE CONFIG_USB_DUMMY_HCD \
        CONFIG_USB_GADGET CONFIG_VFAT_FS CONFIG_VIRTIO \
        CONFIG_VIRTIO_BLK CONFIG_VIRTIO_NET CONFIG_VIRTIO_PCI \
        CONFIG_DRM CONFIG_DRM_VIRTIO_GPU CONFIG_VT CONFIG_VT_CONSOLE; do
        grep -q "^$option=y$" ${B}/.config || \
            bbfatal "required OneKVM x86 kernel option is not built in: $option"
    done

    for option in \
        CONFIG_ATA CONFIG_BLK_DEV_NVME CONFIG_BT \
        CONFIG_DEBUG_FS CONFIG_DRM_FBDEV_EMULATION CONFIG_DRM_SIMPLEDRM \
        CONFIG_ETHERNET CONFIG_FTRACE CONFIG_MEDIA_SUPPORT \
        CONFIG_SOUND CONFIG_WIRELESS \
        CONFIG_WLAN; do
        grep -q "^# $option is not set$" ${B}/.config || \
            bbfatal "trimmed OneKVM x86 kernel option became enabled: $option"
    done

    for option in \
        CONFIG_TUN CONFIG_WIREGUARD CONFIG_BRIDGE CONFIG_MACVLAN CONFIG_VETH CONFIG_ZRAM \
        CONFIG_SCSI CONFIG_BTRFS_FS CONFIG_XFS_FS CONFIG_ISCSI_TCP CONFIG_ISCSI_TARGET; do
        grep -q "^$option=m$" ${B}/.config || \
            bbfatal "required OneKVM x86 kernel module is not modular: $option"
    done
    grep -q "^CONFIG_SWAP=y$" ${B}/.config || \
        bbfatal "required OneKVM x86 kernel option is not built in: CONFIG_SWAP"
}
addtask validate_onekvm_x86_kernel_config after do_configure before do_compile

# Validate optional storage after its final config merge.
do_validate_onekvm_x86_kernel_config[depends] += "${PN}:do_configure_storage_modules"
