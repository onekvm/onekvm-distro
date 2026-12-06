# Shared optional storage features. Board appends opt in explicitly.
FILESEXTRAPATHS:prepend := "${THISDIR}/onekvm-storage-modules:"
SRC_URI += "file://onekvm-storage-modules.cfg"

ONEKVM_STORAGE_KERNEL_SOURCE ?= "${S}"

do_configure_storage_modules() {
    # Preserve filesystems already built into a board's boot/recovery kernel.
    # In particular NFS root, ext4/exFAT, gadget configfs and userdata F2FS
    # must not become dependent on a package installed after the root is
    # mounted. Host SCSI/SD/USB storage is deliberately modular; MMC/SD
    # boot does not require the SCSI host stack.
    cp ${UNPACKDIR}/onekvm-storage-modules.cfg ${B}/onekvm-storage-modules.cfg
    for option in CONFIG_CONFIGFS_FS CONFIG_F2FS_FS CONFIG_FAT_FS CONFIG_MSDOS_FS CONFIG_VFAT_FS CONFIG_NFS_FS CONFIG_NLS_CODEPAGE_437 CONFIG_NLS_ISO8859_1 CONFIG_NLS_UTF8; do
        if grep -qx "${option}=y" ${B}/.config; then
            sed -i "s/^${option}=m$/${option}=y/" ${B}/onekvm-storage-modules.cfg
        fi
    done
    ${ONEKVM_STORAGE_KERNEL_SOURCE}/scripts/kconfig/merge_config.sh -m -O ${B} \
        ${B}/.config ${B}/onekvm-storage-modules.cfg
    # Some board defconfigs retain the legacy selector. Leaving it built-in
    # would select NTFS3=y again despite the explicit module setting above.
    if grep -qx 'CONFIG_NTFS_FS=y' ${B}/.config; then
        ${ONEKVM_STORAGE_KERNEL_SOURCE}/scripts/config --file ${B}/.config --module NTFS_FS
    fi
    unset CFLAGS CPPFLAGS CXXFLAGS LDFLAGS
    oe_runmake -C ${ONEKVM_STORAGE_KERNEL_SOURCE} O=${B} ARCH=${ARCH} \
        CROSS_COMPILE=${TARGET_PREFIX} HOSTCC="${BUILD_CC}" \
        HOSTCFLAGS="${BUILD_CFLAGS}" HOSTLDFLAGS="${BUILD_LDFLAGS}" olddefconfig
    for option in SCSI BLK_DEV_SD USB_STORAGE ISCSI_TCP TARGET_CORE ISCSI_TARGET BTRFS_FS XFS_FS NTFS3_FS FUSE_FS; do
        grep -qx "CONFIG_$option=m" ${B}/.config || bbfatal "optional storage driver CONFIG_$option must be modular"
    done
    for option in EXT4_FS EXFAT_FS; do
        grep -qx "CONFIG_$option=y" ${B}/.config || bbfatal "boot filesystem CONFIG_$option must be built-in"
    done
}
addtask configure_storage_modules after do_configure before do_compile

PACKAGES =+ "onekvm-kernel-module-storage-core onekvm-kernel-module-filesystems onekvm-kernel-module-iscsi"
SUMMARY:onekvm-kernel-module-storage-core = "Shared SCSI and checksum modules for optional storage"
SUMMARY:onekvm-kernel-module-filesystems = "Optional OneKVM local, FUSE and network filesystem modules"
SUMMARY:onekvm-kernel-module-iscsi = "OneKVM iSCSI TCP initiator and LIO target modules"
FILES:onekvm-kernel-module-storage-core = "${nonarch_base_libdir}/modules/*/updates/onekvm-storage-core"
FILES:onekvm-kernel-module-filesystems = "${nonarch_base_libdir}/modules/*/updates/onekvm-filesystems"
FILES:onekvm-kernel-module-iscsi = "${nonarch_base_libdir}/modules/*/updates/onekvm-iscsi"
RDEPENDS:onekvm-kernel-module-storage-core = "kmod onekvm-kernel-modules-base (= ${EXTENDPKGV})"
RDEPENDS:onekvm-kernel-module-filesystems = "kmod onekvm-kernel-module-storage-core (= ${EXTENDPKGV}) onekvm-kernel-module-cifs (= ${EXTENDPKGV})"
RDEPENDS:onekvm-kernel-module-iscsi = "kmod onekvm-kernel-module-storage-core (= ${EXTENDPKGV})"
RDEPENDS:onekvm-kernel-module-cifs:append = " onekvm-kernel-module-storage-core (= ${EXTENDPKGV})"
RPROVIDES:onekvm-kernel-module-storage-core = "kernel-module-md5 kernel-module-libmd5"
RPROVIDES:onekvm-kernel-module-cifs:remove = "kernel-module-md5 kernel-module-libmd5"
RPROVIDES:onekvm-kernel-module-filesystems = "kernel-module-btrfs kernel-module-xfs kernel-module-ntfs3 kernel-module-fuse kernel-module-cuse kernel-module-nfs kernel-module-nfsd"
RPROVIDES:onekvm-kernel-module-iscsi = "kernel-module-iscsi-tcp kernel-module-libiscsi kernel-module-libiscsi-tcp kernel-module-scsi-transport-iscsi kernel-module-target-core-mod kernel-module-iscsi-target-mod"
ALLOW_EMPTY:onekvm-kernel-module-storage-core = "1"

do_install:append() {
    for module_dir in ${D}${nonarch_base_libdir}/modules/*; do
        [ -d "$module_dir/kernel" ] || continue
        for prefix in "$module_dir/kernel/drivers/scsi/scsi_mod" \
            "$module_dir/kernel/drivers/scsi/scsi_common" "$module_dir/kernel/drivers/scsi/sd_mod"; do
            onekvm_mv_ko "$prefix" "$module_dir/updates/onekvm-storage-core" no || true
        done
        install -d "$module_dir/updates/onekvm-storage-core"
        # iSCSI CHAP requests MD5 through the crypto algorithm registry, so
        # modinfo cannot express this dependency. Keep its implementation in
        # shared storage support instead of requiring an SMB client install.
        for prefix in "$module_dir/updates/onekvm-cifs/md5" \
            "$module_dir/updates/onekvm-cifs/libmd5"; do
            onekvm_mv_ko "$prefix" "$module_dir/updates/onekvm-storage-core" no || true
        done
        for subtree in lib/raid6 lib/crypto lib/crc; do
            [ -d "$module_dir/kernel/$subtree" ] || continue
            find "$module_dir/kernel/$subtree" -name '*.ko' -exec mv -t "$module_dir/updates/onekvm-storage-core" {} +
        done
        install -d "$module_dir/updates/onekvm-storage-core"
        for prefix in "$module_dir"/kernel/lib/*.ko "$module_dir"/kernel/crypto/*.ko; do
            [ -f "$prefix" ] || continue
            mv "$prefix" "$module_dir/updates/onekvm-storage-core/"
        done
        install -d "$module_dir/updates/onekvm-iscsi"
        for prefix in "$module_dir/kernel/drivers/scsi/iscsi_tcp" \
            "$module_dir/kernel/drivers/scsi/libiscsi" "$module_dir/kernel/drivers/scsi/libiscsi_tcp" \
            "$module_dir/kernel/drivers/scsi/scsi_transport_iscsi"; do
            onekvm_mv_ko "$prefix" "$module_dir/updates/onekvm-iscsi" yes
        done
        find "$module_dir/kernel/drivers/target" -name '*.ko' -exec mv -t "$module_dir/updates/onekvm-iscsi" {} +
        install -d "$module_dir/updates/onekvm-filesystems"
        for subtree in btrfs xfs f2fs fat exfat ntfs3 fuse nfs nfs_common nfsd lockd configfs nls; do
            [ -d "$module_dir/kernel/fs/$subtree" ] || continue
            find "$module_dir/kernel/fs/$subtree" -name '*.ko' -exec mv -t "$module_dir/updates/onekvm-filesystems" {} +
        done
        if [ -d "$module_dir/kernel/net/sunrpc" ]; then
            find "$module_dir/kernel/net/sunrpc" -name '*.ko' -exec mv -t "$module_dir/updates/onekvm-filesystems" {} +
        fi
        find "$module_dir/kernel" -depth -type d -empty -exec rmdir {} \; 2>/dev/null || true
    done
}

# Derive dependencies from the actual packaged modules, including helpers
# shared with existing groups, rather than guessing from kernel versions.
python onekvm_storage_module_dependencies() {
    import subprocess
    from pathlib import Path
    root = Path(d.getVar("PKGDEST"))
    owners = {}
    runtime_packages = [pkg for pkg in (d.getVar("PACKAGES") or "").split()
                        if not pkg.endswith(("-dbg", "-src", "-dev", "-staticdev"))]
    for pkg in runtime_packages:
        for path in (root / pkg).rglob("*.ko"):
            if ".debug" in path.parts:
                continue
            owners[path.stem.replace("-", "_")] = pkg
    for pkg in runtime_packages:
        dependencies = set()
        for path in (root / pkg).rglob("*.ko"):
            if ".debug" in path.parts:
                continue
            names = subprocess.check_output([d.expand("${STAGING_DIR_NATIVE}${base_sbindir_native}/modinfo"), "-F", "depends", str(path)], text=True).strip()
            for name in names.split(","):
                if not name:
                    continue
                owner = owners.get(name.replace("-", "_"))
                if not owner:
                    bb.fatal("Unpackaged dependency %s of %s" % (name, path))
                if owner != pkg:
                    dependencies.add("%s (= %s)" % (owner, d.getVar("EXTENDPKGV")))
        if dependencies:
            d.appendVar("RDEPENDS:" + pkg, " " + " ".join(sorted(dependencies)))
}
PACKAGEFUNCS:prepend = "onekvm_storage_module_dependencies "

# Keep the generated single `depmod -a` scripts compatible with older
# extension-host preflight parsers. Kernel identity checks prevent live installs
# for another kernel; staged upgrade packages run only after that kernel boots.
