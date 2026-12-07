SUMMARY = "OneKVM NanoKVM NFS baseline root"
DESCRIPTION = "NanoKVM NFS image with the OneKVM application masked for memory measurements"
LICENSE = "GPL-3.0-only"
PR = "r1"

require onekvm-nfs-image.bb

ROOTFS_POSTPROCESS_COMMAND += "onekvm_mask_application; "

onekvm_mask_application() {
    rm -f \
        ${IMAGE_ROOTFS}${sysconfdir}/systemd/system/multi-user.target.wants/onekvm.service
    install -d ${IMAGE_ROOTFS}${sysconfdir}/systemd/system
    ln -snf /dev/null \
        ${IMAGE_ROOTFS}${sysconfdir}/systemd/system/onekvm.service
}
