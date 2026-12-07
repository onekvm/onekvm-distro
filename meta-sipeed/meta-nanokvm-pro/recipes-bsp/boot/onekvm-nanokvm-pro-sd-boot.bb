SUMMARY = "NanoKVM Pro SD per-slot kernel, initramfs and boot scripts"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
inherit deploy
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"
DEPENDS = "u-boot-tools-native gzip-native"
do_deploy[depends] += "virtual/kernel:do_deploy onekvm-initramfs:do_image_complete \
    onekvm-npu-kernel-module-ax630c:do_deploy onekvm-ax620e-media-modules:do_deploy"
do_deploy[vardeps] += "ONEKVM_LAZY_CMA_POOL_MIB"

python do_deploy() {
    import os, re, shutil, struct, subprocess
    out = d.getVar('DEPLOYDIR')
    inputs = d.getVar('DEPLOY_DIR_IMAGE')
    build = d.getVar('ONEKVM_BUILD_ID')
    if not re.fullmatch(r'[A-Za-z0-9._-]+', build):
        bb.fatal('Invalid Pro SD build ID')
    # Keep the compressed source below OP-TEE at 0x44200000.
    kernel = os.path.join(inputs, 'Image')
    with open(kernel, 'rb') as f:
        header = f.read(64)
    if (len(header) != 64 or header[56:60] != b'ARM\x64' or
            struct.unpack_from('<Q', header, 8)[0] != 0 or
            not 0 < struct.unpack_from('<Q', header, 16)[0] <= 32 * 1024 * 1024 or
            os.path.getsize(kernel) > 32 * 1024 * 1024):
        bb.fatal('Pro kernel does not fit the ARM64 boot memory layout')
    compressed = os.path.join(d.getVar('T'), 'Image.gz')
    with open(compressed, 'wb') as f:
        subprocess.check_call(['gzip', '-n', '-9', '-c', kernel], stdout=f)
    subprocess.check_call(['mkimage', '-A', 'arm64', '-O', 'linux', '-T', 'kernel',
                           '-C', 'gzip', '-a', '0x41000000', '-e', '0x41000000',
                           '-n', 'OneKVM Pro Linux', '-d', compressed,
                           os.path.join(out, 'pro-sd-Image')])
    if os.path.getsize(os.path.join(out, 'pro-sd-Image')) > 18 * 1024 * 1024:
        bb.fatal('Pro compressed kernel exceeds its boot memory range')
    # The kernel DTB does not describe the NPU; its open driver's tool adds it.
    npu_dtb = os.path.join(d.getVar('T'), 'pro-npu.dtb')
    subprocess.check_call(['python3', os.path.join(inputs, 'onekvm-ax630c-npu-dtb.py'),
                           os.path.join(inputs, 'ax630c-nanokvm-pro.dtb'), npu_dtb])
    # Replace the two 96 MiB no-map VIN and VENC carveouts with one shared
    # lazy CMA pool that Linux uses while no stream holds video buffers.
    subprocess.check_call(['python3', os.path.join(inputs, 'ax620e-media-dtb.py'),
                           '--lazy-pool-mib', d.getVar('ONEKVM_LAZY_CMA_POOL_MIB'),
                           npu_dtb, os.path.join(out, 'pro-sd.dtb')])
    initrd = os.path.join(inputs, 'onekvm-initramfs-%s.%s' % (d.getVar('MACHINE'),
                                                             d.getVar('INITRAMFS_FSTYPES')))
    # U-Boot passes a ramdisk through without reading its compression field
    # and Linux detects the zstd data itself. Released installers accept only
    # a ramdisk header marked gzip, so the field keeps that value.
    subprocess.check_call(['mkimage', '-A', 'arm64', '-O', 'linux', '-T', 'ramdisk',
                           '-C', 'gzip', '-n', 'OneKVM Pro SD initramfs', '-d', initrd,
                           os.path.join(out, 'pro-sd-initramfs.uimg')])
    # OneKVM U-Boot fills the boot bar under its logo when onekvm_progress is
    # set; the initramfs continues from 5%. Other U-Boot just keeps the value.
    for media in ('sd', 'emmc'):
        for slot, part in (('a', '02'), ('b', '03')):
            cmd = os.path.join(out, 'pro-%s-boot-%s.cmd' % (media, slot))
            if media == 'sd':
                loads = ('mmc dev 1\nmmc rescan\n'
                         'fatload mmc 1:1 0x43000000 Image-%s\n'
                         'setenv onekvm_progress 2\n'
                         'fatload mmc 1:1 0x47000000 ax630c-%s.dtb\n'
                         'fatload mmc 1:1 0x49000000 initramfs-%s.uimg\n'
                         'setenv onekvm_progress 4\n') % (slot, slot, slot)
                root = 'PARTUUID=4f4b5650-' + part
                data = 'PARTUUID=4f4b5650-04'
                partitions = ''
            else:
                loads = ('mmc dev 0\nmmc rescan\n'
                         'fatload mmc 0:1 0x43000000 Image-%s\n'
                         'setenv onekvm_progress 2\n'
                         'fatload mmc 0:1 0x47000000 ax630c-%s.dtb\n'
                         'fatload mmc 0:1 0x49000000 initramfs-%s.uimg\n'
                         'setenv onekvm_progress 4\n') % (slot, slot, slot)
                root = 'PARTLABEL=pro-rootfs-' + slot
                data = 'PARTLABEL=pro-userdata'
                partitions = (' blkdevparts=mmcblk0:128M@20971520(pro-boot),'
                              '128M@155189248(pro-rootfs-a),128M(pro-rootfs-b),-(pro-userdata)')
            # Stock U-Boot accepts 16 words per command, so the line keeps
            # only arguments something reads: the DTB stdout-path already
            # selects ttyS0 at 115200 and the initramfs mounts the root
            # without rootwait. The kernel log stays on the console for
            # diagnosis: it prints synchronously at 115200 baud and costs
            # about 1 s before Core is ready. systemd prints only failures
            # (see the Pro ShowStatus drop-in). The terminal type and size
            # stop systemd from querying the console and waiting for replies.
            # eMMC needs the slot for its partition list and drops earlycon.
            earlycon = '' if partitions else ' earlycon=uart8250,mmio32,0x04880000'
            args = ('root=%s rootfstype=%s ro rauc.slot=%s onekvm.build-id=%s '
                    'overlayrootrwdev=%s overlayrootfsflags=noatime onekvm.media=pro-%s%s '
                    'clk_ignore_unused systemd.tty.term.console=vt220 '
                    'systemd.tty.rows.console=24 systemd.tty.columns.console=80%s') % (
                        root, d.getVar('ONEKVM_ROOT_FSTYPE'), slot.upper(), build, data, media,
                        earlycon, partitions)
            with open(cmd, 'w') as f:
                f.write(loads + 'setenv bootargs ' + args + '\n')
                # Stock U-Boot advertises 2 GiB on the 1 GiB Desk board.
                # Its default initrd relocation lands above real RAM, where
                # the address aliases the capture pool. Linux adds that
                # initrd range to RAM and later allocates kernel objects
                # there. Keep the already loaded ramdisk at 0x49000000.
                f.write('setenv initrd_high 0xffffffffffffffff\n')
                f.write('bootm 0x43000000 0x49000000 0x47000000\n')
            if any(len(line.split()) > 16 for line in open(cmd)):
                bb.fatal('Pro boot script exceeds stock U-Boot argument limit')
            # U-Boot runs these without hush: one unknown command stops the
            # script before bootm. Use only commands every U-Boot here has.
            if any(line.split()[0] not in ('mmc', 'fatload', 'setenv', 'bootm')
                   for line in open(cmd) if line.strip()):
                bb.fatal('Pro boot script uses a command older U-Boot lacks')
            subprocess.check_call(['mkimage', '-A', 'arm64', '-O', 'linux', '-T', 'script',
                                   '-C', 'none', '-n', 'OneKVM Pro ' + media + ' ' + slot.upper(),
                                   '-d', cmd, os.path.join(out, 'pro-%s-boot-%s.scr' % (media, slot))])
    with open(os.path.join(out, 'pro-sd-build-id'), 'w') as f:
        f.write(build + '\n')
}
addtask deploy after do_compile
