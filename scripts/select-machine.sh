#!/bin/sh

set -eu

repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
env_file=${1:-$repo_dir/.env}
requested_machine=${2:-}

machines='onekvm-nanokvm NanoKVM_(SG2002)
onekvm-picokvm PicoKVM_(RV1106)
onekvm-nanokvm-pro NanoKVM_Pro_(AX630C)
onekvm-nanokvm-go NanoKVM_Go_(AX620Q)
onekvm-qemux86-64 QEMU_x86-64'

machine_is_valid() {
    printf '%s\n' "$machines" | while read -r machine description; do
        [ "$machine" = "$1" ] && exit 0
    done
}

current_machine=onekvm-nanokvm
if [ -r "$env_file" ]; then
    configured=$(sed -n 's/^ONEKVM_MACHINE=//p' "$env_file" | tail -n 1)
    configured=$(printf '%s' "$configured" | tr -d '\"' | tr -d "'")
    [ -z "$configured" ] || current_machine=$configured
fi

if [ -n "$requested_machine" ]; then
    selected=$requested_machine
elif [ -t 0 ] && [ -t 1 ] && command -v dialog >/dev/null 2>&1; then
    dialog_args=
    while read -r machine description; do
        dialog_args="$dialog_args $machine $description"
    done <<EOF
$machines
EOF
    # Machine identifiers and descriptions contain no shell metacharacters.
    # shellcheck disable=SC2086
    selected=$(dialog --stdout --title "OneKVM machine" \
        --default-item "$current_machine" \
        --menu "Select the build machine" 16 72 8 $dialog_args) || exit $?
elif [ -t 0 ] && [ -t 1 ] && command -v whiptail >/dev/null 2>&1; then
    dialog_args=
    while read -r machine description; do
        dialog_args="$dialog_args $machine $description"
    done <<EOF
$machines
EOF
    # shellcheck disable=SC2086
    selected=$(whiptail --title "OneKVM machine" \
        --default-item "$current_machine" \
        --menu "Select the build machine" 16 72 8 $dialog_args \
        3>&1 1>&2 2>&3) || exit $?
elif [ -t 0 ] && [ -t 1 ]; then
    echo "Select the build machine:"
    number=0
    while read -r machine description; do
        number=$((number + 1))
        marker=' '
        [ "$machine" = "$current_machine" ] && marker='*'
        printf ' %s %d) %-20s %s\n' "$marker" "$number" "$machine" "$(printf '%s' "$description" | tr '_' ' ')"
    done <<EOF
$machines
EOF
    printf 'Number [%s]: ' "$current_machine"
    read -r answer || exit 1
    case "$answer" in
        '') selected=$current_machine ;;
        *[!0-9]*) selected=$answer ;;
        *) selected=$(printf '%s\n' "$machines" | awk -v n="$answer" 'NR == n { print $1 }') ;;
    esac
else
    echo "interactive terminal required" >&2
    echo "non-interactive usage: make config machine MACHINE=onekvm-nanokvm" >&2
    exit 2
fi

if ! machine_is_valid "$selected"; then
    echo "unsupported machine: $selected" >&2
    exit 2
fi

mkdir -p "$(dirname -- "$env_file")"
env_tmp=$(mktemp "$env_file.tmp.XXXXXX")
trap 'rm -f "$env_tmp"' EXIT HUP INT TERM
if [ -r "$env_file" ]; then
    sed '/^ONEKVM_MACHINE=/d' "$env_file" >"$env_tmp"
fi
printf 'ONEKVM_MACHINE=%s\n' "$selected" >>"$env_tmp"
mv "$env_tmp" "$env_file"
trap - EXIT HUP INT TERM

printf 'Selected %s (saved in %s)\n' "$selected" "$env_file"
