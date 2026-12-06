SUMMARY = "Python API and targetctl for Linux LIO storage targets"
HOMEPAGE = "https://github.com/open-iscsi/rtslib-fb"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://COPYING;md5=34400b68072d710fecd0a2940a0d1658"
PR = "r1"

SRC_URI = "https://files.pythonhosted.org/packages/79/32/030eaf69d4f19cac2345a6fab1f18118355f7c9c83d6d84f758b00bbd3d9/rtslib_fb-${PV}.tar.gz \
           file://0001-rtslib-targetctl-use-current-module-name.patch"
SRC_URI[sha256sum] = "0084daa651a72b1cacd0eaaf162725df69b991f501cffe87e0f67e99224a7267"
S = "${UNPACKDIR}/rtslib_fb-${PV}"

inherit python_hatchling

DEPENDS += "python3-hatch-vcs-native"
RDEPENDS:${PN} += "python3-pyudev python3-modules"
