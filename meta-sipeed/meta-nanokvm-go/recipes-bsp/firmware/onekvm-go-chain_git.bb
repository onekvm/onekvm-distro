SUMMARY = "NanoKVM Go chain loader from the factory AArch32 U-Boot into BL31"
require go-sdk.inc
LICENSE = "BSD-3-Clause"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/BSD-3-Clause;md5=550794465ba0ec5312d6919e203a55f9"
SRC_URI = "git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=go/vendor-uboot;subpath=boot/onekvm-go-chain;destsuffix=sdk/boot/onekvm-go-chain"

do_compile() {
    rm -rf ${B}/chain
    cp -R ${S}/boot/onekvm-go-chain ${B}/chain
    oe_runmake -C ${B}/chain CC='${CC}' LD='${LD}' OBJCOPY='${OBJCOPY}' all
}

python do_deploy() {
    import os, shutil, struct
    build = os.path.join(d.getVar('B'), 'chain')
    binary = os.path.join(build, 'go_chain.bin')
    data = open(binary, 'rb').read()
    # A32 entry at 0, patchable parameters at 0x40, A64 reset vector at 0x100.
    if not 0x100 < len(data) <= 0x400:
        bb.fatal('Go chain loader size out of range: %d' % len(data))
    if struct.unpack_from('<I', data, 0)[0] != 0xe28f10f8:
        bb.fatal('Go chain loader A32 entry changed')
    if struct.unpack_from('<QQQ', data, 0x40) != (0x40040000, 0x40200000, 0x43000000):
        bb.fatal('Go chain loader default addresses changed')
    out = os.path.join(d.getVar('DEPLOYDIR'), 'onekvm-go-firmware')
    os.makedirs(out, exist_ok=True)
    for name in ('go_chain.bin', 'go_chain.elf'):
        shutil.copyfile(os.path.join(build, name), os.path.join(out, name))
}
addtask deploy after do_compile before do_build
