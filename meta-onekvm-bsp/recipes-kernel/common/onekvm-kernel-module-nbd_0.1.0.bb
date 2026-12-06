SUMMARY = "OneKVM NBD client module for browser-backed virtual media"
LICENSE = "GPL-2.0-or-later"
LIC_FILES_CHKSUM = "file://6.18/onekvm_nbd.c;beginline=1;endline=1;md5=7226e442a172bcf25807246d7ef1eba1"
PR = "r4"

FILESEXTRAPATHS:prepend := "${THISDIR}/${BPN}:"

SRC_URI = "git://github.com/onekvm/linux-onekvm-nbd.git;protocol=https;branch=main"
SRCREV = "c400ce3d1bcbc800f0d8397107c64bef78fcb15a"

inherit onekvm-kernel-module

COMPATIBLE_MACHINE = "^onekvm-"

# 5.10: alloc_disk(); 5.15: blk_mq_alloc_disk(set, NULL); 6.18: queue_limits.
do_configure() {
    kv="${KERNEL_VERSION}"
    case "$kv" in
        6.*) src=6.18 ;;
        5.15*) src=5.15 ;;
        5.10*) src=5.10 ;;
        *) bbfatal "onekvm-nbd: no sources for kernel ${kv} (have 5.10/, 5.15/, 6.18/)" ;;
    esac
    install -d ${B}
    install -m 0644 ${S}/${src}/Makefile ${S}/${src}/onekvm_nbd.c ${B}/
}

do_install() {
    module_dir=${D}${ONEKVM_KERNEL_MODULE_DIR}
    install -d "$module_dir"
    install -m 0644 ${B}/onekvm_nbd.ko "$module_dir/"
    install -Dm0644 /dev/null \
        ${D}${nonarch_libdir}/modules-load.d/onekvm-nbd.conf
    printf '%s\n' 'onekvm_nbd' > \
        ${D}${nonarch_libdir}/modules-load.d/onekvm-nbd.conf
    install -Dm0644 /dev/null \
        ${D}${nonarch_libdir}/modprobe.d/onekvm-nbd.conf
    printf '%s\n' 'options onekvm_nbd nbds_max=1 max_part=0 max_cache_kb=1024 io_depth=32 adaptive_read_threshold_kb=16384' > \
        ${D}${nonarch_libdir}/modprobe.d/onekvm-nbd.conf
}

RDEPENDS:${PN} = " \
    kmod \
    onekvm-kernel-modules-base \
"
RPROVIDES:${PN} += "kernel-module-onekvm-nbd"
FILES:${PN} += " \
    ${nonarch_libdir}/modules-load.d \
    ${nonarch_libdir}/modprobe.d \
"

INHIBIT_PACKAGE_STRIP = "1"
