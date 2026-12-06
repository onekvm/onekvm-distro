#!/bin/sh
set -eu

[ "${1:-}" = slot-post-install ] || exit 0
[ "${RAUC_SLOT_CLASS:-}" = rootfs ] || exit 0

case "${RAUC_SLOT_NAME:-}" in
    rootfs.0)
        boot_image=onekvm-nanokvm-boot-a-onekvm-nanokvm.itb
        boot_target=boot.sd
        build_target=build-id-a
        ;;
    rootfs.1)
        boot_image=onekvm-nanokvm-boot-b-onekvm-nanokvm.itb
        boot_target=boot-b.itb
        build_target=build-id-b
        ;;
    *)
        echo "unexpected NanoKVM rootfs slot: ${RAUC_SLOT_NAME:-unset}" >&2
        exit 1
        ;;
esac

bundle_dir=${RAUC_BUNDLE_MOUNT_POINT:?missing RAUC bundle mount point}
boot_dir=${ONEKVM_BOOT_DIR:-/boot}
image_source=$bundle_dir/$boot_image
build_source=$bundle_dir/onekvm-nanokvm-build-id

[ -s "$image_source" ]
[ -s "$build_source" ]
[ -d "$boot_dir" ]

build_id=$(cat "$build_source")
case "$build_id" in
    ''|*[!A-Za-z0-9._-]*)
        echo "invalid NanoKVM build ID" >&2
        exit 1
        ;;
esac

build_temporary=$boot_dir/.$build_target.rauc-new
trap 'rm -f "$build_temporary"' EXIT HUP INT TERM

# RAUC marks the inactive rootfs slot bad before this hook runs. Write its FIT
# in place so the same hook remains safe on legacy 32 MiB loader cards; the
# inactive slot is already marked bad before this hook runs.
cp "$image_source" "$boot_dir/$boot_target"
chmod 0644 "$boot_dir/$boot_target"
sync

if [ -s "$bundle_dir/onekvm-recovery.zip" ]; then
    cp "$bundle_dir/onekvm-recovery.zip" "$boot_dir/recovery.zip"
    chmod 0644 "$boot_dir/recovery.zip"
    sync
fi

printf '%s\n' "$build_id" >"$build_temporary"
chmod 0644 "$build_temporary"
sync
mv -f "$build_temporary" "$boot_dir/$build_target"
sync

trap - EXIT HUP INT TERM
