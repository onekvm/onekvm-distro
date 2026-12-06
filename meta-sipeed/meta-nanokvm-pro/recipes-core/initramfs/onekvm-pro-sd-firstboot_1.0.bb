SUMMARY = "Validate and grow NanoKVM Pro SD userdata before mounting root"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"
SRC_URI = "file://15-pro-sd-storage"
S = "${UNPACKDIR}"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
do_install() {
    install -Dm0755 ${UNPACKDIR}/15-pro-sd-storage ${D}/init.d/15-prosd
}
FILES:${PN} = "/init.d/15-prosd"
RDEPENDS:${PN} = "initramfs-framework-base util-linux-blkid util-linux-sfdisk util-linux-partx e2fsprogs-e2fsck e2fsprogs-resize2fs"
