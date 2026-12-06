SUMMARY = "Runtime-installable OneKVM NanoKVM A/B boot images"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"
PR = "r3"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_configure[noexec] = "1"
do_compile[noexec] = "1"
do_install[depends] += "onekvm-nanokvm-boot-image:do_deploy"

do_install() {
    install -Dm0644 \
        ${DEPLOY_DIR_IMAGE}/onekvm-nanokvm-boot-a-${MACHINE}.itb \
        ${D}/boot/boot.sd
    install -Dm0644 \
        ${DEPLOY_DIR_IMAGE}/onekvm-nanokvm-boot-b-${MACHINE}.itb \
        ${D}/boot/boot-b.itb
}

FILES:${PN} = "/boot/boot.sd /boot/boot-b.itb"
