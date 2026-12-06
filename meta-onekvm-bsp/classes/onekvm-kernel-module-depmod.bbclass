# Out-of-tree module recipes install .ko files without kernel-module-split.
# Refresh modules.dep on the target install and removal. Rootfs creation
# leaves $D set; image postprocessing runs depmod for packages in the image.
inherit onekvm-kernel-identity
do_configure[depends] += "virtual/kernel:do_onekvm_kernel_identity"

pkg_postinst:${PN}() {
    if [ -z "$D" ]; then
        depmod -a
    fi
}

pkg_postrm:${PN}() {
    if [ -z "$D" ]; then
        depmod -a
    fi
}

RDEPENDS:${PN}:append = " kmod"
