SUMMARY = "Resolve PARTLABEL/PARTUUID boot parameters without udev"
LICENSE = "GPL-3.0-only"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

SRC_URI = "file://89-partlabel"

S = "${UNPACKDIR}"

do_install() {
    install -Dm0755 ${UNPACKDIR}/89-partlabel ${D}/init.d/89-partlabel
}

FILES:${PN} = "/init.d/89-partlabel"
RDEPENDS:${PN} = "initramfs-framework-base ${VIRTUAL-RUNTIME_base-utils} util-linux-blkid"
