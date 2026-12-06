SUMMARY = "OneKVM on-demand contiguous memory pool for video and NPU"
HOMEPAGE = "https://github.com/onekvm/onekvm-lazy-cma"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://kernel/lazy_cma.c;beginline=1;endline=1;md5=fcab174c20ea2e2bc0be64b493708266"
PR = "r1"

# Debug builds use ONEKVM_DEBUG_WORKTREES=onekvm-lazy-cma (externalsrc).
SRC_URI = "git://github.com/onekvm/onekvm-lazy-cma.git;protocol=https;branch=main"
SRCREV = "279ef8c73b0421476f76c5c7f0516c5fca327043"

inherit onekvm-kernel-module deploy

COMPATIBLE_MACHINE = "^(onekvm-nanokvm|onekvm-nanokvm-pro|onekvm-nanokvm-go|onekvm-picokvm)$"

# Module options from the machine configuration; empty keeps the defaults.
ONEKVM_LAZY_CMA_OPTIONS ??= ""

do_configure[noexec] = "1"

do_compile() {
    # Copy here, not in do_configure: an externalsrc debug build reruns
    # do_compile on source changes but would keep a stale configured copy.
    install -d ${B}
    install -m 0644 ${S}/kernel/Kbuild ${S}/kernel/*.c ${S}/kernel/*.h ${B}/
    onekvm_kernel_module_make M=${B}
}

do_install() {
    module_dir=${D}${ONEKVM_KERNEL_MODULE_DIR}
    install -d "$module_dir"
    install -m 0644 ${B}/onekvm_lazy_cma.ko "$module_dir/"
    # Load before the MMF stack so osdrv allocations find the pool heap.
    install -d ${D}${nonarch_libdir}/modules-load.d
    echo onekvm_lazy_cma > ${D}${nonarch_libdir}/modules-load.d/onekvm-lazy-cma.conf
    # The AX620E media modules build against its header and exported symbols.
    install -Dm0644 ${S}/kernel/lazy_cma.h ${D}${includedir}/onekvm/lazy_cma.h
    install -Dm0644 ${B}/Module.symvers ${D}${datadir}/onekvm-lazy-cma/Module.symvers
    if [ -n "${ONEKVM_LAZY_CMA_OPTIONS}" ]; then
        install -d ${D}${sysconfdir}/modprobe.d
        echo 'options onekvm_lazy_cma ${ONEKVM_LAZY_CMA_OPTIONS}' > ${D}${sysconfdir}/modprobe.d/onekvm-lazy-cma.conf
    fi
}

SYSROOT_DIRS += "${datadir}/onekvm-lazy-cma"
FILES:${PN}-dev += "${datadir}/onekvm-lazy-cma"

# The boot image rewrites the kernel DTB with this tool (same source
# revision as the module) before packing the FIT.
do_deploy() {
    install -Dm0755 ${S}/tools/lazy_cma_dtb.py ${DEPLOYDIR}/onekvm-lazy-cma-dtb.py
}
addtask deploy after do_install before do_build

RDEPENDS:${PN} = "kmod onekvm-kernel-modules-base"
RPROVIDES:${PN} += "kernel-module-onekvm-lazy-cma"
RPROVIDES:${PN} += "onekvm-device-nanokvm-kernel-module-lazy-dma kernel-module-onekvm-lazy-dma"
RREPLACES:${PN} += "onekvm-device-nanokvm-kernel-module-lazy-dma"
RCONFLICTS:${PN} += "onekvm-device-nanokvm-kernel-module-lazy-dma"
FILES:${PN} += "${nonarch_libdir}/modules-load.d"
