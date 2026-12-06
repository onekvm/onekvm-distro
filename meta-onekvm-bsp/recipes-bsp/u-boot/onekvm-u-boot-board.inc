# Official U-Boot built out of tree for a board's own A/B boot flow, without
# OE's u-boot.inc. The board recipe sets the defconfig, the .config lines the
# flow needs or must not have, and the files to deploy.
require recipes-bsp/u-boot/onekvm-u-boot-upstream.inc

B = "${WORKDIR}/build"
DEPENDS = "bison-native flex-native dtc-native openssl-native bc-native"
SECURITY_CFLAGS = ""
inherit deploy

do_configure[noexec] = "1"

# Board name in build errors.
ONEKVM_UBOOT_BOARD ?= "${MACHINE}"
ONEKVM_UBOOT_DEFCONFIG ?= ""
ONEKVM_UBOOT_TARGETS ?= "u-boot.bin"
ONEKVM_UBOOT_MAKE_ARGS ?= ""
# Host test of the board's boot slot parser, relative to ${S}; it runs
# before the cross build.
ONEKVM_UBOOT_HOST_TEST ?= ""
# A stored environment (CONFIG_ENV_IS_IN_*) is always refused: saveenv must
# have nowhere to write.
ONEKVM_UBOOT_REQUIRED_CONFIG ?= ""
ONEKVM_UBOOT_FORBIDDEN_CONFIG ?= ""
# Largest u-boot.bin the board's loader accepts, in bytes; empty for none.
ONEKVM_UBOOT_MAX_SIZE ?= ""
ONEKVM_UBOOT_DEPLOY_SUBDIR ?= "${PN}"
ONEKVM_UBOOT_DEPLOY_FILES ?= "u-boot.bin u-boot u-boot.map .config"

do_compile() {
    if [ -n "${ONEKVM_UBOOT_HOST_TEST}" ]; then
        ${BUILD_CC} ${BUILD_CFLAGS} ${BUILD_LDFLAGS} -std=c11 -Wall -Wextra -Werror \
            ${S}/${ONEKVM_UBOOT_HOST_TEST} -o ${B}/boot-slot-test
        ${B}/boot-slot-test
    fi
    # Kbuild takes its own flags; keep OE's target flags out of U-Boot.
    unset LDFLAGS CFLAGS CPPFLAGS
    # Out of tree, so a debug worktree stays clean.
    for target in ${ONEKVM_UBOOT_DEFCONFIG} ${ONEKVM_UBOOT_TARGETS}; do
        oe_runmake -C ${S} O=${B} CROSS_COMPILE=${TARGET_PREFIX} \
            CC='${TARGET_PREFIX}gcc ${TOOLCHAIN_OPTIONS} ${DEBUG_PREFIX_MAP}' \
            HOSTCC='${BUILD_CC}' HOSTCFLAGS='${BUILD_CFLAGS}' HOSTLDFLAGS='${BUILD_LDFLAGS}' \
            ${ONEKVM_UBOOT_MAKE_ARGS} $target
    done
}

python do_deploy() {
    import os, shutil
    build = d.getVar('B')
    board = d.getVar('ONEKVM_UBOOT_BOARD')
    with open(os.path.join(build, '.config')) as stream:
        config = stream.read().splitlines()
    for required in d.getVar('ONEKVM_UBOOT_REQUIRED_CONFIG').split():
        if required not in config:
            bb.fatal('Missing %s U-Boot setting: %s' % (board, required))
    forbidden = d.getVar('ONEKVM_UBOOT_FORBIDDEN_CONFIG').split()
    for setting in config:
        if setting.startswith('CONFIG_ENV_IS_IN_') and setting.endswith('=y') or setting in forbidden:
            bb.fatal('Unsafe %s U-Boot setting: %s' % (board, setting))
    limit = d.getVar('ONEKVM_UBOOT_MAX_SIZE')
    if limit and os.path.getsize(os.path.join(build, 'u-boot.bin')) > int(limit):
        bb.fatal('%s U-Boot exceeds its %s-byte load window' % (board, limit))
    out = os.path.join(d.getVar('DEPLOYDIR'), d.getVar('ONEKVM_UBOOT_DEPLOY_SUBDIR'))
    os.makedirs(out, exist_ok=True)
    for name in d.getVar('ONEKVM_UBOOT_DEPLOY_FILES').split():
        shutil.copyfile(os.path.join(build, name), os.path.join(out, os.path.basename(name).lstrip('.')))
}
addtask deploy after do_compile before do_build
