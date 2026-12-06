SUMMARY = "Shared OneKVM boot splash artwork, font and systemd units"
HOMEPAGE = "https://github.com/onekvm/onekvm-system-lifecycle"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"

SRC_URI = "git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main"
SRCREV = "c652c63d9d50626aa0274c0f1269625cfc9cd528"

inherit allarch

# Stage files for the board recipes, which own the runtime packages.
PACKAGES = ""

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${datadir}/onekvm-boot-splash/systemd
    install -m0644 ${S}/boot-splash/assets.h ${S}/boot-splash/log-font.h \
        ${D}${datadir}/onekvm-boot-splash/
    install -m0644 ${S}/boot-splash/systemd/onekvm-boot-progress-*.service \
        ${D}${datadir}/onekvm-boot-splash/systemd/
}
