SUMMARY = "AX630C NanoKVM Pro eMMC SPL with SD U-Boot selection"
DESCRIPTION = "Builds baseline and SD-first SPL payloads. These unsigned payloads are not raw eMMC flash images."
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"

SRC_URI = " \
    git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=main;subpath=boot/bl1;destsuffix=sdk/boot/bl1 \
"
SRCREV = "f10976cea9f41c607954168405169425a189276c"
S = "${UNPACKDIR}/sdk"
B = "${WORKDIR}/build"
# SPL has no libc or stack-canary runtime. Keep OE's toolchain/sysroot but
# do not inherit userspace hardening or implicit-make CFLAGS into firmware.
SECURITY_CFLAGS = ""
CFLAGS = ""
ASFLAGS = ""

inherit deploy python3native

do_configure[noexec] = "1"

do_compile() {
    # externalsrc tracks source changes on do_compile. Refresh these vendor
    # in-tree build copies here too, so a source edit cannot reuse stale copies.
    for policy in baseline sd-first rom-test; do
        rm -rf ${B}/$policy/sdk
        install -d ${B}/$policy/sdk/build
        install -d ${B}/$policy/sdk/boot
        cp -R ${S}/boot/bl1 ${B}/$policy/sdk/boot/
        install -m0644 ${S}/boot/bl1/spl/nanokvm-pro-config.mak ${B}/$policy/sdk/build/config.mak
        touch ${B}/$policy/sdk/build/color.mk
    done
    ${PYTHON} ${S}/boot/bl1/tests/test-sd-first.py '${BUILD_CC}' ${B}/sd-first/sdk/boot/bl1 ${B}/policy-tests
    ${BUILD_CC} ${BUILD_CFLAGS} -std=gnu11 -fno-builtin -DAX_SPL_SD_FIRST -DOPTEE_BOOT \
        -I${S}/boot/bl1/driver/include -I${S}/boot/bl1/board/include \
        -I${S}/boot/bl1/common/include -I${S}/boot/bl1/core/include \
        ${S}/boot/bl1/tests/test-atf-handoff.c ${S}/boot/bl1/driver/atf/atf.c \
        ${BUILD_LDFLAGS} -o ${B}/policy-tests/test-atf-handoff
    ${B}/policy-tests/test-atf-handoff
    ${BUILD_CC} ${BUILD_CFLAGS} -std=gnu11 -D_GNU_SOURCE -fno-builtin \
        -ffunction-sections -fdata-sections -DAX_SPL_SD_FIRST -DAX620E_EMMC \
        -DSUPPPORT_GZIPD -DAX_SUPPORT_AB_PART -DUBOOT_IMG_HEADER_BASE=0x5c000000 \
        -DATF_IMG_HEADER_BASE=0x4003fc00 \
        -I${S}/boot/bl1/driver/include -I${S}/boot/bl1/board/include \
        -I${S}/boot/bl1/common/include -I${S}/boot/bl1/core/include \
        -I${S}/boot/bl1/driver/usb -I${S}/boot/bl1/driver/ddr/ddr \
        ${S}/boot/bl1/tests/test-sd-loader.c ${S}/boot/bl1/core/boot/boot.c \
        ${BUILD_LDFLAGS} -Wl,--gc-sections -o ${B}/policy-tests/test-sd-loader
    ${B}/policy-tests/test-sd-loader
    ${BUILD_CC} ${BUILD_CFLAGS} -std=gnu11 -fno-builtin -ffunction-sections -fdata-sections \
        -DAX_SPL_SD_FIRST -I${S}/boot/bl1/driver/include -I${S}/boot/bl1/board/include \
        -I${S}/boot/bl1/common/include -I${S}/boot/bl1/core/include \
        -I${S}/boot/bl1/driver/usb -I${S}/boot/bl1/driver/ddr/ddr \
        ${S}/boot/bl1/tests/test-hardware-polls.c ${S}/boot/bl1/driver/mmc/sdhci_cdns.c \
        ${S}/boot/bl1/driver/gzipd/ax_gzipd_drv.c ${BUILD_LDFLAGS} -Wl,--gc-sections \
        -o ${B}/policy-tests/test-hardware-polls
    ${B}/policy-tests/test-hardware-polls
    ${BUILD_CC} ${BUILD_CFLAGS} -std=gnu11 -fno-builtin -ffunction-sections -fdata-sections \
        -DAX_SPL_SD_FIRST -DAX620E_EMMC \
        -I${S}/boot/bl1/driver/include -I${S}/boot/bl1/board/include \
        -I${S}/boot/bl1/common/include -I${S}/boot/bl1/core/include \
        -I${S}/boot/bl1/driver/usb -I${S}/boot/bl1/driver/ddr/ddr \
        ${S}/boot/bl1/tests/test-mmc-context.c ${BUILD_LDFLAGS} -Wl,--gc-sections \
        -o ${B}/policy-tests/test-mmc-context
    ${B}/policy-tests/test-mmc-context
    for policy in baseline sd-first rom-test; do
        sd_first=FALSE
        rom_test=FALSE
        if [ "$policy" != baseline ]; then
            sd_first=TRUE
        fi
        if [ "$policy" = rom-test ]; then
            rom_test=TRUE
        fi
        # BootROM metadata at 0x700/0x740 is valid low firmware memory. Keep
        # GCC's bounds checking while removing its userspace null-page premise.
        oe_runmake -C ${B}/$policy/sdk/boot/bl1/spl \
            CC="${CC} -fno-stack-protector -fno-pic -fno-pie -mbranch-protection=none --param=min-pagesize=0 -ffunction-sections -fdata-sections -flto" \
            LD="${CC} -flto -Oz -ffreestanding -fno-builtin -fno-delete-null-pointer-checks --param=min-pagesize=0 -nostdlib -nostartfiles -static -no-pie -mbranch-protection=none" \
            OBJCOPY="${OBJCOPY}" OBJDUMP="${OBJDUMP}" \
            CONFIG_PROJECT=AX620E_CFG AX_SPL_SD_FIRST=$sd_first AX_SPL_ROM_TEST=$rom_test SPL_OPTIMIZE=-Oz \
            'LDFLAGS=-Wl,--gc-sections,--build-id=none,--entry=_start,-T,../board/arch/arm64/bl1.lds,-Map,spl.map' all
    done
}

python do_deploy() {
    import hashlib, json, os, shutil, subprocess
    out = os.path.join(d.getVar('DEPLOYDIR'), 'ax620e-spl')
    os.makedirs(out, exist_ok=True)
    manifest = {'source_revision': d.getVar('SRCREV'), 'recipe_revision': d.getVar('PR'),
                'signed': False, 'flashable': False,
                'emmc_bl33_el': 1, 'sd_el2': 'OneKVM-tagged U-Boot packages only', 'payloads': {}}
    for policy in ('baseline', 'sd-first', 'rom-test'):
        build = os.path.join(d.getVar('B'), policy, 'sdk/boot/bl1/spl')
        name = 'spl_AX630C_emmc_arm64_k419_sipeed_nanokvm'
        binary = os.path.join(build, name + '.bin')
        size = os.path.getsize(binary)
        # In each 128 KiB package, EIP firmware starts at 0xcc00. The first
        # 1 KiB is the ROM header, leaving only 50 KiB for executable payload.
        if size > 0xcc00 - 0x400:
            bb.fatal('SPL payload overlaps vendor EIP firmware: ' + policy)
        elf = os.path.join(build, name + '.axf')
        symbols = subprocess.check_output([d.getVar('NM'), '-n', elf], text=True)
        values = {line.split()[-1]: int(line.split()[0], 16)
                  for line in symbols.splitlines() if len(line.split()) == 3}
        # OCM BSS must remain below the next boot-package region too.
        if values['_bss_end'] > 0x03020000:
            bb.fatal('SPL runtime data exceeds primary OCM region: ' + policy)
        for source, suffix in ((binary, '.bin'), (elf, '.axf'),
                               (os.path.join(build, 'spl.map'), '.map')):
            shutil.copyfile(source, os.path.join(out, 'spl-' + policy + suffix))
        with open(binary, 'rb') as stream:
            digest = hashlib.sha256(stream.read()).hexdigest()
        manifest['payloads'][policy] = {
            'size': size, 'bss_end': hex(values['_bss_end']),
            'sha256': digest}
    with open(os.path.join(out, 'manifest.json'), 'w') as stream:
        json.dump(manifest, stream, indent=2)
        stream.write('\n')
}
addtask deploy after do_compile

# Explicit lab task only. Normal deploy remains unsigned; private keys and
# vendor image inputs are never installed in a filesystem or copied to deploy.
AX620E_TEST_SIGNING ?= "0"
AX620E_TEST_ATF ?= ""
AX620E_TEST_ATF_SHA256 ?= ""
do_test_package[depends] += "ax620e-uboot:do_deploy"
do_test_package() {
    test '${AX620E_TEST_SIGNING}' = 1 || bbfatal 'Test signing must be explicitly enabled'
    test -f '${AX620E_TEST_ATF}' || bbfatal 'Supply a verified official SD ATF test input'
    install -d ${B}/test-package
    ${CC} -c ${S}/boot/bl1/tests/ram-chainload.S -o ${B}/ram-chainload.o
    ${OBJCOPY} -O binary -j .text ${B}/ram-chainload.o ${B}/test-package/ram-chainload.bin
    ${PYTHON} ${S}/boot/bl1/tools/package-test-firmware.py \
        --sdk ${S} --spl-dir ${B} \
        --uboot ${DEPLOY_DIR_IMAGE}/ax620e-uboot/u-boot.bin \
        --atf '${AX620E_TEST_ATF}' --atf-sha256 '${AX620E_TEST_ATF_SHA256}' \
        --private-key ${S}/tools/imgsign/private.pem --public-key ${S}/tools/imgsign/public.pem \
        --out ${B}/test-package --development-only
}
addtask test_package after do_deploy
