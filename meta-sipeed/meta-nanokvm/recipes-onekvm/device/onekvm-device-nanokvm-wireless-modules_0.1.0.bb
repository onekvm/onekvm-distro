SUMMARY = "NanoKVM RTL8733BS Wi-Fi and Bluetooth kernel modules"
HOMEPAGE = "https://github.com/onekvm/rtl8733bs"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://LICENSE;md5=801f80980d171dd6425610833a22dbe6"
PR = "r7"

SRC_URI = "git://github.com/onekvm/rtl8733bs.git;protocol=https;branch=main;destsuffix=rtl8733bs"
SRCREV = "20502992d4a15b64a6bdda3c4f1173af1b993f45"

S = "${UNPACKDIR}/rtl8733bs"

inherit onekvm-kernel-module

# The vendor Kbuild trees build in place.
B = "${S}"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
DEPENDS += "bc-native virtual/kernel"

do_configure[noexec] = "1"

do_compile() {
    # Build Wi-Fi first because the Bluetooth companion imports symbols from
    # its Module.symvers.  The vendor Makefile hard-codes /lib/firmware; a
    # command-line Kbuild value keeps the dependency inside this workdir.
    oe_runmake -C "${STAGING_KERNEL_BUILDDIR}" \
        M="${S}/rtl8733bs" \
        ARCH="${ARCH}" CROSS_COMPILE="${TARGET_PREFIX}" \
        KCFLAGS="${DEBUG_PREFIX_MAP}" \
        CFLAGS_MODULE="${ONEKVM_KERNEL_MODULE_CFLAGS}" \
        CONFIG_BR_EXT=n \
        modules
    oe_runmake -C "${STAGING_KERNEL_BUILDDIR}" \
        M="${S}/rtl8733bs_bt_sdio" \
        ARCH="${ARCH}" CROSS_COMPILE="${TARGET_PREFIX}" \
        KCFLAGS="${DEBUG_PREFIX_MAP}" \
        CFLAGS_MODULE="${ONEKVM_KERNEL_MODULE_CFLAGS}" \
        KBUILD_EXTRA_SYMBOLS="${S}/rtl8733bs/Module.symvers" \
        modules
}

do_install() {
    kernel_release=$(cat "${STAGING_KERNEL_BUILDDIR}/include/config/kernel.release")
    module_dir="${D}${nonarch_base_libdir}/modules/$kernel_release/extra/onekvm/nanokvm"
    install -d "$module_dir"
    install -m 0644 "${S}/rtl8733bs/8733bs.ko" "$module_dir/8733bs.ko"
    install -m 0644 "${S}/rtl8733bs_bt_sdio/btrtksdio.ko" \
        "$module_dir/btrtksdio.ko"
}

FILES:${PN} = "${nonarch_base_libdir}/modules/*/extra/onekvm/nanokvm"
RDEPENDS:${PN} = "kmod"
RPROVIDES:${PN} += "kernel-module-8733bs kernel-module-btrtksdio"
INHIBIT_PACKAGE_STRIP = "1"
