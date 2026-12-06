SUMMARY = "NanoKVM RTOS OLED Linux front-end"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://onekvm_oled.c;beginline=1;endline=1;md5=fcab174c20ea2e2bc0be64b493708266"
PR = "r6"

FILESEXTRAPATHS:prepend := "${THISDIR}:"

SRC_URI = " \
    file://onekvm_oled.c \
    file://onekvm_oled_ipc.h \
    file://Makefile \
    file://onekvm-nanokvm-oled.conf \
    file://onekvm-oled-mod.service \
    file://99-onekvm-oled.rules \
"
S = "${UNPACKDIR}"

inherit onekvm-kernel-module systemd deploy

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"

do_configure() {
    install -d ${B}
    install -m 0644 ${S}/Makefile ${B}/Makefile
    install -m 0644 ${S}/onekvm_oled.c ${B}/onekvm_oled.c
    install -m 0644 ${S}/onekvm_oled_ipc.h ${B}/onekvm_oled_ipc.h
}

do_install() {
    kernel_release=$(cat "${STAGING_KERNEL_BUILDDIR}/include/config/kernel.release")
    module_dir="${D}${nonarch_base_libdir}/modules/${kernel_release}/extra/onekvm"
    install -d "$module_dir"
    install -m 0644 ${B}/onekvm_oled.ko "$module_dir/onekvm_oled.ko"
    install -Dm0644 ${UNPACKDIR}/onekvm-nanokvm-oled.conf \
        ${D}${nonarch_libdir}/modules-load.d/onekvm-nanokvm-oled.conf
    install -Dm0644 ${UNPACKDIR}/99-onekvm-oled.rules \
        ${D}${sysconfdir}/udev/rules.d/99-onekvm-oled.rules
    install -Dm0644 ${UNPACKDIR}/onekvm-oled-mod.service \
        ${D}${systemd_system_unitdir}/onekvm-oled-mod.service
}

do_deploy() {
    install -Dm0644 ${B}/onekvm_oled.ko ${DEPLOYDIR}/onekvm-oled.ko
}
addtask deploy after do_compile before do_build

FILES:${PN} += " \
    ${nonarch_libdir}/modules-load.d \
    ${sysconfdir}/udev/rules.d \
    ${systemd_system_unitdir}/onekvm-oled-mod.service \
"
RDEPENDS:${PN} += "kmod"
SYSTEMD_SERVICE:${PN} = "onekvm-oled-mod.service"
INHIBIT_PACKAGE_STRIP = "1"
