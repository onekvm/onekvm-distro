#!/bin/sh
set -eu

case "${1:-}" in
    slot-post-install)
        ;;
    *)
        exit 0
        ;;
esac

case "${RAUC_SLOT_NAME:-}" in
    boot.0) label=boot_a ;;
    boot.1) label=boot_b ;;
    *)
        echo "unexpected boot slot: ${RAUC_SLOT_NAME:-unset}" >&2
        exit 1
        ;;
esac

# The same boot image is valid for either child slot. Restore the slot-local
# filesystem identity after writing it so GRUB can locate it by label.
tune2fs -U random -L "$label" "$RAUC_SLOT_DEVICE"
