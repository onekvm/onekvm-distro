SUMMARY = "NanoKVM Pro AIC8800D80 SDIO Wi-Fi and Bluetooth modules"
HOMEPAGE = "https://github.com/onekvm/aic8800"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://LICENSE;md5=1ebbd3e34237af26da5dc08a4e440464"
PR = "r8"

FILESEXTRAPATHS:prepend := "${LAYERDIR_onekvm-sipeed}/recipes-kernel/aic8800/files:"
# Fork of radxa-pkg/aic8800. The SDIO driver is under src/SDIO. The pinned
# commit is on the devtool branch; main does not contain it.
SRC_URI = " \
    git://github.com/onekvm/aic8800.git;protocol=https;branch=devtool;destsuffix=aic8800 \
"
SRCREV = "309e3c5a29a7620c1256743fb335fff98e0f8de0"
BB_GIT_SHALLOW = "1"
BB_GIT_SHALLOW_DEPTH = "1"
S = "${UNPACKDIR}/aic8800"
AIC8800_DIR = "${S}/src/SDIO/driver_fw/driver/aic8800"

# The pinned OneKVM fork already includes the Debian compatibility patches.

inherit onekvm-kernel-module

# The vendor Kbuild trees build in place.
B = "${S}"

COMPATIBLE_MACHINE = "^(onekvm-nanokvm-pro|onekvm-nanokvm-go)$"
AIC_BOARD = "${@d.getVar('MACHINE').removeprefix('onekvm-')}"
AIC_SDIO_BT ?= "y"
AIC_LOAD_AT_BOOT ?= "1"
DEPENDS += "virtual/kernel"

do_configure[noexec] = "1"

do_compile() {
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    # Radxa defaults CONFIG_SDIO_BT to n. Pro's hci0 comes from this module.
    oe_runmake -C "${STAGING_KERNEL_BUILDDIR}" \
        M="${AIC8800_DIR}/aic8800_bsp" \
        ARCH="${ARCH}" CROSS_COMPILE="${TARGET_PREFIX}" \
        CC="${KERNEL_CC}" LD="${KERNEL_LD}" \
        KCFLAGS="${DEBUG_PREFIX_MAP}" \
        CFLAGS_MODULE="${ONEKVM_KERNEL_MODULE_CFLAGS}" \
        CONFIG_SDIO_BT=${AIC_SDIO_BT} \
        CONFIG_AIC_FW_PATH="/usr/lib/firmware/aic8800" \
        modules
    oe_runmake -C "${STAGING_KERNEL_BUILDDIR}" \
        M="${AIC8800_DIR}/aic8800_fdrv" \
        ARCH="${ARCH}" CROSS_COMPILE="${TARGET_PREFIX}" \
        CC="${KERNEL_CC}" LD="${KERNEL_LD}" \
        KCFLAGS="${DEBUG_PREFIX_MAP}" \
        CFLAGS_MODULE="${ONEKVM_KERNEL_MODULE_CFLAGS}" \
        KBUILD_EXTRA_SYMBOLS="${AIC8800_DIR}/aic8800_bsp/Module.symvers" \
        CONFIG_SDIO_BT=${AIC_SDIO_BT} \
        CONFIG_AIC_FW_PATH="/usr/lib/firmware/aic8800" \
        modules
}

do_install() {
    kernel_release=$(cat "${STAGING_KERNEL_BUILDDIR}/include/config/kernel.release")
    module_dir="${D}${nonarch_base_libdir}/modules/$kernel_release/extra/onekvm/${AIC_BOARD}"
    install -d "$module_dir"
    install -m 0644 "${AIC8800_DIR}/aic8800_bsp/aic8800_bsp.ko" "$module_dir/"
    install -m 0644 "${AIC8800_DIR}/aic8800_fdrv/aic8800_fdrv.ko" "$module_dir/"
    if [ "${AIC_LOAD_AT_BOOT}" = 1 ]; then
        install -d "${D}${sysconfdir}/modules-load.d"
        printf '%s\n' aic8800_bsp aic8800_fdrv > "${D}${sysconfdir}/modules-load.d/onekvm-${AIC_BOARD}-wireless.conf"
    fi
}

FILES:${PN} = "${nonarch_base_libdir}/modules/*/extra/onekvm/${AIC_BOARD} ${sysconfdir}/modules-load.d/onekvm-${AIC_BOARD}-wireless.conf"
RDEPENDS:${PN} = "kmod onekvm-device-${AIC_BOARD}-wireless-firmware"
INHIBIT_PACKAGE_STRIP = "1"
