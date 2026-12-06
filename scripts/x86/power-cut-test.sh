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
results_dir="$RESULTS_ROOT/oe-x86-power-cut-$timestamp"
mkdir -p "$results_dir"
source_image=$(readlink -f "$image_link")
qemuboot=$(readlink -f "$qemuboot_link")
bundle=$(readlink -f "$bundle_link")

test_image=
boot_number=0
current_log=

new_case() {
    name=$1
    cleanup_qemu
    test_image="$results_dir/onekvm-image-$MACHINE-$name.rootfs.wic.qcow2"
    prepare_test_image "$source_image" "$test_image"
    boot_number=0
}

start_vm_raw() {
    label=$1
    boot_number=$((boot_number + 1))
    current_log="$results_dir/$(basename "$test_image" .rootfs.wic.qcow2)-boot-$boot_number-$label.log"
    start_qemu "$test_image" "$qemuboot" "$current_log"
}

start_vm() {
    expected_slot=$1
    start_vm_raw "$expected_slot"
    wait_for_healthy_slot "$expected_slot" 900
    validate_guest "$expected_slot"
}

validate_guest() {
    expected_slot=$1
    guest "set -eu
        [ \"\$(cat /run/onekvm/slot)\" = '$expected_slot' ]
        [ \"\$(systemctl is-system-running)\" = running ]
        [ -z \"\$(systemctl --failed --no-legend --plain)\" ]
        grep -q ' / overlay rw[, ]' /proc/mounts
        test -L /etc/onekvm
        mountpoint -q /mnt/storage
        mountpoint -q /data
        curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status"
}

upload_bundle() {
    copy_to_guest /data/rauc/power-cut-test.fwup "$bundle"
    guest 'sync'
}

install_and_cut_at() {
    marker=$1
    install_log=$2
    guest 'rauc install /data/rauc/power-cut-test.fwup' >"$install_log" 2>&1 &
    install_pid=$!
    attempt=0
    while [ "$attempt" -lt 600 ]; do
        if grep -q "$marker" "$install_log" 2>/dev/null; then
            break
        fi
        if ! kill -0 "$install_pid" 2>/dev/null; then
            echo "RAUC install ended before marker: $marker" >&2
            wait "$install_pid" || true
            return 1
        fi
        attempt=$((attempt + 1))
        sleep 0.05
    done
    [ "$attempt" -lt 600 ] || { echo "RAUC marker timeout: $marker" >&2; return 1; }
    power_cut_qemu
    wait "$install_pid" 2>/dev/null || true
}

assert_a_not_switched() {
    guest 'set -eu
        [ "$(cat /run/onekvm/slot)" = A ]
        grub-editenv /boot/EFI/BOOT/grubenv list | grep -q "A_OK=1"'
}

echo "[1/5] power loss during bundle download"
new_case download
start_vm A
dd if="$bundle" bs=1M count=4 2>/dev/null | guest 'dd of=/data/rauc/partial.fwup bs=1M 2>/dev/null; sync'
guest '[ "$(stat -c %s /data/rauc/partial.fwup)" -eq 4194304 ]'
power_cut_qemu
start_vm A
assert_a_not_switched
if guest 'rauc info /data/rauc/partial.fwup' >"$results_dir/download-partial-rauc-info.txt" 2>&1; then
    echo "partial bundle was accepted" >&2
    exit 1
fi
stop_qemu

echo "[2/5] power loss while writing inactive rootfs"
new_case rootfs-write
start_vm A
upload_bundle
install_and_cut_at 'Copying image to rootfs.1' "$results_dir/rootfs-write-install.txt"
start_vm A
assert_a_not_switched
stop_qemu

echo "[3/5] power loss while writing inactive boot"
new_case boot-write
start_vm A
upload_bundle
install_and_cut_at 'Copying image to boot.1' "$results_dir/boot-write-install.txt"
start_vm A
assert_a_not_switched
stop_qemu

echo "[4/5] power loss after slot activation"
new_case slot-switch
start_vm A
upload_bundle
guest 'rauc install /data/rauc/power-cut-test.fwup' >"$results_dir/slot-switch-install.txt"
guest 'grub-editenv /boot/EFI/BOOT/grubenv list | grep -q "ORDER=B A"'
power_cut_qemu
start_vm B
guest 'rauc status' >"$results_dir/slot-switch-status.txt"
stop_qemu

echo "[5/5] power loss during first B boot before mark-good"
new_case first-boot
start_vm A
upload_bundle
guest 'rauc install /data/rauc/power-cut-test.fwup' >"$results_dir/first-boot-install.txt"
stop_qemu
start_vm_raw B-before-mark-good
attempt=0
while [ "$attempt" -lt 300 ]; do
    if grep -q "Booting .*OneKVM slot B" "$current_log" 2>/dev/null; then
        break
    fi
    if ! kill -0 "$qemu_pid" 2>/dev/null; then
        echo "QEMU exited before first B boot" >&2
        exit 1
    fi
    attempt=$((attempt + 1))
    sleep 0.05
done
[ "$attempt" -lt 300 ] || { echo "did not observe first B boot" >&2; exit 1; }
power_cut_qemu
start_vm A
guest 'grub-editenv /boot/EFI/BOOT/grubenv list' >"$results_dir/first-boot-grubenv.txt"
stop_qemu

for log in "$results_dir"/*.log; do
    [ -e "$log" ] || continue
    if grep -Eq 'error: .*grub-core|disk .*not found|unknown filesystem' "$log"; then
        echo "GRUB error found in $log" >&2
        exit 1
    fi
done

cat >"$results_dir/summary.txt" <<'EOF'
result=PASS
download_interruption=PASS
rootfs_write_power_loss=PASS
boot_write_power_loss=PASS
slot_switch_power_loss=PASS
first_B_boot_before_mark_good_power_loss=PASS
EOF

echo "PASS: download, rootfs write, boot write, slot switch and first-boot power cuts"
echo "results=$results_dir"
