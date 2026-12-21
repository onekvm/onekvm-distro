SUMMARY = "OneKVM NanoKVM Pro ${PRO_MEDIA} read-only A/B image with Recovery"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
inherit deploy onekvm-verity-dtb
ONEKVM_VERITY_ROOT = "${PRO_ROOT_IMAGE}"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"
DEPENDS = "dosfstools-native mtools-native squashfs-tools-native erofs-utils-native"
do_deploy[depends] += "onekvm-nanokvm-pro-sd-boot:do_deploy ${PRO_ROOT_IMAGE}:do_image_complete onekvm-recovery:do_deploy onekvm-storage-layout:do_deploy"
do_deploy[depends] += "${@'onekvm-nanokvm-pro-sd-firmware:do_deploy' if d.getVar('PRO_MEDIA') == 'sd' else ''}"

python do_deploy() {
    import hashlib, json, os, shutil, struct, subprocess
    out = d.getVar('DEPLOYDIR')
    inputs = d.getVar('DEPLOY_DIR_IMAGE')
    build = d.getVar('ONEKVM_BUILD_ID')
    media = d.getVar('PRO_MEDIA')
    work = os.path.join(d.getVar('WORKDIR'), 'pro-image')
    bb.utils.mkdirhier(work)
    fstype = d.getVar('ONEKVM_ROOT_FSTYPE')
    rootfs = os.path.join(inputs, '%s-%s.rootfs.%s' % (d.getVar('PRO_ROOT_IMAGE'), d.getVar('MACHINE'), fstype))
    def root_file(path):
        # dump.erofs exits 0 for missing paths and reports them on stderr.
        if fstype == 'erofs':
            r = subprocess.run(['dump.erofs', '--cat', '--path=/' + path, rootfs], capture_output=True)
            failed = r.returncode != 0 or any(l.startswith(b'<E>') for l in r.stderr.splitlines())
        else:
            r = subprocess.run(['unsquashfs', '-processors', '1', '-cat', rootfs, path], capture_output=True)
            failed = r.returncode != 0
        return None if failed else r.stdout
    root_build = (root_file('usr/share/onekvm/build-id') or b'').decode().strip()
    if root_build != build or open(os.path.join(inputs, 'pro-sd-build-id')).read().strip() != build:
        bb.fatal('Pro kernel/rootfs build IDs differ')
    boot = os.path.join(work, 'boot.fat')
    files = {}
    for slot in ('a', 'b'):
        entries = [('pro-%s-boot-%s.scr' % (media, slot), 'boot-' + slot + '.scr'),
                   ('pro-%s-boot-%s.cmd' % (media, slot), 'boot-' + slot + '.cmd'),
                   ('pro-sd-build-id', 'build-id-' + slot)]
        # The compact SD carrier boots slot A only. Firstboot materializes
        # the identical B payloads while it already has the carrier files in
        # protected RAM; the installed 128 MiB FAT still contains both slots.
        if media == 'sd' and slot == 'a':
            entries[0:0] = [('pro-sd-Image', 'Image-a'),
                            ('pro-sd.dtb', 'ax630c-a.dtb'),
                            ('pro-sd-initramfs.uimg', 'initramfs-a.uimg')]
        elif media == 'emmc':
            entries[0:0] = [('pro-sd-Image', 'Image-' + slot),
                            ('pro-sd.dtb', 'ax630c-' + slot + '.dtb'),
                            ('pro-sd-initramfs.uimg', 'initramfs-' + slot + '.uimg')]
        for src, dst in entries:
            files[dst] = os.path.join(inputs, src)
    if d.getVar('ONEKVM_ROOT_VERITY') == '1':
        dtb = os.path.join(work, 'slot.dtb')
        shutil.copyfile(files['ax630c-a.dtb'], dtb)
        onekvm.verity.bind_dtb(dtb, d.getVar('ONEKVM_VERITY_META'))
        for key in ('ax630c-a.dtb', 'ax630c-b.dtb'):
            if key in files:
                files[key] = dtb
    files['boot.scr'] = files['boot-a.scr']
    firmware_hashes = {}
    if media == 'sd':
        firmware_dir = os.path.join(inputs, 'onekvm-pro-sd-firmware')
        with open(os.path.join(firmware_dir, 'firmware.json')) as stream:
            firmware = json.load(stream)['files']
        for name, maximum in (('boot.bin', 0xc800), ('uboot.bin', 2 * 1048576), ('atf.img', 256 * 1024)):
            path = os.path.join(firmware_dir, name)
            with open(path, 'rb') as stream:
                data = stream.read()
            digest = hashlib.sha256(data).hexdigest()
            if digest != firmware[name]['sha256'] or len(data) != firmware[name]['size']:
                bb.fatal('SD firmware hash or size mismatch: ' + name)
            package = data
            if name == 'boot.bin':
                # ROM-SD SPL contains two identical 128 KiB packages. It stays
                # in the SD FAT; it is never an eMMC firmware write payload.
                if len(data) != 256 * 1024 or data[:128 * 1024] != data[128 * 1024:]:
                    bb.fatal('Invalid ROM-SD SPL package geometry')
                package = data[:128 * 1024]
            elif not 1024 < len(data) <= maximum + 1024:
                bb.fatal('SD firmware size exceeds loader limit: ' + name)
            checksum, magic, capability, size = struct.unpack_from('<4I', package)
            word_sum = lambda raw: sum(struct.unpack('<%dI' % (len(raw) // 4), raw)) & 0xffffffff
            if (magic != 0x55543322 or checksum != word_sum(package[8:1024]) or
                    not capability & (1 << 13) or not 0 < size <= maximum or
                    size % 4 or len(package) < 1024 + size or
                    word_sum(package[1024:1024 + size]) != struct.unpack_from('<I', package, 20)[0]):
                bb.fatal('Invalid signed SD firmware package: ' + name)
            if name == 'uboot.bin' and struct.unpack_from('<3I', data, 956) != (0x4d564b4f, 1, 1):
                bb.fatal('SD U-Boot must be the owned OneKVM EL2 package')
            files[name] = path
            firmware_hashes[name] = digest
    files['recovery.zip'] = os.path.join(inputs, 'onekvm-recovery.zip')
    for slot in ('A', 'B'):
        path = os.path.join(work, 'state-' + slot)
        with open(path, 'w') as f:
            f.write('good\n')
        files['state-' + slot] = path
    path = os.path.join(work, 'image-format')
    with open(path, 'w') as f:
        f.write('pro-' + media + '\n')
    files['image-format'] = path
    if media == 'sd':
        path = os.path.join(work, 'bootgrow')
        with open(path, 'w') as f:
            f.write('128\n')
        files['bootgrow'] = path
    mib = 1048576
    boot_bytes = 128 * mib
    if media == 'sd':
        payload_bytes = sum(os.path.getsize(path) for path in files.values())
        boot_bytes = max(16, (payload_bytes + 2 * mib + mib - 1) // mib) * mib
        if boot_bytes > 128 * mib:
            bb.fatal('Pro SD boot files exceed the installed boot partition')
    with open(boot, 'wb') as f:
        f.truncate(boot_bytes)
    subprocess.check_call(['mkfs.vfat', '-F', '16', '-n', 'ONEKVMBOOT', boot])
    for name, path in sorted(files.items()):
        subprocess.check_call(['mcopy', '-o', '-i', boot, path, '::/' + name])
    subprocess.check_call(['fsck.vfat', '-n', boot])
    version = build.replace('-' + d.getVar('MACHINE') + '-', '-')
    name = 'onekvm-nanokvm-pro-%s-%s.img' % (media, version)
    output = os.path.join(out, name)
    command = ['python3', os.path.join(inputs, 'onekvm-build-storage-image.py'), '--profile', 'pro-' + media,
               '--boot', boot, '--rootfs', rootfs, '--output', output, '--build-id', build]
    if d.getVar('ONEKVM_ROOT_VERITY') == '1':
        command.append('--verity')
    if all(root_file('usr/share/onekvm/' + marker) is not None
           for marker in ('network-policy-v1', 'extension-network-policy-v1')):
        command.append('--network-policy')
    subprocess.check_call(command)
    if media == 'sd':
        # The shared storage builder describes payload geometry. Record the
        # firmware supplied by this recipe without leaving conflicting keys.
        manifest_path = output + '.manifest'
        with open(manifest_path) as stream:
            manifest = dict(line.rstrip('\n').split('=', 1) for line in stream)
        manifest['bootloader_firmware'] = 'sd-spl-atf-uboot'
        for firmware_name, digest in firmware_hashes.items():
            manifest[firmware_name.replace('.', '_') + '_sha256'] = digest
        with open(manifest_path, 'w') as stream:
            stream.write(''.join('%s=%s\n' % item for item in sorted(manifest.items())))
    for suffix in ('', '.sha256', '.manifest'):
        link = os.path.join(out, 'onekvm-nanokvm-pro-%s.img%s' % (media, suffix))
        if os.path.lexists(link):
            os.unlink(link)
        os.symlink(name + suffix, link)
}
addtask deploy after do_compile
