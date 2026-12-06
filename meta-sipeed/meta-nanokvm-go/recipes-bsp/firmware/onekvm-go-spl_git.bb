SUMMARY = "NanoKVM Go AArch64 standalone SD SPL"
require go-sdk.inc
SRC_URI = "git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=go/vendor-uboot;subpath=boot/bl1;destsuffix=sdk/boot/bl1"

# spl.bin is the boot.bin payload. spl-ramtest.bin is a lab-only variant run in
# RAM from the factory U-Boot; it skips DDR init and is never packaged.
do_compile() {
    for variant in sdk ram-test; do
        root=${B}/$variant
        [ "$variant" = sdk ] || root=${B}/$variant/sdk
        ram_test=FALSE
        [ "$variant" = sdk ] || ram_test=TRUE
        rm -rf $root
        install -d $root/boot $root/build
        cp -R ${S}/boot/bl1 $root/boot/
        install -m0644 ${S}/boot/bl1/sd/nanokvm-go-config.mak $root/build/config.mak
        touch $root/build/color.mk
        oe_runmake -C $root/boot/bl1/sd \
            CC="${CC} -std=gnu11 -fno-stack-protector -fno-pic -fno-pie -mbranch-protection=none --param=min-pagesize=0 -ffunction-sections -fdata-sections -flto" \
            LD="${CC} -flto -Oz -ffreestanding -fno-builtin -fno-delete-null-pointer-checks --param=min-pagesize=0 -nostdlib -nostartfiles -static -no-pie -mbranch-protection=none" \
            OBJCOPY="${OBJCOPY}" OBJDUMP="${OBJDUMP}" CONFIG_PROJECT=AX620E_CFG AX_SPL_GO_RAM_TEST=$ram_test \
            'LDFLAGS=-Wl,--gc-sections,--build-id=none,--entry=_start,-T,../board/arch/arm64/bl1.lds,-Map,spl.map' all
    done
}

python do_deploy() {
    import json, os, shutil, subprocess
    out = os.path.join(d.getVar('DEPLOYDIR'), 'onekvm-go-firmware')
    os.makedirs(out, exist_ok=True)
    for tree, prefix in (('sdk', 'spl'), ('ram-test/sdk', 'spl-ramtest')):
        build = os.path.join(d.getVar('B'), tree, 'boot/bl1/sd')
        name = 'spl_AX620Q_sd_arm64_onekvm_go_sd'
        binary = os.path.join(build, name + '.bin')
        if not 0 < os.path.getsize(binary) <= 50 * 1024:
            bb.fatal('Go SPL exceeds the ROM executable window')
        elf = os.path.join(build, name + '.axf')
        symbols = subprocess.check_output([d.getVar('NM'), '-n', elf], text=True)
        values = {line.split()[-1]: int(line.split()[0], 16)
                  for line in symbols.splitlines() if len(line.split()) == 3}
        for symbol in ('_bss_end', 'stack_top'):
            if values[symbol] > 0x03020000:
                bb.fatal('Go SPL runtime exceeds its OCM window: ' + symbol)
        for src, suffix in ((binary, '.bin'), (elf, '.elf'), (os.path.join(build, 'spl.map'), '.map')):
            shutil.copyfile(src, os.path.join(out, prefix + suffix))
}
addtask deploy after do_compile before do_build
