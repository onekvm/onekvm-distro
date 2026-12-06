SUMMARY = "Administration shell for Linux LIO iSCSI storage targets"
HOMEPAGE = "https://github.com/open-iscsi/targetcli-fb"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://COPYING;md5=34400b68072d710fecd0a2940a0d1658"

SRC_URI = "git://github.com/open-iscsi/targetcli-fb.git;protocol=https;branch=master"
SRCREV = "24f0a33d15ada373404d08ee618d365c85592851"

inherit python_hatchling systemd

DEPENDS += "python3-hatch-vcs-native"
export SETUPTOOLS_SCM_PRETEND_VERSION = "${PV}"
RDEPENDS:${PN} = "python3-configshell-fb python3-rtslib-fb python3-fcntl python3-pygobject"

SYSTEMD_SERVICE:${PN} = "targetclid.service targetclid.socket"
SYSTEMD_AUTO_ENABLE = "disable"

do_install:append() {
    install -d ${D}${systemd_system_unitdir}
    install -m 0644 ${S}/systemd/targetclid.service ${S}/systemd/targetclid.socket ${D}${systemd_system_unitdir}/
}
