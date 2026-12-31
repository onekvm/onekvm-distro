SUMMARY = "Sophgo SG2002 FSBL and FIP image for OneKVM NanoKVM"
HOMEPAGE = "https://github.com/onekvm/fsbl-sg200x"
LICENSE = "CLOSED"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

PV = "2026.08+git"
SRC_URI = "git://github.com/onekvm/fsbl-sg200x.git;protocol=https;branch=main;destsuffix=fsbl"
SRCREV = "3a38c3bbd7376ca35c0f23c08b0f842cd6dc7c20"
S = "${UNPACKDIR}/fsbl"
B = "${WORKDIR}/build"

inherit deploy python3native

DEPENDS = "coreutils-native opensbi u-boot onekvm-nanokvm-cvirtos xz-native"

do_configure[noexec] = "1"
do_compile[cleandirs] = "${B}"
do_compile[depends] += " \
    opensbi:do_deploy \
    u-boot:do_deploy \
    onekvm-nanokvm-cvirtos:do_deploy \
"

do_compile() {
    # The FSBL includes the board memory map from build/ in its source tree.
    install -d "${S}/build"
    python3 "${S}/scripts/mmap_conv.py" --type h \
        "${S}/boards/${SOPHGO_BOARD}/memmap.py" \
        "${S}/build/cvi_board_memmap.h"

    libgcc="$("${TARGET_PREFIX}gcc" \
        --sysroot="${RECIPE_SYSROOT}" \
        -march=rv64imafdc_zicsr_zifencei -mabi=lp64d \
        -print-libgcc-file-name)"

    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS

    make -C "${S}" \
        O="${B}" \
        ARCH=riscv \
        BOOT_CPU=riscv \
        CHIP_ARCH="${SOPHGO_CHIP_ARCH}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        DDR_CFG="${SOPHGO_DDR_CFG}" \
        MONITOR_PATH="${DEPLOY_DIR_IMAGE}/${SOPHGO_OPENSBI_DYNAMIC}" \
        BLCP_PATH=test/empty.bin \
        BLCP_2ND_PATH="${DEPLOY_DIR_IMAGE}/cvirtos.bin" \
        LOADER_2ND_PATH="${DEPLOY_DIR_IMAGE}/${SOPHGO_UBOOT_RAW_BINARY}" \
        LDLIBS="$libgcc" \
        LDFLAGS="--no-warn-rwx-segments" \
        FSBL_SECURE_BOOT_SUPPORT= \
        TPU_PERF_MODE=y \
        OD_CLK_SEL="${@bb.utils.contains('ONEKVM_NANOKVM_PCIE_DIAGNOSTICS', '1', 'n', 'y', d)}" \
        NANOKVM_PCIE_DIAGNOSTICS="${@bb.utils.contains('ONEKVM_NANOKVM_PCIE_DIAGNOSTICS', '1', 'y', 'n', d)}" \
        FIP_COMPRESS=lzma
}

do_install[noexec] = "1"

do_deploy() {
    install -Dm0644 "${B}/fip.bin" \
        "${DEPLOYDIR}/${SOPHGO_FIP_BINARY}"
    ln -sfn "${SOPHGO_FIP_BINARY}" "${DEPLOYDIR}/fip.bin"
}

addtask deploy after do_compile before do_build

ALLOW_EMPTY:${PN} = "1"
