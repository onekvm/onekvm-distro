#!/bin/sh

set -eu

machine=${1:?usage: linux-menuconfig.sh MACHINE}
output_dir=/repo/.oe/menuconfig
env_dump=$(mktemp)
baseline=$(mktemp)
trap 'rm -f "$env_dump" "$baseline"' EXIT HUP INT TERM

bitbake -c configure virtual/kernel
bitbake -e virtual/kernel >"$env_dump"

get_bitbake_var() {
    sed -n "s/^$1=\"\(.*\)\"$/\1/p" "$env_dump" | tail -n 1
}

kernel_build=$(get_bitbake_var B)
kernel_source=$(get_bitbake_var SOPHGO_KERNEL_SOURCE)
if [ -z "$kernel_source" ] || [ ! -x "$kernel_source/scripts/diffconfig" ]; then
    kernel_source=$(get_bitbake_var S)
fi

[ -f "$kernel_build/.config" ] || {
    echo "kernel configure did not produce $kernel_build/.config" >&2
    exit 1
}
[ -x "$kernel_source/scripts/diffconfig" ] || {
    echo "cannot find scripts/diffconfig below kernel source: $kernel_source" >&2
    exit 1
}

printf 'Kernel menu source: %s\n' "$kernel_source"
printf 'Kernel menu build directory: %s\n' "$kernel_build"

cp "$kernel_build/.config" "$baseline"
bitbake -c menuconfig virtual/kernel

mkdir -p "$output_dir"
fragment="$output_dir/$machine.cfg"
"$kernel_source/scripts/diffconfig" "$baseline" "$kernel_build/.config" >"$fragment"

if [ -s "$fragment" ]; then
    echo "Saved kernel config fragment: $fragment"
else
    echo "No kernel configuration changes; empty fragment: $fragment"
fi
