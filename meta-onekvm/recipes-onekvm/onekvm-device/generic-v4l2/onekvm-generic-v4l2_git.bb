SUMMARY = "Generic V4L2 native video backend for OneKVM"
HOMEPAGE = "https://github.com/onekvm/onekvm-video-v4l2"
LICENSE = "GPL-2.0-or-later"
LIC_FILES_CHKSUM = "file://LICENSE;md5=570a9b3749dd0463a1778803b12a6dce"
PV = "0.1.0+git"
PR = "r3"

SRC_URI = "git://github.com/onekvm/onekvm-video-v4l2.git;protocol=https;branch=main"
SRCREV = "4490236eee153b60426c8909bc22434af28c8821"

inherit cmake pkgconfig

DEPENDS += "x264"

EXTRA_OECMAKE = "-DBUILD_TESTING=OFF"

COMPATIBLE_MACHINE = "^onekvm-qemux86-64$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

RPROVIDES:${PN} += "onekvm-video-backend onekvm-plugins-generic"
RREPLACES:${PN} += "onekvm-plugins-generic"
RCONFLICTS:${PN} += "onekvm-plugins-generic onekvm-video-soph-mmf onekvm-device-nanokvm onekvm-video-rk-mpp"

SOLIBS = ".so"
FILES_SOLIBSDEV = ""
FILES:${PN} += " \
    ${datadir}/onekvm/device-backends \
    ${datadir}/onekvm/system-plugins \
    ${libdir}/onekvm/video-backends/*.so \
"
INSANE_SKIP:${PN} += "dev-so"
