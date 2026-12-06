SUMMARY = "OneKVM device recovery mode"
DESCRIPTION = "Initramfs recovery gadget plus /boot recovery.zip web tools"
HOMEPAGE = "https://github.com/onekvm/onekvm-recovery"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"
PR = "r24"

SRC_URI = "git://github.com/onekvm/onekvm-recovery.git;protocol=https;branch=main"
SRCREV = "1ee24b619deac0771723377ca8a1f39409869063"

# A machine without Ethernet can carry only the offline firmware tools in
# its initramfs. Web Recovery puts its archive on the boot partition.
ONEKVM_RECOVERY_WEB ?= "1"
ONEKVM_RECOVERY_FIRMWARE ?= "1"
ONEKVM_RECOVERY_CONSOLE_INSTALL ?= "0"
ONEKVM_RECOVERY_PAYLOAD = "${@'1' if d.getVar('ONEKVM_RECOVERY_WEB') == '1' or d.getVar('ONEKVM_RECOVERY_CONSOLE_INSTALL') == '1' else '0'}"
# Display modules recovery.zip carries, as <file in DEPLOY_DIR_IMAGE> or
# <file>:<module name>. Board layers set it and add the deploy tasks that
# provide them to ONEKVM_RECOVERY_WEB_DEPENDS.
ONEKVM_RECOVERY_MODULES ?= ""

# Preview Recovery uses the current per-machine RAUC signing certificate.
# Stable Recovery requires operator-provisioned publisher pins.
FILESEXTRAPATHS:prepend := "/work/signing/rauc:"
ONEKVM_RECOVERY_IMAGE_CERT = "${@'image-publishers.cert.pem' if d.getVar('ONEKVM_RELEASE_CHANNEL') == 'stable' else 'development-p256.cert.pem'}"
SRC_URI:append = "${@' file://' + d.getVar('ONEKVM_RECOVERY_IMAGE_CERT') if d.getVar('ONEKVM_RECOVERY_PAYLOAD') == '1' and d.getVar('ONEKVM_RECOVERY_FIRMWARE') == '1' else ''}"

DEPENDS += "${@'openssl xz xz-native zlib' if d.getVar('ONEKVM_RECOVERY_PAYLOAD') == '1' else ''}"
DEPENDS += "${@'openssl-native onekvm-ui json-c' if d.getVar('ONEKVM_RECOVERY_WEB') == '1' else ''}"

COMPATIBLE_MACHINE = "^(onekvm-nanokvm|onekvm-nanokvm-pro|onekvm-nanokvm-go|onekvm-picokvm)$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit systemd deploy

ONEKVM_RECOVERY_WEB_DEPENDS = " \
    onekvm-storage-layout:do_deploy \
    onekvm-ui:do_deploy \
"
do_compile[depends] += "${@d.getVar('ONEKVM_RECOVERY_WEB_DEPENDS') if d.getVar('ONEKVM_RECOVERY_WEB') == '1' else ''}"
do_compile[depends] += "${@'onekvm-recovery-tools:do_image_complete' if d.getVar('ONEKVM_RECOVERY_PAYLOAD') == '1' and d.getVar('ONEKVM_RECOVERY_FIRMWARE') == '1' else ''}"

PACKAGES =+ "${PN}-initramfs ${PN}-boot"

do_compile() {
    ${CC} ${CPPFLAGS} ${CFLAGS} \
        ${S}/src/onekvm-recovery-read-key.c \
        ${LDFLAGS} -o onekvm-recovery-read-key
    ${CC} ${CPPFLAGS} ${CFLAGS} \
        ${S}/src/onekvm-recovery-boot-held.c \
        ${LDFLAGS} -o onekvm-recovery-boot-held
    [ "${ONEKVM_RECOVERY_PAYLOAD}" = 1 ] || exit 0
    if [ "${ONEKVM_RECOVERY_WEB}" = 1 ]; then
        ${CC} ${CPPFLAGS} ${CFLAGS} -DHAVE_OPENSSL \
            ${S}/src/onekvm-recovery-web.c ${S}/src/recovery-display.c ${S}/src/recovery-image.c ${S}/src/recovery-sha256.c ${S}/src/recovery-network.c \
            ${LDFLAGS} -lssl -lcrypto -ljson-c -lz -llzma -o onekvm-recovery-web
        ${CC} ${CPPFLAGS} ${CFLAGS} -DRECOVERY_NETWORK_MAIN \
            ${S}/src/recovery-network.c ${S}/src/recovery-sha256.c \
            ${LDFLAGS} -ljson-c -o onekvm-recovery-network-config
        ${CC} ${CPPFLAGS} ${CFLAGS} \
            ${S}/src/onekvm-recovery-oled.c ${S}/src/recovery-display.c ${S}/src/recovery-image.c \
            ${LDFLAGS} -lz -llzma -o onekvm-recovery-oled
        openssl req -x509 -newkey rsa:2048 -sha256 -days 3650 -nodes \
            -subj "/CN=OneKVM Recovery/" \
            -keyout recovery-key.pem -out recovery-cert.pem

        mkdir -p ${B}/ui-recovery
        if [ ! -f ${DEPLOY_DIR_IMAGE}/onekvm-ui-recovery-dist.tar.gz ]; then
            bbfatal "missing OneKVM recovery UI artifact from onekvm-ui"
        fi
        tar -C ${B}/ui-recovery -xzf ${DEPLOY_DIR_IMAGE}/onekvm-ui-recovery-dist.tar.gz
        if [ ! -f ${B}/ui-recovery/index.html ]; then
            bbfatal "missing OneKVM recovery UI artifact"
        fi
    fi
    ${CC} ${CPPFLAGS} ${CFLAGS} -DRECOVERY_SHA256_MAIN \
        ${S}/src/recovery-sha256.c \
        ${LDFLAGS} -o onekvm-recovery-sha256
    ${CC} ${CPPFLAGS} ${CFLAGS} -DRECOVERY_IMAGE_MAIN \
        ${S}/src/recovery-image.c ${S}/src/recovery-sha256.c \
        ${LDFLAGS} -lcrypto -lz -llzma -o onekvm-recovery-image

    payload=${B}/recovery-payload
    rm -rf "$payload"
    install -d \
        "$payload/usr/sbin" \
        "$payload/usr/lib" \
        "$payload/usr/lib/onekvm-initramfs" \
        "$payload/usr/share/onekvm-recovery" \
        "$payload/etc/onekvm-recovery"
    install -m0755 onekvm-recovery-sha256 "$payload/usr/sbin/onekvm-recovery-sha256"
    install -m0755 onekvm-recovery-image "$payload/usr/sbin/onekvm-recovery-image"
    install -m0755 ${S}/initramfs/onekvm-recovery-install-fwup \
        "$payload/usr/sbin/onekvm-recovery-install-fwup"
    install -m0755 ${S}/initramfs/onekvm-recovery-prepare-data \
        "$payload/usr/sbin/onekvm-recovery-prepare-data"
    if [ "${ONEKVM_RECOVERY_WEB}" = 1 ]; then
        install -m0755 onekvm-recovery-web "$payload/usr/sbin/onekvm-recovery-web"
        install -m0755 onekvm-recovery-oled "$payload/usr/sbin/onekvm-recovery-oled"
        install -m0755 onekvm-recovery-network-config "$payload/usr/sbin/onekvm-recovery-network-config"
        for script in onekvm-recovery-network onekvm-recovery-dhcp; do
            install -m0755 ${S}/initramfs/$script "$payload/usr/sbin/$script"
        done
        install -m0644 ${B}/ui-recovery/index.html \
            "$payload/usr/share/onekvm-recovery/index.html"
        install -m0600 recovery-key.pem "$payload/etc/onekvm-recovery/key.pem"
        install -m0644 recovery-cert.pem "$payload/etc/onekvm-recovery/cert.pem"
        install -m0644 ${DEPLOY_DIR_IMAGE}/onekvm-storage-layout.sh "$payload/usr/lib/onekvm-initramfs/storage-layout.sh"
        for module in ${ONEKVM_RECOVERY_MODULES}; do
            install -m0644 ${DEPLOY_DIR_IMAGE}/${module%%:*} "$payload/usr/lib/onekvm-initramfs/${module#*:}"
        done
    fi
    payload_libs="libssl.so.3 libcrypto.so.3 libz.so.1 liblzma.so.5"
    [ "${ONEKVM_RECOVERY_WEB}" != 1 ] || payload_libs="$payload_libs libjson-c.so.5"
    for lib in $payload_libs; do
        if [ -e ${STAGING_LIBDIR}/$lib ]; then
            cp -a ${STAGING_LIBDIR}/$lib* "$payload/usr/lib/"
        fi
    done
    # Keep the offline verifier outside both A/B initramfs copies. Reuse the
    # libc and OpenSSL already present in initramfs / recovery.zip.
    tools=${B}/recovery-tools
    rm -rf "$tools"
    mkdir -p "$tools/usr/lib"
    if [ "${ONEKVM_RECOVERY_FIRMWARE}" = 1 ]; then
    tar -C "$tools" -xzf ${DEPLOY_DIR_IMAGE}/onekvm-recovery-tools-${MACHINE}.tar.gz
    # Image package dependencies include GIO utilities, introspection, MIME
    # databases and their XML/C++ dependencies. Offline extraction needs only
    # RAUC's ELF dependency closure; retain soname symlinks and real libraries.
    python3 - "$tools" "${READELF}" <<'PY'
from pathlib import Path
import re
import subprocess
import sys

root = Path(sys.argv[1])
keep = set()
provided = {'libc.so', 'libssl.so.3', 'libcrypto.so.3', 'libz.so.1'}
def retain(path):
    relative = path.relative_to(root)
    if relative in keep:
        return
    keep.add(relative)
    if path.is_symlink():
        retain(path.resolve())
        return
    with path.open('rb') as source:
        header = source.read(256)
    if header.startswith(b'#!'):
        # Single-binary coreutils uses executable shebang entries for dd/od.
        # Preserve the interpreter and its ELF closure along with the entry.
        interpreter = header.split(b'\n', 1)[0][2:].split()[0].decode()
        if not interpreter.startswith('/'):
            raise RuntimeError('Recovery interpreter must be absolute: ' + interpreter)
        retain(root / interpreter.lstrip('/'))
        return
    output = subprocess.check_output([sys.argv[2], '-d', str(path)], text=True)
    for name in re.findall(r'\(NEEDED\).*\[([^\]]+)\]', output):
        if name in provided:
            continue
        candidates = [root / directory / name for directory in ('usr/lib', 'lib')]
        dependency = next((p for p in candidates if p.exists()), None)
        if dependency is None:
            raise RuntimeError('Missing Recovery library: ' + name)
        retain(dependency)
retain(root / 'usr/bin/rauc')
retain(root / 'usr/bin/unsquashfs')
# Recovery's minimal BusyBox lacks od's byte ranges and dd's fsync/notrunc.
# Keep these OE-built command entries and their interpreter when shared,
# outside the A/B initramfs.
for name in ('dd', 'od'):
    source = root / 'usr/bin' / (name + '.coreutils')
    target = root / 'usr/libexec/onekvm-recovery' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source.read_bytes())
    target.chmod(0o755)
    retain(target)
for path in root.rglob('*'):
    if (path.is_symlink() or path.is_file()) and path.relative_to(root) not in keep:
        path.unlink()
PY
    install -d "$payload/usr/libexec/onekvm-recovery"
    printf '%s\n' '#!/bin/sh' 'exec /usr/bin/unsquashfs -processors 1 -data-queue 8 -frag-queue 8 "$@"' \
        >"$payload/usr/libexec/onekvm-recovery/unsquashfs"
    chmod 0755 "$payload/usr/libexec/onekvm-recovery/unsquashfs"
    fi
    # Keep all large libraries in one XZ stream. Legacy Cube loaders remain
    # supported while new images use a 128 MiB FAT.
    for library in "$payload/usr/lib/"lib*.so*; do
        [ -e "$library" ] || continue
        mv "$library" "$tools/usr/lib/"
    done
    XZ_OPT='-6 -T1' tar -C "$tools" -cJf "$payload/usr/share/onekvm-recovery/tools.tar.xz" .
    python3 - "$payload" ${B}/recovery.zip <<'PY'
import os
import stat
import sys
import time
import zipfile

root, dest = sys.argv[1], sys.argv[2]
now = time.localtime()[:6]
with zipfile.ZipFile(dest, "w") as archive:
    for dirpath, _, files in os.walk(root):
        for name in files:
            path = os.path.join(dirpath, name)
            arc = os.path.relpath(path, root)
            mode = os.stat(path).st_mode
            info = zipfile.ZipInfo(arc.replace(os.sep, "/"), now)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | (mode & 0o777)) << 16
            with open(path, "rb") as handle:
                archive.writestr(info, handle.read())
PY
}

do_install() {
    if [ "${ONEKVM_RECOVERY_PAYLOAD}" = 1 ] && [ "${ONEKVM_RECOVERY_FIRMWARE}" = 1 ]; then
        install -Dm0644 ${UNPACKDIR}/${ONEKVM_RECOVERY_IMAGE_CERT} \
            ${D}${sysconfdir}/onekvm-recovery/image-publishers.pem
    fi
    install -Dm0755 ${S}/initramfs/20-recovery \
        ${D}/init.d/20-recovery
    install -Dm0755 ${S}/onekvm-recovery \
        ${D}${sbindir}/onekvm-recovery
    install -Dm0644 ${S}/systemd/onekvm-enter-recovery.service \
        ${D}${systemd_system_unitdir}/onekvm-enter-recovery.service
    install -Dm0755 ${S}/onekvm-factory-reset \
        ${D}${sbindir}/onekvm-factory-reset
    install -Dm0644 ${S}/systemd/onekvm-factory-reset.service \
        ${D}${systemd_system_unitdir}/onekvm-factory-reset.service
    install -Dm0755 ${S}/onekvm-recovery-console \
        ${D}${sbindir}/onekvm-recovery-console
    install -Dm0755 onekvm-recovery-read-key \
        ${D}${sbindir}/onekvm-recovery-read-key
    install -Dm0755 onekvm-recovery-boot-held \
        ${D}${sbindir}/onekvm-recovery-boot-held
    install -Dm0755 ${S}/initramfs/onekvm-recovery-erase-userdata \
        ${D}${sbindir}/onekvm-recovery-erase-userdata
    install -Dm0755 ${S}/initramfs/onekvm-recovery-clear-marker \
        ${D}${sbindir}/onekvm-recovery-clear-marker
    if [ "${ONEKVM_RECOVERY_PAYLOAD}" = 1 ]; then
        install -Dm0644 ${B}/recovery.zip \
            ${D}${datadir}/onekvm-recovery/recovery.zip
    fi
}

do_deploy() {
    [ "${ONEKVM_RECOVERY_WEB}" = 1 ] || exit 0
    install -Dm0644 ${B}/recovery.zip ${DEPLOYDIR}/onekvm-recovery.zip
}
addtask deploy after do_compile before do_build

FILES:${PN}-initramfs = "\
    /init.d/20-recovery \
    ${sbindir}/onekvm-recovery-console \
    ${sbindir}/onekvm-recovery-read-key \
    ${sbindir}/onekvm-recovery-boot-held \
    ${sbindir}/onekvm-recovery-erase-userdata \
    ${sbindir}/onekvm-recovery-clear-marker \
    ${sysconfdir}/onekvm-recovery/image-publishers.pem \
"
FILES:${PN}-boot = "${datadir}/onekvm-recovery/recovery.zip"
RDEPENDS:${PN}-initramfs = "\
    initramfs-framework-base \
    ${VIRTUAL-RUNTIME_base-utils} \
    e2fsprogs-mke2fs \
    f2fs-tools \
    onekvm-storage-layout \
    rauc-conf \
    util-linux-blockdev \
"

SYSTEMD_SERVICE:${PN} = "onekvm-enter-recovery.service onekvm-factory-reset.service"
SYSTEMD_AUTO_ENABLE:${PN} = "disable"

RDEPENDS:${PN} += "onekvm-core onekvm-storage-layout"
