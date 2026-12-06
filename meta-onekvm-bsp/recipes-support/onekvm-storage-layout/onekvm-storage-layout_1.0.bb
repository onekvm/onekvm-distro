SUMMARY = "OneKVM boot medium, A/B slot and userdata layout"
DESCRIPTION = "Shared by firstboot, the running system, Recovery and the image builds of every OneKVM board"
HOMEPAGE = "https://github.com/onekvm/onekvm-system-lifecycle"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"
# Keeps the package version of the firstboot recipe that built it before.
PR = "r10"

SRC_URI = "git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main"
SRCREV = "afffb787a4019471329805cdde0e810b433c57df"

COMPATIBLE_MACHINE = "^(onekvm-nanokvm|onekvm-nanokvm-pro|onekvm-nanokvm-go|onekvm-picokvm)$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit deploy systemd

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -Dm0644 ${S}/storage/storage-layout.sh ${D}${libdir}/onekvm/storage-layout.sh
    install -Dm0644 ${S}/storage/carrier-expand.sh ${D}${libdir}/onekvm/carrier-expand.sh
    install -Dm0755 ${S}/storage/storage-links ${D}${sbindir}/onekvm-storage-links
    install -Dm0644 ${S}/storage/onekvm-storage-links.service ${D}${systemd_system_unitdir}/onekvm-storage-links.service
}

# Recovery copies the layout; the board image recipes run the builder.
do_deploy() {
    install -Dm0755 ${S}/storage/build-image.py ${DEPLOYDIR}/onekvm-build-storage-image.py
    install -Dm0644 ${S}/storage/storage-layout.sh ${DEPLOYDIR}/onekvm-storage-layout.sh
}
addtask deploy after do_install before do_build

FILES:${PN} = "${libdir}/onekvm/storage-layout.sh ${libdir}/onekvm/carrier-expand.sh ${sbindir}/onekvm-storage-links ${systemd_system_unitdir}/onekvm-storage-links.service"
SYSTEMD_SERVICE:${PN} = "onekvm-storage-links.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"
RDEPENDS:${PN} = "${VIRTUAL-RUNTIME_base-utils} util-linux-blkid"
