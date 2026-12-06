#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/qemu-lib.sh"

MACHINE=${MACHINE:-onekvm-qemux86-64}
BUILD_DIR=${KAS_BUILD_DIR:-/work/build}
DEPLOY_DIR=${DEPLOY_DIR_IMAGE:-$BUILD_DIR/tmp/deploy/images/$MACHINE}
RESULTS_ROOT=${ONEKVM_TEST_RESULTS_DIR:-/work/test-results}

image_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.wic.qcow2"
qemuboot_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.qemuboot.conf"
[ -e "$image_link" ] && [ -e "$qemuboot_link" ] || { echo "missing x86 image" >&2; exit 1; }

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
results_dir="$RESULTS_ROOT/oe-x86-storage-$timestamp"
mkdir -p "$results_dir"
source_image=$(readlink -f "$image_link")
qemuboot=$(readlink -f "$qemuboot_link")
test_image=
current_log=

trap cleanup_test EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

new_case() {
    name=$1
    cleanup_qemu
    test_image="$results_dir/onekvm-image-$MACHINE-$name.rootfs.wic.qcow2"
    prepare_test_image "$source_image" "$test_image"
    current_log="$results_dir/$name.log"
}

start_raw() {
    start_qemu "$test_image" "$qemuboot" "$current_log"
}

start_healthy() {
    start_raw
    wait_for_healthy_slot "" 900
    guest 'set -eu
        [ -z "$(systemctl --failed --no-legend --plain)" ]
        curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status'
}

echo "[1/6] shared storage bind mount"
new_case shared-storage
start_healthy
guest 'set -eux
    mountpoint -q /mnt/storage
    [ "$(readlink /etc/onekvm)" = /mnt/storage/onekvm/config ]
    [ -f /mnt/storage/onekvm/.etc-migrated ]
    printf "%s\n" onekvm-persistent-config >/etc/onekvm/.storage-test
    grep -qx onekvm-persistent-config /mnt/storage/onekvm/config/.storage-test
    sync'
stop_qemu
start_healthy
guest 'grep -qx onekvm-persistent-config /etc/onekvm/.storage-test'
stop_qemu

echo "[2/6] schema migration and recovery from an incomplete config write"
new_case schema
start_healthy
guest 'set -eux
    config=/etc/onekvm/config.json
    version=$(sed -n "s/.*\"schema_version\": \([0-9]*\).*/\1/p" "$config")
    [ "$version" -gt 1 ]
    cp "$config" /tmp/config-before.json
    sed "s/\"schema_version\": $version/\"schema_version\": $((version - 1))/" /tmp/config-before.json >"$config"
    # A crash before the rename leaves an incomplete temporary file.
    printf "{" >"$config.tmp"
    systemctl restart onekvm.service
    attempt=0
    until grep -q "\"schema_version\": $version," "$config" &&
        curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status; do
        attempt=$((attempt + 1)); [ "$attempt" -lt 50 ]; sleep 0.1
    done
    cmp "$config" /tmp/config-before.json
    [ ! -e "$config.tmp" ]' >"$results_dir/schema-steps.txt" 2>&1
guest 'journalctl -u onekvm.service --no-pager' >"$results_dir/schema-journal.txt"
stop_qemu

echo "[3/6] read-only config rejects writes without damage"
new_case config-read-only
start_healthy
guest 'set -eu
    config_dir=$(readlink -f /etc/onekvm)
    before=$(sha256sum "$config_dir/config.json")
    mount --bind "$config_dir" "$config_dir"
    mount -o remount,bind,ro "$config_dir"
    if touch "$config_dir/.readonly-probe"; then exit 1; fi
    # Core has its own mount namespace. Start it with the read-only bind in place.
    systemctl restart onekvm.service
    status=$(curl -ksS -o /tmp/setup-error.json -w "%{http_code}" \
        -H "Content-Type: application/json" \
        -d "{\"hostname\":\"onekvm\",\"username\":\"admin\",\"password\":\"readonly-fixture\"}" \
        https://127.0.0.1/api/auth/setup)
    printf "HTTP %s\n" "$status"
    cat /tmp/setup-error.json
    [ "$status" = 500 ]
    grep -qi "save authentication settings: Read-only file system" /tmp/setup-error.json
    [ "$before" = "$(sha256sum "$config_dir/config.json")" ]
    curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status
    umount "$config_dir"' >"$results_dir/readonly-config.txt" 2>&1
stop_qemu

echo "[4/6] full userdata does not corrupt config or stop the API"
new_case userdata-full
start_healthy
guest 'set -eu
    config_before=$(sha256sum /etc/onekvm/config.json)
    dd if=/dev/zero of=/data/.fill bs=1M 2>/dev/null || true
    if dd if=/dev/zero of=/data/.enospc bs=4096 count=1 2>/dev/null; then
        echo "userdata still accepts writes after the fill" >&2
        exit 1
    fi
    [ "$config_before" = "$(sha256sum /etc/onekvm/config.json)" ]
    curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status
    rm -f /data/.fill /data/.enospc
    sync'
stop_qemu

corrupt_and_expect_diagnostic() {
    label=$1
    mountpoint=$2
    partlabel=$3
    new_case "$label-corrupt"
    start_healthy
    start_sector=$(guest "device=\$(readlink -f /dev/disk/by-partlabel/$partlabel); cat /sys/class/block/\${device##*/}/start")
    case "$start_sector" in *[!0-9]*|'') echo "invalid $partlabel start sector" >&2; return 1 ;; esac
    stop_qemu
    offset=$((start_sector * 512))
    qemu_io="$BUILD_DIR/tmp/sysroots-components/x86_64/qemu-system-native/usr/bin/qemu-io"
    [ -x "$qemu_io" ] || { echo "missing qemu-io-native" >&2; return 1; }
    "$qemu_io" -f qcow2 -c "write -P 0 $offset 4M" "$test_image" \
        >"$results_dir/$label-corrupt-injection.txt"
    start_raw
    attempt=0
    while [ "$attempt" -lt 600 ]; do
        if grep -Eq "OverlayRoot mounting failed|emergency mode|Failed to mount .*$mountpoint|Dependency failed for .*persistent storage" "$current_log"; then
            cleanup_qemu
            return
        fi
        kill -0 "$qemu_pid" 2>/dev/null || break
        attempt=$((attempt + 1))
        sleep 0.1
    done
    echo "$label corruption lacked diagnostic state" >&2
    return 1
}

echo "[5/6] malformed configuration is preserved and exposed as a service failure"
new_case config-corrupt
start_healthy
guest 'set -eu
    config=/etc/onekvm/config.json
    cp "$config" /tmp/config-good.json
    printf "{" >"$config"
    before=$(sha256sum "$config")
    systemctl restart onekvm.service || :
    attempt=0
    until systemctl is-failed --quiet onekvm.service; do
        attempt=$((attempt + 1)); [ "$attempt" -lt 50 ]; sleep 0.1
    done
    [ "$before" = "$(sha256sum "$config")" ]
    cp /tmp/config-good.json "$config"
    systemctl reset-failed onekvm.service
    systemctl start onekvm.service
    curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status' >"$results_dir/config-corrupt-injection.txt" 2>&1
stop_qemu

echo "[6/6] corrupt userdata filesystem enters diagnostic state"
corrupt_and_expect_diagnostic userdata /data userdata

cat >"$results_dir/summary.txt" <<'EOF'
result=PASS
shared_storage_bind_mount=PASS
schema_migration_and_interruption_recovery=PASS
readonly_config=PASS
full_userdata=PASS
malformed_configuration_rejected_without_data_loss=PASS
corrupt_userdata_diagnostic_state=PASS
EOF

echo "PASS: schema transaction and persistent storage failures"
echo "results=$results_dir"
