SUMMARY = "C906L OLED firmware for NanoKVM"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://include/cvirtos.h;beginline=1;endline=1;md5=a9f1449b768f69dcffc44cb5e556b102"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

SRC_URI = " \
    file://include/cvirtos.h \
    file://include/onekvm_oled_ipc.h \
    file://include/onekvm_ghash_ipc.h \
    file://src/start.S \
    file://src/link.ld \
    file://src/util.c \
    file://src/ghash.c \
    file://src/i2c.c \
    file://src/oled.c \
    file://src/canvas.c \
    file://src/draw.c \
    file://src/diagnostic.c \
    file://src/boot_cube.oan.h \
    file://src/boot_pcie.oan.h \
    file://src/main.c \
    file://Makefile \
    file://tools/gen_boot_oan.py \
"
S = "${UNPACKDIR}"
B = "${WORKDIR}/build"

inherit deploy

do_configure[noexec] = "1"

do_compile() {
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    oe_runmake -C "${S}" \
        PCIE_DIAGNOSTICS="${ONEKVM_NANOKVM_PCIE_DIAGNOSTICS}" \
        CROSS_COMPILE="${TARGET_PREFIX}" \
        CC="${TARGET_PREFIX}gcc --sysroot=${RECIPE_SYSROOT}" \
        OBJCOPY="${TARGET_PREFIX}objcopy" \
        ARCH_FLAGS="--sysroot=${RECIPE_SYSROOT} -march=rv64imafdc_zicsr_zifencei -mabi=lp64d -mcmodel=medany"
}

do_install[noexec] = "1"

do_deploy() {
    install -Dm0644 "${S}/cvirtos.bin" \
        "${DEPLOYDIR}/cvirtos-${MACHINE}.bin"
    ln -sfn "cvirtos-${MACHINE}.bin" "${DEPLOYDIR}/cvirtos.bin"
}

addtask deploy after do_compile before do_build
ALLOW_EMPTY:${PN} = "1"
