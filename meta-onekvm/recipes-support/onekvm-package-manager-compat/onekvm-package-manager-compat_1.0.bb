SUMMARY = "APT, DNF and YUM command mapper for OneKVM opkg images"
DESCRIPTION = "Provides familiar package-manager command names while clearly warning that OneKVM uses opkg and an IPK feed"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"
PR = "r1"

SRC_URI = "file://package-manager-map"

S = "${UNPACKDIR}"

inherit allarch

RDEPENDS:${PN} = "opkg util-linux"

do_compile[noexec] = "1"

do_install() {
    install -Dm0755 ${UNPACKDIR}/package-manager-map \
        ${D}${libexecdir}/onekvm/package-manager-map

    install -d ${D}${bindir}
    for frontend in apt apt-get dnf yum; do
        ln -s ../libexec/onekvm/package-manager-map \
            ${D}${bindir}/$frontend
    done
}

FILES:${PN} += "${libexecdir}/onekvm"
