# Root filesystem images of the devices: writes their fstab and checks that
# the compressed root fits its slot.
#
# The initramfs mounts a slot root read-only below an overlay whose upper is
# on userdata. NFS development roots set ONEKVM_ROOT_OVERLAY = "0".
ONEKVM_ROOT_OVERLAY ?= "1"
# A boot partition line placed after the root, for example
# "/dev/mmcblk1p1 /boot vfat defaults,noatime,nofail,fmask=0177,dmask=0077 0 2".
ONEKVM_FSTAB_BOOT ?= ""
# Size of the /tmp tmpfs; empty keeps /tmp on the root.
ONEKVM_FSTAB_TMP_SIZE ?= "16M"
# Directories the initramfs or fstab mounts onto.
ONEKVM_ROOT_MOUNT_POINTS ?= ""
# Read-only slot capacity in bytes; empty skips the check. IMAGE_ROOTFS_SIZE
# describes the uncompressed image construction and cannot enforce it, and
# the check also runs when only a RAUC bundle is built.
ONEKVM_ROOT_SLOT_BYTES ?= ""

ROOTFS_POSTPROCESS_COMMAND:append = " onekvm_write_fstab;"

onekvm_write_fstab() {
    fstab=${IMAGE_ROOTFS}${sysconfdir}/fstab
    : >"$fstab"
    if [ "${ONEKVM_ROOT_OVERLAY}" = 1 ]; then
        echo 'overlay / overlay rw 0 0' >>"$fstab"
    fi
    if [ -n "${ONEKVM_FSTAB_BOOT}" ]; then
        echo '${ONEKVM_FSTAB_BOOT}' >>"$fstab"
    fi
    echo 'proc /proc proc defaults 0 0' >>"$fstab"
    echo 'devpts /dev/pts devpts mode=0620,ptmxmode=0666,gid=5 0 0' >>"$fstab"
    echo 'tmpfs /run tmpfs mode=0755,nodev,nosuid 0 0' >>"$fstab"
    if [ -n "${ONEKVM_FSTAB_TMP_SIZE}" ]; then
        echo 'tmpfs /tmp tmpfs mode=1777,nodev,nosuid,size=${ONEKVM_FSTAB_TMP_SIZE} 0 0' >>"$fstab"
    fi
    echo 'tmpfs /var/volatile tmpfs defaults 0 0' >>"$fstab"
    for dir in ${ONEKVM_ROOT_MOUNT_POINTS}; do
        install -d ${IMAGE_ROOTFS}$dir
    done
}

python __anonymous() {
    if d.getVar('ONEKVM_ROOT_SLOT_BYTES'):
        d.appendVar('IMAGE_POSTPROCESS_COMMAND', ' onekvm_check_root_slot;')
}

python onekvm_check_root_slot() {
    import os
    capacity = int(d.getVar('ONEKVM_ROOT_SLOT_BYTES'))
    roots = [t for t in d.getVar('IMAGE_FSTYPES').split() if t in ('squashfs', 'erofs')]
    if not roots:
        bb.fatal('IMAGE_FSTYPES has no SquashFS or EROFS root image')
    for fstype in roots:
        image = os.path.join(d.getVar('IMGDEPLOYDIR'), d.getVar('IMAGE_NAME') + '.' + fstype)
        size = os.path.getsize(image)
        if not 0 < size <= capacity:
            bb.fatal('%s root is %d bytes; rootfs slot capacity is %d bytes (%d MiB)'
                     % (fstype, size, capacity, capacity >> 20))
}
