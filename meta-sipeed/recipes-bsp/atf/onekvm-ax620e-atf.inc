# BL31 from the AX620E SDK's TF-A 2.7 for the SD boot chains of NanoKVM Go
# and NanoKVM Pro. The board recipe sets the source and the deploy directory.
B = "${WORKDIR}/build"
DEPENDS = "openssl-native"
SECURITY_CFLAGS = ""
CFLAGS = ""
CPPFLAGS = ""
ASFLAGS = ""
# TF-A 2.7 uses one RAM load region for this platform; newer binutils warn
# about its RWX segment, while the vendor makefile makes ld warnings fatal.
LDFLAGS = "--no-warn-rwx-segments"
inherit deploy

do_configure[noexec] = "1"

ONEKVM_ATF_SOURCE ?= "${S}"
# The SPL loads BL31 at 0x40040000 from a 256 KiB package.
ONEKVM_ATF_EXT_CFLAGS ?= "-DATF_IMG_ADDR=0x40040000 -DATF_IMG_PKG_SIZE=0x40000"
ONEKVM_ATF_DEPLOY_SUBDIR ?= "${PN}"

do_compile() {
    oe_runmake -C ${ONEKVM_ATF_SOURCE} \
        BUILD_BASE=${B} ARCH=aarch64 PLAT=ax620e DEBUG=0 \
        CROSS_COMPILE=${TARGET_PREFIX} \
        CC='${CC} -fno-stack-protector -fno-pic -fno-pie -mbranch-protection=none' \
        LD='${LD}' AR='${AR}' OBJCOPY='${OBJCOPY}' OD='${OBJDUMP}' \
        HOSTCC='${BUILD_CC}' \
        WARNINGS_AS_ERRORS=0 BUILD_STRING=onekvm-sd \
        EXT_CFLAGS='${ONEKVM_ATF_EXT_CFLAGS}' \
        bl31
}

python do_deploy() {
    import os, shutil
    build = os.path.join(d.getVar('B'), 'ax620e', 'release')
    binary = os.path.join(build, 'bl31.bin')
    if not 0 < os.path.getsize(binary) <= 256 * 1024:
        bb.fatal('BL31 exceeds its 256 KiB package')
    out = os.path.join(d.getVar('DEPLOYDIR'), d.getVar('ONEKVM_ATF_DEPLOY_SUBDIR'))
    os.makedirs(out, exist_ok=True)
    shutil.copyfile(binary, os.path.join(out, 'bl31.bin'))
    shutil.copyfile(os.path.join(build, 'bl31', 'bl31.elf'), os.path.join(out, 'bl31.elf'))
}
addtask deploy after do_compile before do_build
