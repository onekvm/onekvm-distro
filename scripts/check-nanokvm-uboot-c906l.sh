#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 <deployed NanoKVM U-Boot .config>" >&2
    exit 2
fi

for setting in CONFIG_TARGET_LICHEERV_NANO=y CONFIG_LMB=y CONFIG_LMB_LIMIT_DMA_BELOW_RAM_TOP=y; do
    if ! grep -Fxq "$setting" "$1"; then
        printf '%s: missing %s\n' "$1" "$setting" >&2
        exit 1
    fi
done

if grep -Fxq 'CONFIG_LMB_ARCH_MEM_MAP=y' "$1"; then
    printf '%s: the architecture overrides the LMB memory map\n' "$1" >&2
    exit 1
fi

printf '%s: NanoKVM LMB reserves RAM above the board RAM top\n' "$1"
