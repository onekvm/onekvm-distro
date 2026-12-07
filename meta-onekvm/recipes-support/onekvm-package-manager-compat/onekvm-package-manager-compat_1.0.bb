SUMMARY = "APT, DNF and YUM command mapper for OneKVM opkg images"
DESCRIPTION = "Provides familiar package-manager command names while clearly warning that OneKVM uses opkg and an IPK feed"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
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
