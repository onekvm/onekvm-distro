#!/bin/sh
set -eu
case "${1:-}" in
    install-check) ;;
    slot-post-install) [ "${RAUC_SLOT_CLASS:-}" = rootfs ] || exit 0 ;;
    *) exit 0 ;;
esac

layout=/usr/lib/onekvm/storage-layout.sh
[ -r "$layout" ] || { echo 'Missing Pro storage layout library' >&2; exit 1; }
. "$layout"
onekvm_storage_select && onekvm_storage_validate || { echo 'Invalid Pro boot medium' >&2; exit 1; }
case "$storage_media" in pro-sd|pro-emmc) ;; *) exit 1 ;; esac

if [ "$1" = install-check ]; then
    for device in "$root_a" "$root_b"; do
        [ "$(cat "/sys/class/block/${device##*/}/size")" = 262144 ] || {
            echo 'Pro rootfs slots must be 128 MiB; back up userdata and repartition older layouts offline first' >&2
            exit 1
        }
    done
    exit 0
fi
case "${RAUC_SLOT_NAME:-}" in
    rootfs.0) lower=a; slot=A; target_device=$root_a ;;
    rootfs.1) lower=b; slot=B; target_device=$root_b ;;
    *) exit 1 ;;
esac
[ "$slot" != "$storage_slot" ] || { echo 'Refusing to replace active boot payload' >&2; exit 1; }
[ "$(readlink -f "${RAUC_SLOT_DEVICE:-$target_device}")" = "$target_device" ] || exit 1
# Preserve the most recently running experimental Pro upper when switching
# from per-slot overlays to the shared Cube layout on the next boot.
for arg in $(cat /proc/cmdline); do
    case "$arg" in overlayrootisolated=A|overlayrootisolated=B)
        printf '%s\n' "$storage_slot" >/mnt/storage/.legacy-active-slot
        sync ;;
    esac
done
boot=${ONEKVM_BOOT_DIR:-/boot}
bundle=${RAUC_BUNDLE_MOUNT_POINT:?}
mountpoint -q "$boot"
build=$(cat "$bundle/pro-sd-build-id")
case "$build" in ''|*[!A-Za-z0-9._-]*) exit 1 ;; esac
for pair in "pro-sd-Image Image-$lower" "pro-sd.dtb ax630c-$lower.dtb" \
    "pro-sd-initramfs.uimg initramfs-$lower.uimg" \
    "pro-${storage_media#pro-}-boot-$lower.scr boot-$lower.scr" \
    "onekvm-recovery.zip recovery.zip"; do
    set -- $pair
    [ -s "$bundle/$1" ]
    cp "$bundle/$1" "$boot/$2"
    sync
done
# A same-build reinstall must also discard stale image-owned overrides on
# next boot, even if this slot's package database already names this image.
mkdir -p /mnt/storage/onekvm
printf '%s\n' "$build" >/mnt/storage/onekvm/.image-refresh-pending.new
mv -f /mnt/storage/onekvm/.image-refresh-pending.new /mnt/storage/onekvm/.image-refresh-pending
printf '%s\n' "$build" >"$boot/.build-id-$lower.new"
sync
mv -f "$boot/.build-id-$lower.new" "$boot/build-id-$lower"
sync
