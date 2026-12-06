#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/qemu-lib.sh"
trap cleanup_test EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

MACHINE=${MACHINE:-onekvm-qemux86-64}
BUILD_DIR=${KAS_BUILD_DIR:-/work/build}
DEPLOY_DIR=${DEPLOY_DIR_IMAGE:-$BUILD_DIR/tmp/deploy/images/$MACHINE}
RESULTS_ROOT=${ONEKVM_TEST_RESULTS_DIR:-/work/test-results}

image_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.wic.qcow2"
qemuboot_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.qemuboot.conf"
bundle_link="$DEPLOY_DIR/onekvm-bundle-$MACHINE.fwup"
for artifact in "$image_link" "$qemuboot_link" "$bundle_link"; do
    [ -e "$artifact" ] || { echo "missing artifact: $artifact" >&2; exit 1; }
done

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
results_dir="$RESULTS_ROOT/oe-x86-ab-$timestamp"
mkdir -p "$results_dir"
test_image="$results_dir/onekvm-image-$MACHINE.rootfs.wic.qcow2"
qemuboot=$(readlink -f "$qemuboot_link")
bundle=$(readlink -f "$bundle_link")

prepare_test_image "$(readlink -f "$image_link")" "$test_image"

boot_number=0

start_vm() {
    expected_slot=$1
    boot_number=$((boot_number + 1))
    log="$results_dir/qemu-$boot_number-$expected_slot.log"
    start_qemu "$test_image" "$qemuboot" "$log"
    # A failed B health check reboots inside the same QEMU process. Wait for
    # both the expected final slot and its successful mark-good operation.
    wait_for_healthy_slot "$expected_slot" 900
}

validate_common() {
    guest 'set -eu
        [ "$(systemctl is-system-running)" = running ]
        [ -z "$(systemctl --failed --no-legend --plain)" ]
        grep -q " / overlay rw[, ]" /proc/mounts
        test -L /etc/onekvm
        mountpoint -q /mnt/storage
        mountpoint -q /data
        curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status
        root_build_id=$(cat /usr/share/onekvm/build-id)
        boot_build_id=$(sed -n "s/.*onekvm.build-id=\([^ ]*\).*/\1/p" /proc/cmdline)
        module_build_id=$(cat "/lib/modules/$(uname -r)/onekvm-build-id")
        [ "$root_build_id" = "$boot_build_id" ]
        [ "$root_build_id" = "$module_build_id" ]'
}

echo "[1/4] boot and validate slot A"
start_vm A
validate_common
guest 'printf "%s\n" ab-config-persisted >/etc/onekvm/oe-ab-test-marker; mkdir -p /data/onekvm/app-data/core; printf "%s\n" ab-data-persisted >/data/onekvm/app-data/core/oe-ab-test-marker; sync'

echo "[2/4] verify and install signed bundle into inactive slot B"
copy_to_guest /tmp/onekvm-update.fwup "$bundle"
guest 'rauc info /tmp/onekvm-update.fwup' >"$results_dir/rauc-info.txt"
guest 'rauc install /tmp/onekvm-update.fwup' >"$results_dir/rauc-install.txt"
guest 'grub-editenv /boot/EFI/BOOT/grubenv list' >"$results_dir/grubenv-after-install.txt"
stop_qemu

echo "[3/4] cold boot and validate updated slot B"
start_vm B
validate_common
guest 'set -eu
    [ "$(cat /etc/onekvm/oe-ab-test-marker)" = ab-config-persisted ]
    [ "$(cat /data/onekvm/app-data/core/oe-ab-test-marker)" = ab-data-persisted ]
    [ "$(readlink /var/lib/opkg)" = /run/onekvm/opkg ]
    [ "$(readlink /run/onekvm/opkg)" = /data/pkg-state/slots/B/opkg ]
    grub-editenv /boot/EFI/BOOT/grubenv list | grep -q "B_OK=1"'
guest 'rauc status' >"$results_dir/rauc-status-slot-b.txt"

echo "[4/4] inject a boot/rootfs build mismatch and verify automatic rollback"
guest 'set -eu
    mkdir -p /run/onekvm/boot-fault
    mount /dev/disk/by-partlabel/boot_b /run/onekvm/boot-fault
    printf "%s\n" "set onekvm_build_id=fault-injected" >/run/onekvm/boot-fault/slot.cfg
    sync
    umount /run/onekvm/boot-fault'
stop_qemu

start_vm A
validate_common
guest 'set -eu
    [ "$(cat /etc/onekvm/oe-ab-test-marker)" = ab-config-persisted ]
    [ "$(cat /data/onekvm/app-data/core/oe-ab-test-marker)" = ab-data-persisted ]
    [ "$(readlink /run/onekvm/opkg)" = /data/pkg-state/slots/A/opkg ]
    grub-editenv /boot/EFI/BOOT/grubenv list | grep -q "A_OK=1"
    grub-editenv /boot/EFI/BOOT/grubenv list | grep -q "B_OK=0"'
guest 'rauc status' >"$results_dir/rauc-status-after-rollback.txt"
guest 'journalctl -b -u onekvm-rauc-health.service -u onekvm-rauc-failure.service --no-pager' >"$results_dir/rollback-journal.txt"
stop_qemu

rollback_log="$results_dir/qemu-$boot_number-A.log"
grep -q "Booting .*OneKVM slot B" "$rollback_log"
grep -q "Failed to start .*Validate and confirm the booted OneKVM A/B slot" "$rollback_log"
grep -q "Booting .*OneKVM slot A" "$rollback_log"

for log in "$results_dir"/qemu-*.log; do
    if grep -Eq 'error: .*grub-core|disk .*not found|unknown filesystem' "$log"; then
        echo "GRUB error found in $log" >&2
        exit 1
    fi
done

cat >"$results_dir/summary.txt" <<'EOF'
result=PASS
update=A-to-B signed RAUC bundle
updated_slot=B healthy and marked good
fault=boot/rootfs build-ID mismatch
rollback=B-to-A automatic
config_data_persistence=PASS
slot_specific_opkg_state=PASS
EOF

echo "PASS: signed A->B update and automatic B->A rollback"
echo "results=$results_dir"
