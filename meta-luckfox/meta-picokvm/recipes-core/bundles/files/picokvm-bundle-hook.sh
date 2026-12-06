#!/bin/sh
# RAUC hooks for the PicoKVM A/B SD card: accept only the layout the PicoKVM
# initramfs mounts, then put the slot's boot image (kernel, initramfs and DT)
# on the FAT partition next to the root just written. Recovery runs the
# installed copy of this hook with the same arguments.
set -eu
boot=${ONEKVM_BOOT_DIR:-/boot}

part_is() {
    [ "$(cat "/sys/class/block/mmcblk1p$1/start" 2>/dev/null)" = "$2" ] &&
        [ "$(cat "/sys/class/block/mmcblk1p$1/size" 2>/dev/null)" = "$3" ]
}
# The same disk ID and slot geometry the PicoKVM initramfs completes on the
# first boot.
ab_layout() {
    [ "$(od -An -tx1 -j440 -N4 /dev/mmcblk1 | tr -d ' \n')" = 4b504b4f ] &&
        part_is 1 32768 262144 && part_is 2 294912 524288 && part_is 3 819200 524288
}

case "${1:-}" in
    install-check)
        ! grep -qw 'onekvm.nfsroot=1' /proc/cmdline ||
            { echo 'Updates install only on a PicoKVM started from its SD card' >&2; exit 1; }
        ab_layout ||
            { echo 'The SD card does not have the PicoKVM A/B layout' >&2; exit 1; }
        mountpoint -q "$boot" ||
            { echo "The boot partition is not mounted at $boot" >&2; exit 1; }
        # Only the trial-capable U-Boot passes the build ID on.
        grep -q ' onekvm.build-id=' /proc/cmdline ||
            { echo 'The boot firmware on the SD card is too old; write a current SD image first' >&2; exit 1; }
        exit 0 ;;
    slot-post-install) ;;
    *) exit 0 ;;
esac

[ "${RAUC_SLOT_CLASS:-}" = rootfs ] || exit 0
case "${RAUC_SLOT_NAME:-}" in
    rootfs.0) slot=A ;;
    rootfs.1) slot=B ;;
    *) exit 1 ;;
esac
for argument in $(cat /proc/cmdline); do
    [ "$argument" != "rauc.slot=$slot" ] ||
        { echo 'Refusing to replace the running boot image' >&2; exit 1; }
done
lower=$(printf '%s' "$slot" | tr AB ab)
bundle=${RAUC_BUNDLE_MOUNT_POINT:?}
build=$(cat "$bundle/onekvm-picokvm-build-id")
case "$build" in ''|*[!A-Za-z0-9._-]*) echo 'Invalid build ID in the update' >&2; exit 1 ;; esac
[ -s "$bundle/onekvm-picokvm-boot-onekvm-picokvm.img" ]
mountpoint -q "$boot"
cp "$bundle/onekvm-picokvm-boot-onekvm-picokvm.img" "$boot/.boot-$lower.itb.new"
sync
mv -f "$boot/.boot-$lower.itb.new" "$boot/boot-$lower.itb"
# Slot B now holds this update; the first-boot copy from slot A must not replace it.
[ "$slot" != B ] || rm -f "$boot/onekvm/install-b"
sync
# A same-build reinstall must also discard stale image-owned overrides.
mkdir -p /mnt/storage/onekvm
printf '%s\n' "$build" >/mnt/storage/onekvm/.image-refresh-pending.new
mv -f /mnt/storage/onekvm/.image-refresh-pending.new /mnt/storage/onekvm/.image-refresh-pending
sync
