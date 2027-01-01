SUMMARY = "Linux 6.18 SG2002 kernel for OneKVM NanoKVM"
PR = "r2"
HOMEPAGE = "https://www.kernel.org/"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://COPYING;md5=6bc538ed5bd9a7fc9398086aedcd7e46"

require recipes-kernel/linux/linux-onekvm-lts.inc

FILESEXTRAPATHS:prepend := "${THISDIR}/${BPN}:"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

SOPHGO_KERNEL_SOURCE = "${S}"
SOPHGO_KERNEL_BUILD = "${B}"

require recipes-kernel/linux/onekvm-ktls-tx.inc

SRC_URI += " \
    file://0001-linux-sg200x-platform-support.patch \
    file://${SOPHGO_BOARD}_defconfig \
    file://onekvm-nanokvm-nfs.cfg \
    file://onekvm-nanokvm-nspawn.cfg \
    file://onekvm-nanokvm-gpio-i2c.cfg \
    file://onekvm-nanokvm-trim.cfg \
    file://onekvm-nanokvm-f2fs.cfg \
    file://onekvm-nanokvm-xtheadvector.cfg \
    file://onekvm-nanokvm-sdio.cfg \
    file://0004-onekvm-nanokvm-alpha-dt-fixup.patch \
    file://0005-mmc-cv181x-use-live-clock.patch \
    file://0006-nanokvm-optional-sdio.patch \
    file://0003-usb-gadget-f_uac1-fix-configfs-name-writes.patch \
    file://0008-usb-dwc2-restart-nonisoc-in-after-bna.patch \
    file://0009-usb-dwc2-copy-sg-isoc-in-requests.patch \
    file://0010-usb-dwc2-unmask-nak-only-while-isoc-in-waits.patch \
    file://0011-usb-dwc2-report-missed-isoc-in.patch \
    file://0012-usb-dwc2-signal-remote-wakeup.patch \
    file://0013-net-stmmac-parse-cvitek-gmac-filters.patch \
    file://0014-crypto-cvitek-use-complete-ctr-counters.patch \
    file://0015-crypto-cvitek-overlap-ctr-gather.patch \
    file://0016-tls-align-private-aes-gcm-ciphertext.patch \
    file://0017-crypto-cvitek-fill-complete-counters-in-runs.patch \
    file://0018-tls-avoid-absent-rfc7539-template-probes.patch \
    ${@bb.utils.contains('ONEKVM_NANOKVM_SD_25MHZ', '1', 'file://0019-nanokvm-limit-sd0-to-25mhz.patch', '', d)} \
    ${@bb.utils.contains('ONEKVM_NANOKVM_PCIE_DIAGNOSTICS', '1', 'file://0020-nanokvm-pcie-linux-stage.patch', '', d)} \
"
B = "${WORKDIR}/build"

PROVIDES += "virtual/kernel"

inherit cml1 deploy kernel-arch python3native
require recipes-kernel/linux/onekvm-kernel-module-install.inc

# Point cml1's interactive task at the kernel source and out-of-tree build
# directory so `bitbake -c menuconfig virtual/kernel` works.
KCONFIG_CONFIG_ROOTDIR = "${SOPHGO_KERNEL_BUILD}"
ONEKVM_KCONFIG_OEMAKE = 'ARCH="${ARCH}" CROSS_COMPILE="${TARGET_PREFIX}" HOSTCC="${BUILD_CC}" HOSTCFLAGS="${BUILD_CFLAGS}" HOSTLDFLAGS="${BUILD_LDFLAGS}"'
KCONFIG_CONFIG_COMMAND = "-C ${SOPHGO_KERNEL_SOURCE} O=${SOPHGO_KERNEL_BUILD} LOCALVERSION= menuconfig ${ONEKVM_KCONFIG_OEMAKE}"

# STAGING_KERNEL_DIR and STAGING_KERNEL_BUILDDIR below are symlinks into this
# recipe's work directory.  External module recipes still need those targets
# after the kernel itself has completed, so rm_work must not remove them.
RM_WORK_EXCLUDE += "${PN}"

DEPENDS = " \
    bc-native \
    bison-native \
    coreutils-native \
    elfutils-native \
    flex-native \
    kmod-native \
    openssl-native \
    rsync-native \
    virtual/cross-binutils \
    virtual/cross-cc \
"

# OE userspace recipes recommend generic kernel-module-* names even when a
# driver is built into this kernel.  Claim the usual dynamic namespace so the
# resolver treats linux-sophgo like the other virtual/kernel providers; the
# separately packaged NanoKVM module tree supplies loadable modules.
PACKAGES_DYNAMIC += "^kernel-module-.*"

do_configure[cleandirs] = "${SOPHGO_KERNEL_BUILD}"
do_configure() {
    install -m0644 \
        "${UNPACKDIR}/${SOPHGO_BOARD}_defconfig" \
        "${SOPHGO_KERNEL_BUILD}/.config"

    export HOSTCC="${BUILD_CC}"
    export HOSTCFLAGS="${BUILD_CFLAGS}"
    export HOSTLDFLAGS="${BUILD_LDFLAGS}"

    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS

    oe_runmake -C "${SOPHGO_KERNEL_SOURCE}" \
        O="${SOPHGO_KERNEL_BUILD}" \
        ARCH="${ARCH}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        LOCALVERSION="" \
        olddefconfig

    "${SOPHGO_KERNEL_SOURCE}/scripts/kconfig/merge_config.sh" -m \
        -O "${SOPHGO_KERNEL_BUILD}" \
        "${SOPHGO_KERNEL_BUILD}/.config" \
        "${UNPACKDIR}/onekvm-nanokvm-nfs.cfg" \
        "${UNPACKDIR}/onekvm-nanokvm-nspawn.cfg" \
        "${SOPHGO_KERNEL_SOURCE}/arch/riscv/configs/sg2002_nanokvm.config" \
        "${UNPACKDIR}/onekvm-nanokvm-gpio-i2c.cfg" \
        "${UNPACKDIR}/onekvm-nanokvm-trim.cfg" \
        "${UNPACKDIR}/onekvm-nanokvm-f2fs.cfg" \
        "${UNPACKDIR}/onekvm-nanokvm-xtheadvector.cfg" \
        "${UNPACKDIR}/onekvm-nanokvm-sdio.cfg"

    oe_runmake -C "${SOPHGO_KERNEL_SOURCE}" \
        O="${SOPHGO_KERNEL_BUILD}" \
        ARCH="${ARCH}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        LOCALVERSION="" \
        olddefconfig

    if [ "${ONEKVM_ROOT_VERITY}" = 1 ]; then
        for option in BLK_DEV_DM DM_VERITY DM_VERITY_FEC; do
            grep -qx "CONFIG_$option=y" "${SOPHGO_KERNEL_BUILD}/.config" ||
                bbfatal "NanoKVM verified roots require built-in CONFIG_$option"
        done
    fi
    grep -qx 'CONFIG_USB_CONFIGFS_F_UVC=y' "${SOPHGO_KERNEL_BUILD}/.config" || \
        bbfatal "NanoKVM camera passthrough requires CONFIG_USB_CONFIGFS_F_UVC"
    grep -qx 'CONFIG_USB_F_UVC=m' "${SOPHGO_KERNEL_BUILD}/.config" || \
        bbfatal "NanoKVM camera passthrough requires modular CONFIG_USB_F_UVC"
}

do_compile() {
    export KBUILD_BUILD_USER="onekvm"
    export KBUILD_BUILD_HOST="builder"
    export KBUILD_BUILD_TIMESTAMP="@${SOURCE_DATE_EPOCH}"
    export KBUILD_BUILD_VERSION="1"
    export HOSTCC="${BUILD_CC}"
    export HOSTCFLAGS="${BUILD_CFLAGS}"
    export HOSTLDFLAGS="${BUILD_LDFLAGS}"
    # Keep unwind tables out of the kernel and its in-tree modules to match
    # the external NanoKVM module ABI and reduce the image size.
    export KCFLAGS="-Wno-error ${ONEKVM_KERNEL_MODULE_CFLAGS}"

    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS

    oe_runmake -C "${SOPHGO_KERNEL_SOURCE}" \
        O="${SOPHGO_KERNEL_BUILD}" \
        ARCH="${ARCH}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        LOCALVERSION="" \
        Image modules dtbs

    oe_runmake -C "${SOPHGO_KERNEL_SOURCE}" \
        O="${SOPHGO_KERNEL_BUILD}" \
        ARCH="${ARCH}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        LOCALVERSION="" \
        DEPMOD="${STAGING_BINDIR_NATIVE}/depmod" \
        INSTALL_MOD_PATH="${SOPHGO_KERNEL_BUILD}/modules" \
        modules_install

    oe_runmake -C "${SOPHGO_KERNEL_SOURCE}" \
        O="${SOPHGO_KERNEL_BUILD}" \
        ARCH="${ARCH}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        LOCALVERSION="" \
        INSTALL_HDR_PATH="${SOPHGO_KERNEL_BUILD}/riscv/usr" \
        headers_install
    install -d "${SOPHGO_KERNEL_BUILD}/usr"
    ln -sfn "${SOPHGO_KERNEL_BUILD}/riscv/usr/include" \
        "${SOPHGO_KERNEL_BUILD}/usr/include"
}

do_install() {
    install -d "${D}${nonarch_base_libdir}/modules"
    cp -R --no-preserve=ownership \
        "${SOPHGO_KERNEL_BUILD}/modules/lib/modules/." \
        "${D}${nonarch_base_libdir}/modules/"

    for module_dir in "${D}${nonarch_base_libdir}"/modules/*; do
        [ -d "$module_dir" ] || continue

        # The vendor modules_install output contains absolute build/source
        # links back into this recipe's temporary work directory.  External
        # modules use STAGING_KERNEL_{DIR,BUILDDIR} instead, so these links
        # have no runtime purpose and would make the shared sysroot
        # non-relocatable.
        rm -f "$module_dir/build" "$module_dir/source"

        onekvm_package_grouped_kernel_modules "$module_dir"
    done
}

# External NanoKVM modules use OE's normal module build interface.  Keep the
# large vendor source and output trees in this recipe's work directory and
# expose stable work-shared links instead of copying them a second time.
do_shared_workdir[cleandirs] = "${STAGING_KERNEL_DIR} ${STAGING_KERNEL_BUILDDIR}"
do_shared_workdir() {
    rmdir "${STAGING_KERNEL_DIR}" "${STAGING_KERNEL_BUILDDIR}"
    ln -s "${SOPHGO_KERNEL_SOURCE}" "${STAGING_KERNEL_DIR}"
    ln -s "${SOPHGO_KERNEL_BUILD}" "${STAGING_KERNEL_BUILDDIR}"

    # CONFIG_LOCALVERSION in the NanoKVM 6.18 fragment owns the
    # -onekvm-preempt suffix. module-base adds no make-time LOCALVERSION.
    rm -f "${SOPHGO_KERNEL_BUILD}/localversion-onekvm"

    # Finalize generated headers once before independent module recipes run.
    # Otherwise two parallel external-module builds can both notice a changed
    # release string and race while rebuilding the shared RISC-V VDSO files.
    export HOSTCC="${BUILD_CC}"
    export HOSTCFLAGS="${BUILD_CFLAGS}"
    export HOSTLDFLAGS="${BUILD_LDFLAGS}"
    export KCFLAGS="-Wno-error ${ONEKVM_KERNEL_MODULE_CFLAGS}"
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    oe_runmake -C "${SOPHGO_KERNEL_SOURCE}" \
        O="${SOPHGO_KERNEL_BUILD}" \
        ARCH="${ARCH}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        LOCALVERSION="" \
        modules_prepare

    kernel_release=$(cat "${SOPHGO_KERNEL_BUILD}/include/config/kernel.release")
    printf '%s\n' "$kernel_release" \
        >"${SOPHGO_KERNEL_BUILD}/kernel-abiversion"
    printf '%s\n' "" \
        >"${SOPHGO_KERNEL_BUILD}/kernel-localversion"
}

do_shared_workdir_setscene() {
    exit 1
}

do_compile_kernelmodules[noexec] = "1"

addtask shared_workdir after do_compile before do_build
addtask shared_workdir_setscene
addtask compile_kernelmodules after do_shared_workdir before do_build

do_deploy() {
    install -Dm0644 "${SOPHGO_KERNEL_BUILD}/arch/riscv/boot/Image" \
        "${DEPLOYDIR}/Image-sophgo-${MACHINE}"
    install -Dm0644 \
        "${SOPHGO_KERNEL_BUILD}/arch/riscv/boot/dts/cvitek/${SOPHGO_BOARD}.dtb" \
        "${DEPLOYDIR}/${SOPHGO_BOARD}.dtb"
    install -Dm0644 "${SOPHGO_KERNEL_BUILD}/.config" \
        "${DEPLOYDIR}/kernel-sophgo-${MACHINE}.config"

    ln -sfn "Image-sophgo-${MACHINE}" "${DEPLOYDIR}/Image"

    tar --sort=name --format=gnu --mtime='UTC 1970-01-01' \
        --owner=0 --group=0 --numeric-owner \
        -C "${SOPHGO_KERNEL_BUILD}/modules" \
        -czf "${DEPLOYDIR}/linux-sophgo-modules-${MACHINE}.tar.gz" .
}

addtask deploy after do_compile before do_build

ALLOW_EMPTY:${PN} = "1"
# The boot image and module tree are packaged by the dedicated OneKVM BSP
# recipes. Keep this empty package as the standard OE kernel meta-provider so
# generic packagegroups and diagnostic recipes can resolve their normal
# runtime package names without pulling a second kernel implementation.
RPROVIDES:${PN} += " \
    kernel \
    kernel-base \
    kernel-dev \
    kernel-image \
    kernel-modules \
    kernel-vmlinux \
"

# Package the module tree produced by kernel-build directly.  The old
# onekvm-device-nanokvm-kernel-modules recipe re-imported this exact tree from
# /work/artifacts, which duplicated the kernel build outside BitBake.
ONEKVM_EXTRA_KERNEL_MODULE_PACKAGES = " \
    onekvm-device-nanokvm-kernel-module-cvitek-spacc \
    onekvm-device-nanokvm-kernel-modules \
"
require recipes-kernel/linux/onekvm-kernel-module-packages.inc

SUMMARY:onekvm-device-nanokvm-kernel-module-cvitek-spacc = "NanoKVM CVITEK SPACC CryptoDMA character-device driver"
FILES:onekvm-device-nanokvm-kernel-module-cvitek-spacc = "${nonarch_base_libdir}/modules/*/kernel/drivers/crypto/cvitek-spacc.ko"
RDEPENDS:onekvm-device-nanokvm-kernel-module-cvitek-spacc = "kmod onekvm-kernel-modules-base (= ${EXTENDPKGV})"
RPROVIDES:onekvm-device-nanokvm-kernel-module-cvitek-spacc = "kernel-module-cvitek-spacc"

SUMMARY:onekvm-device-nanokvm-kernel-modules = "NanoKVM SG2002 device-specific kernel modules"
FILES:onekvm-device-nanokvm-kernel-modules = "${nonarch_base_libdir}/modules"
RDEPENDS:onekvm-device-nanokvm-kernel-modules = "onekvm-kernel-modules-base (= ${EXTENDPKGV})"
INHIBIT_PACKAGE_STRIP = "1"
