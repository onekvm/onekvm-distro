SUMMARY = "NanoKVM initramfs A/B storage migration"
DESCRIPTION = "Safely expands a two-partition NanoKVM image into A/B rootfs slots and userdata"
LICENSE = "GPL-2.0-only & MIT"
LIC_FILES_CHKSUM = " \
    file://LICENSE;md5=a05c554f5399552ed9b33534f247d514 \
    file://installing-oled/onekvm_installing_oled.c;beginline=1;endline=1;md5=fcab174c20ea2e2bc0be64b493708266 \
    file://LICENSES/MIT.txt;md5=8a5a0a588995e3e2c2bfa68f5413df57 \
"
PR = "r10"

SRC_URI = "git://github.com/onekvm/onekvm-nanokvm-sg200x-machine.git;protocol=https;branch=main"
SRCREV = "e7592e93e6bab1abfc5f04bd6f58480c6fa8bba6"

COMPATIBLE_MACHINE = "^(onekvm-nanokvm|onekvm-nanokvm-pro|onekvm-nanokvm-go|onekvm-picokvm)$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit module-base deploy

do_configure[noexec] = "1"

do_compile() {
    # Older firstboot revisions have no packer. Keep those builds working.
    if [ -f ${S}/firstboot/onekvm-boot-error-zip.c ]; then
        ${CC} ${CPPFLAGS} ${CFLAGS} -Wall -Wextra -Werror \
            ${S}/firstboot/onekvm-boot-error-zip.c \
            ${LDFLAGS} -o ${B}/onekvm-boot-error-zip
    fi
    [ "${MACHINE}" = onekvm-nanokvm ] || exit 0
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    oe_runmake -C ${STAGING_KERNEL_DIR} \
        O=${STAGING_KERNEL_BUILDDIR} \
        M=${S}/installing-oled \
        ARCH=${ARCH} \
        CROSS_COMPILE=${TARGET_PREFIX} \
        CFLAGS_MODULE="${ONEKVM_KERNEL_MODULE_CFLAGS}" \
        modules
}
do_compile[lockfiles] = "${TMPDIR}/onekvm-nanokvm-kernel-module.lock"

do_install() {
    install -Dm0755 ${S}/firstboot/15-nanokvm-firstboot \
        ${D}/init.d/15-nanokvm-firstboot
    install -Dm0644 ${S}/firstboot/boot-fat.sh ${D}${libdir}/onekvm/boot-fat.sh
    if [ -x ${B}/onekvm-boot-error-zip ]; then
        install -Dm0755 ${B}/onekvm-boot-error-zip ${D}${sbindir}/onekvm-boot-error-zip
    fi
    if [ "${MACHINE}" = onekvm-nanokvm ]; then
        # Installation runs before recovery.zip can be unpacked from /boot.
        install -Dm0644 ${S}/installing-oled/onekvm_installing_oled.ko \
            ${D}${libdir}/onekvm-initramfs/onekvm-installing-oled.ko
    fi
}

do_deploy() {
    [ "${MACHINE}" = onekvm-nanokvm ] || exit 0
    install -Dm0644 ${S}/installing-oled/onekvm_installing_oled.ko \
        ${DEPLOYDIR}/onekvm-installing-oled.ko
}
addtask deploy after do_compile before do_build

FILES:${PN} = "\
    /init.d/15-nanokvm-firstboot \
    ${libdir}/onekvm/boot-fat.sh \
    ${libdir}/onekvm-initramfs/onekvm-installing-oled.ko \
    ${sbindir}/onekvm-boot-error-zip \
"
RDEPENDS:${PN} = "\
    initramfs-framework-base \
    ${VIRTUAL-RUNTIME_base-utils} \
    util-linux-blkid \
    util-linux-blockdev \
    util-linux-partx \
    util-linux-sfdisk \
    dosfstools \
    e2fsprogs-mke2fs \
    f2fs-tools \
    e2fsprogs-e2fsck \
    e2fsprogs-resize2fs \
    onekvm-storage-layout \
    kmod \
"

INHIBIT_PACKAGE_STRIP = "1"
INHIBIT_PACKAGE_DEBUG_SPLIT = "1"

