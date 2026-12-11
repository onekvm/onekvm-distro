SUMMARY = "AX630C CSI-2, VIN capture, VC8000E, JENC and TDP kernel modules"
HOMEPAGE = "https://github.com/onekvm/osdrv-ax620e"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://kernel/open_vin_capture.c;beginline=1;endline=1;md5=50d2ba0afecd20f74c12a4bdbcfcfe61"
PR = "r0"

# Debug builds use ONEKVM_DEBUG_WORKTREES=osdrv-ax620e (externalsrc).
SRC_URI = "git://github.com/onekvm/osdrv-ax620e.git;protocol=https;branch=main"
SRCREV = "ff2630e8ae471d553b6bba35111cd29d32ec9a70"

inherit onekvm-kernel-module deploy

COMPATIBLE_MACHINE = "^(onekvm-nanokvm-pro|onekvm-nanokvm-go)$"
# VIN and VENC take large buffers from the shared lazy CMA pool.
DEPENDS = "onekvm-device-nanokvm-kernel-module-lazy-cma"

do_configure[noexec] = "1"

do_compile() {
    # Copy here, not in do_configure: an externalsrc debug build reruns
    # do_compile on source changes but would keep a stale configured copy.
    rm -rf ${B}
    cp -r ${S}/kernel ${B}
    onekvm_kernel_module_make M=${B} CC="${KERNEL_CC}" LD="${KERNEL_LD}" \
        ONEKVM_LAZY_CMA=1 \
        ONEKVM_LAZY_CMA_INCLUDE=${RECIPE_SYSROOT}${includedir} \
        KBUILD_EXTRA_SYMBOLS=${RECIPE_SYSROOT}${datadir}/onekvm-lazy-cma/Module.symvers
}

ONEKVM_AX620E_MEDIA_MODULES = "open_vin_csi2 open_vin_capture vc8000e/ax630c_venc_vcmd ax630c_tdp"

do_install() {
    module_dir=${D}${ONEKVM_KERNEL_MODULE_DIR}
    install -d "$module_dir" ${D}${nonarch_libdir}/modules-load.d
    : > ${D}${nonarch_libdir}/modules-load.d/osdrv-ax620e.conf
    # udev may be disabled on the appliance; load media before normal
    # services, CSI-2 before capture.
    for module in ${ONEKVM_AX620E_MEDIA_MODULES}; do
        install -m 0644 ${B}/$module.ko "$module_dir/"
        basename $module >> ${D}${nonarch_libdir}/modules-load.d/osdrv-ax620e.conf
    done
    # Optional V4L2 encoder, packaged on its own: loads at boot once
    # installed and binds the device the VCMD driver registers.
    install -m 0644 ${B}/vc8000e/ax630c_venc_v4l2.ko "$module_dir/"
    echo ax630c_venc_v4l2 > ${D}${nonarch_libdir}/modules-load.d/ax630c-venc-v4l2.conf
}

do_install:append:onekvm-nanokvm-pro() {
    # Debug osdrv trees may supply JENC before the fixed source revision does.
    if [ -f ${B}/vc8000e/ax630c_jenc_vcmd.ko ]; then
        install -m 0644 ${B}/vc8000e/ax630c_jenc_vcmd.ko "${D}${ONEKVM_KERNEL_MODULE_DIR}/"
        echo ax630c_jenc_vcmd > ${D}${nonarch_libdir}/modules-load.d/ax630c-jenc-vcmd.conf
    fi
}

# The Pro and Go boot files rewrite the kernel DTB memory layout with this tool,
# from the same source revision as the drivers.
do_deploy() {
    install -Dm0755 ${S}/tools/ax620e_media_dtb.py ${DEPLOYDIR}/ax620e-media-dtb.py
}
addtask deploy after do_install before do_build

PACKAGES =+ "kernel-module-ax630c-venc-v4l2"
SUMMARY:kernel-module-ax630c-venc-v4l2 = "AX630C VC8000E V4L2 H.264/H.265 encoder (/dev/videoN)"
FILES:kernel-module-ax630c-venc-v4l2 = " \
    ${ONEKVM_KERNEL_MODULE_DIR}/ax630c_venc_v4l2.ko \
    ${nonarch_libdir}/modules-load.d/ax630c-venc-v4l2.conf \
"
RDEPENDS:kernel-module-ax630c-venc-v4l2 = "${PN} kmod"
pkg_postinst:kernel-module-ax630c-venc-v4l2() {
    if [ -z "$D" ]; then
        depmod -a
        modprobe ax630c_venc_v4l2 || true
    fi
}
pkg_prerm:kernel-module-ax630c-venc-v4l2() {
    if [ -z "$D" ]; then
        modprobe -r ax630c_venc_v4l2 || true
    fi
}
pkg_postrm:kernel-module-ax630c-venc-v4l2() {
    if [ -z "$D" ]; then
        depmod -a
    fi
}

PACKAGES:prepend:onekvm-nanokvm-pro = "kernel-module-ax630c-jenc-vcmd "
SUMMARY:kernel-module-ax630c-jenc-vcmd = "AX630C JENC JPEG encoder (/dev/es_jenc)"
FILES:kernel-module-ax630c-jenc-vcmd = " \
    ${ONEKVM_KERNEL_MODULE_DIR}/ax630c_jenc_vcmd.ko \
    ${nonarch_libdir}/modules-load.d/ax630c-jenc-vcmd.conf \
"
RDEPENDS:kernel-module-ax630c-jenc-vcmd = "${PN} kmod"
pkg_postinst:kernel-module-ax630c-jenc-vcmd() {
    if [ -z "$D" ]; then
        depmod -a
        modprobe ax630c_jenc_vcmd || true
    fi
}
pkg_prerm:kernel-module-ax630c-jenc-vcmd() {
    if [ -z "$D" ]; then
        modprobe -r ax630c_jenc_vcmd || true
    fi
}
pkg_postrm:kernel-module-ax630c-jenc-vcmd() {
    if [ -z "$D" ]; then
        depmod -a
    fi
}

RDEPENDS:${PN} = "kmod onekvm-kernel-modules-base onekvm-device-nanokvm-kernel-module-lazy-cma"
# Kernel helper modules the drivers link against (modinfo depends=); the
# in-tree packages got these from kernel-module-split automatically. The
# built-in USB camera function builds the videobuf2 core, V4L2 and memops
# helpers into the kernel.
RDEPENDS:${PN} += "kernel-module-v4l2-async kernel-module-v4l2-fwnode kernel-module-v4l2-mem2mem kernel-module-videobuf2-dma-contig"
# The backend depends on the package names the in-tree drivers had.
RPROVIDES:${PN} += "kernel-module-open-vin-csi2 kernel-module-open-vin-capture kernel-module-ax630c-venc-vcmd kernel-module-ax630c-tdp"
FILES:${PN} += "${nonarch_libdir}/modules-load.d"

INHIBIT_PACKAGE_STRIP = "1"
