SUMMARY = "Rockchip MPP native video backend for OneKVM"
HOMEPAGE = "https://github.com/onekvm/onekvm-video-rk-mpp"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"
PV = "0.1.0+git"
PR = "r2"

SRC_URI = "git://github.com/onekvm/onekvm-video-rk-mpp.git;protocol=https;branch=main"
SRCREV = "6abb99ecaebfd3e4f63e8443d3265c7eeba791d8"
BB_GIT_SHALLOW = "1"
BB_GIT_SHALLOW_DEPTH = "1"

inherit cmake pkgconfig

COMPATIBLE_MACHINE = "^onekvm-picokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

EXTRA_OECMAKE = "-DBUILD_TESTING=OFF -DONEKVM_HAVE_ROCKIT=OFF"

RPROVIDES:${PN} += "onekvm-video-backend onekvm-srtp-tx-offload-backend"
RDEPENDS:${PN} += "onekvm-l10n-en"
RCONFLICTS:${PN} += "onekvm-generic-v4l2"
SOLIBS = ".so"
FILES_SOLIBSDEV = ""
FILES:${PN} += " \
    ${datadir}/onekvm/device-backends \
    ${datadir}/onekvm/system-plugins \
    ${libdir}/onekvm/video-backends/*.so \
"
INSANE_SKIP:${PN} += "dev-so"
