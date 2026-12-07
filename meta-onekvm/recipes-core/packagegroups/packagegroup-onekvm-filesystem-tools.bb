SUMMARY = "Optional filesystem administration tools for OneKVM"
DESCRIPTION = "Feed-only tools for ext filesystems, Btrfs, XFS, F2FS, FAT/exFAT, NTFS, SquashFS, FUSE and network filesystems."
LICENSE = "GPL-3.0-only"
PACKAGE_ARCH = "${TUNE_PKGARCH}"

inherit packagegroup

do_build[recrdeptask] += "do_package_write_ipk"
RDEPENDS:${PN} = "\
    e2fsprogs e2fsprogs-mke2fs e2fsprogs-e2fsck \
    e2fsprogs-resize2fs e2fsprogs-tune2fs \
    btrfs-tools xfsprogs f2fs-tools dosfstools exfatprogs \
    ntfs-3g ntfsprogs squashfs-tools fuse3 fuse3-utils \
    nfs-utils nfs-utils-client nfs-utils-mount nfs-utils-stats \
    cifs-utils util-linux-mount util-linux-umount \
    util-linux-blkid util-linux-lsblk util-linux-findmnt \
"
