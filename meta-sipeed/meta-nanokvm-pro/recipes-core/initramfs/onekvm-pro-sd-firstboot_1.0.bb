SUMMARY = "Validate and grow NanoKVM Pro SD userdata before mounting root"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
SRC_URI = "file://15-pro-sd-storage"
S = "${UNPACKDIR}"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
do_install() {
    install -Dm0755 ${UNPACKDIR}/15-pro-sd-storage ${D}/init.d/15-prosd
}
FILES:${PN} = "/init.d/15-prosd"
RDEPENDS:${PN} = "initramfs-framework-base util-linux-blkid util-linux-sfdisk util-linux-partx e2fsprogs-e2fsck e2fsprogs-resize2fs"
