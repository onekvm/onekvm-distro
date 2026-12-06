#!/bin/sh

set -eu

export BB_ENV_PASSTHROUGH_ADDITIONS="${BB_ENV_PASSTHROUGH_ADDITIONS:-} ONEKVM_EDITION"

if [ -e /dev/kvm ] && [ "${USER_ID:-0}" -ne 0 ]; then
    kvm_gid=$(stat -c %g /dev/kvm)
    kvm_group=$(getent group "$kvm_gid" | cut -d: -f1)

    if [ -z "$kvm_group" ]; then
        kvm_group=onekvm-kvm
        groupadd --gid "$kvm_gid" "$kvm_group"
    fi

    usermod --append --groups "$kvm_group" builder
fi

# kas.sh prepares the layer repositories under its repository lock first.
if [ -n "${ONEKVM_KAS_CHECKOUT:-}" ]; then
    set -- checkout "$ONEKVM_KAS_CHECKOUT"
fi

exec /container-entrypoint "$@"
