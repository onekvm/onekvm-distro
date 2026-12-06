SUMMARY = "Open AX630C NPU driver (NanoKVM Pro / Go)"
DESCRIPTION = "Out-of-tree kernel module for the AX630C NPU from osdrv-ax620e, \
written from observed hardware behavior; the boot DTB gains its node through \
ax630c_npu_dtb.py from the same source revision. Used by NPU Runtime."
LICENSE = "GPL-2.0-only"
PR = "r2"

LIC_FILES_CHKSUM = "file://kernel/npu/ax630c_npu.c;beginline=1;endline=1;md5=fcab174c20ea2e2bc0be64b493708266"

# Debug builds use ONEKVM_DEBUG_WORKTREES=osdrv-ax620e (externalsrc).
SRC_URI = "git://github.com/onekvm/osdrv-ax620e.git;protocol=https;branch=main"
SRCREV = "476016d57fc3658bf06a8a4cc86021a174406131"
SRCREV:onekvm-nanokvm-go = "fb7eb0c5264b775c0291614f52261b1a53fad9d6"

inherit onekvm-kernel-module deploy

COMPATIBLE_MACHINE = "^(onekvm-nanokvm-pro|onekvm-nanokvm-go)$"

DEPENDS:append:onekvm-nanokvm-go = " onekvm-device-nanokvm-kernel-module-lazy-cma"
ONEKVM_KERNEL_MODULE_CFLAGS:append:onekvm-nanokvm-go = " -DONEKVM_LAZY_CMA -I${STAGING_INCDIR}"
NPU_LAZY_SYMBOLS = ""
NPU_LAZY_SYMBOLS:onekvm-nanokvm-go = "${RECIPE_SYSROOT}${datadir}/onekvm-lazy-cma/Module.symvers"

do_configure[noexec] = "1"

do_compile() {
    # Copy here, not in do_configure: an externalsrc debug build reruns
    # do_compile on source changes but would keep a stale configured copy.
    install -d ${B}/include/uapi/onekvm ${B}/kernel/npu
    install -m 0644 ${S}/include/uapi/onekvm/ax630c_npu.h ${B}/include/uapi/onekvm/
    install -m 0644 ${S}/kernel/npu/Kbuild ${S}/kernel/npu/*.c ${B}/kernel/npu/
    if [ -f ${S}/kernel/lazy_cma_client.h ]; then
        install -m 0644 ${S}/kernel/lazy_cma_client.h ${B}/kernel/
    fi
    onekvm_kernel_module_make M=${B}/kernel/npu CC="${KERNEL_CC}" LD="${KERNEL_LD}" \
        KBUILD_EXTRA_SYMBOLS="${NPU_LAZY_SYMBOLS}"
}

do_install() {
    module_dir=${D}${ONEKVM_KERNEL_MODULE_DIR}
    install -d "$module_dir"
    install -m 0644 ${B}/kernel/npu/onekvm_ax630c_npu.ko "$module_dir/"
    # onekvm-npu's AX backend builds against the driver's user interface.
    install -Dm0644 ${S}/include/uapi/onekvm/ax630c_npu.h ${D}${includedir}/onekvm/ax630c_npu.h
}

# The Pro boot files add the NPU node to the kernel DTB with this tool.
do_deploy() {
    install -Dm0755 ${S}/tools/ax630c_npu_dtb.py ${DEPLOYDIR}/onekvm-ax630c-npu-dtb.py
}
addtask deploy after do_install before do_build

RDEPENDS:${PN} = "kmod onekvm-kernel-modules-base"
RPROVIDES:${PN} += "kernel-module-onekvm-ax630c-npu"
