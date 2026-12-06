SUMMARY = "Axera EIP-130 mailbox firmware"
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^(onekvm-nanokvm-pro|onekvm-nanokvm-go)$"

# Unmodified vendor firmware from the pinned OneKVM fork of the SDK Linux tree.
# Extract data only: no vendor driver, userspace glibc library, or bootloader is built.
SRC_URI = "https://raw.githubusercontent.com/onekvm/ax620e_sdk_kernel/fd3114bfd3f984b5570fa8a5a564f1770cb8f751/linux/linux-4.19.125/drivers/crypto/axera/eip130_fw.h;downloadfilename=axera-eip130-fw.h"
SRC_URI[sha256sum] = "fde3645c0f12b7f335a23cfb0399b03a46660312f9b2ab0610cd7a19d8144d5b"
S = "${UNPACKDIR}"
B = "${WORKDIR}/build"

do_configure[noexec] = "1"
python do_compile() {
    import os, re, struct
    with open(os.path.join(d.getVar('S'), 'axera-eip130-fw.h')) as stream:
        source = stream.read()
    values = [int(word, 16) for word in re.findall(r'0x[0-9a-fA-F]+', source)]
    payload = struct.pack('<%dI' % len(values), *values)
    if not 256 <= len(payload) <= 256 + 0x1c000 or values[0] != 0xcf000000:
        bb.fatal('Unexpected EIP-130 firmware layout')
    os.makedirs(d.getVar('B'), exist_ok=True)
    with open(os.path.join(d.getVar('B'), 'eip130.bin'), 'wb') as stream:
        stream.write(payload)
}

do_install() {
    install -d ${D}${nonarch_base_libdir}/firmware/axera
    install -m0644 ${B}/eip130.bin ${D}${nonarch_base_libdir}/firmware/axera/eip130.bin
}
FILES:${PN} = "${nonarch_base_libdir}/firmware/axera/eip130.bin"
