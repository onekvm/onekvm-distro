SUMMARY = "Resolve PARTLABEL/PARTUUID boot parameters without udev"
LICENSE = "MIT"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://89-partlabel"

S = "${UNPACKDIR}"

do_install() {
    install -Dm0755 ${UNPACKDIR}/89-partlabel ${D}/init.d/89-partlabel
}

FILES:${PN} = "/init.d/89-partlabel"
RDEPENDS:${PN} = "initramfs-framework-base ${VIRTUAL-RUNTIME_base-utils} util-linux-blkid"
