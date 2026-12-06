# Build and package OneKVM out-of-tree modules against the machine kernel.
inherit module-base onekvm-kernel-module-depmod

B = "${WORKDIR}/build"
PACKAGE_ARCH = "${MACHINE_ARCH}"
ONEKVM_KERNEL_MODULE_CFLAGS ?= ""
ONEKVM_KERNEL_MODULE_DIR = "${nonarch_base_libdir}/modules/${KERNEL_VERSION}/extra/onekvm"

ONEKVM_KERNEL_MODULE_LOCK ?= "${TMPDIR}/onekvm-kernel-module-${MACHINE}.lock"
# onekvm-video-soph-mmf-modules and onekvm-nanokvm-firstboot use this NanoKVM lock.
ONEKVM_KERNEL_MODULE_LOCK:onekvm-nanokvm = "${TMPDIR}/onekvm-nanokvm-kernel-module.lock"
do_compile[lockfiles] = "${ONEKVM_KERNEL_MODULE_LOCK}"

onekvm_kernel_module_make() {
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    oe_runmake -C ${STAGING_KERNEL_DIR} \
        O=${STAGING_KERNEL_BUILDDIR} \
        ARCH=${ARCH} \
        CROSS_COMPILE=${TARGET_PREFIX} \
        CFLAGS_MODULE="${ONEKVM_KERNEL_MODULE_CFLAGS}" \
        "$@" modules
}

do_compile() {
    onekvm_kernel_module_make M=${B}
}

FILES:${PN} += "${nonarch_base_libdir}/modules"
# WARN_ON in kernel headers embeds the kernel source path, which lies in TMPDIR
# unless the kernel is a debug worktree.
INSANE_SKIP:${PN} += "buildpaths"
INSANE_SKIP:${PN}-dbg += "buildpaths"
