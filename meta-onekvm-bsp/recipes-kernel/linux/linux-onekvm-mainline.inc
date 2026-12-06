LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://COPYING;md5=6bc538ed5bd9a7fc9398086aedcd7e46"

inherit kernel
require onekvm-kernel-module-install.inc
require onekvm-kernel-module-packages.inc

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "\
    file://onekvm-kernel-modules.cfg \
    file://onekvm-usb-msd.cfg \
    file://0001-usb-gadget-mass-storage-onekvm-msd.patch \
"

DEPENDS += "openssl-native util-linux-native"

LINUX_VERSION ?= "6.18.45"
PV = "${LINUX_VERSION}"
LINUX_VERSION_EXTENSION ?= "-onekvm"

S = "${UNPACKDIR}/linux"
B = "${WORKDIR}/build"

BB_GIT_SHALLOW = "1"
BB_GIT_SHALLOW_DEPTH = "1"

KBUILD_DEFCONFIG ?= "defconfig"
ONEKVM_KERNEL_FRAGMENT ?= ""

do_configure:prepend() {
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS

    mkdir -p "${B}"
    # Write localversion only under B. The workspace trees are bind-mounted
    # read-only at /sources; kernel.bbclass would otherwise try ${S}/.scmversion.
    printf '%s\n' "${KERNEL_LOCALVERSION}" >"${B}/.scmversion"

    oe_runmake -C "${S}" \
        O="${B}" \
        ARCH="${ARCH}" \
        ${KBUILD_DEFCONFIG}

    if [ -n "${ONEKVM_KERNEL_FRAGMENT}" ]; then
        [ -f "${S}/${ONEKVM_KERNEL_FRAGMENT}" ] || \
            bbfatal "kernel fragment missing: ${S}/${ONEKVM_KERNEL_FRAGMENT}"
        "${S}/scripts/kconfig/merge_config.sh" -m -O "${B}" \
            "${B}/.config" \
            "${S}/${ONEKVM_KERNEL_FRAGMENT}"
    fi

    "${S}/scripts/kconfig/merge_config.sh" -m -O "${B}" \
        "${B}/.config" \
        "${UNPACKDIR}/onekvm-kernel-modules.cfg" \
        "${UNPACKDIR}/onekvm-usb-msd.cfg"
    oe_runmake -C "${S}" O="${B}" ARCH="${ARCH}" olddefconfig
}

do_install:append() {
    for module_dir in "${D}${nonarch_base_libdir}"/modules/*; do
        [ -d "$module_dir/kernel" ] || continue
        onekvm_package_grouped_kernel_modules "$module_dir"
        # BusyBox find in the fakeroot may not honor GNU -delete; rmdir leftover
        # empty trees so installed-vs-shipped does not fail after onekvm_mv_ko.
        find "$module_dir/kernel" -depth -type d -empty -exec rmdir {} \; 2>/dev/null || true
    done
}
