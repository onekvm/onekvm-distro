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
verity=0
if [ -f "$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.squashfs.verity" ]; then
    verity=1
fi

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
    if [ "$verity" = 1 ]; then
        guest 'set -eu
            mapper=$(sed -n "s|^/dev/\(dm-[0-9]*\) [^ ]* squashfs ro,.*|\1|p" /proc/mounts)
            test "$(cat /sys/class/block/$mapper/dm/name)" = onekvm-root
            case " $(cat /proc/cmdline) " in
                *" rauc.slot=A "*) slot=a ;;
                *" rauc.slot=B "*) slot=b ;;
                *) exit 1 ;;
            esac
            part=$(readlink -f /dev/disk/by-partlabel/rootfs_$slot)
            test -e "/sys/class/block/$mapper/slaves/${part##*/}"
            if [ "$slot" = b ]; then
                # FEC corrects the read in memory and leaves the raw block damaged.
                dd if=/dev/zero of=/tmp/zero-block bs=4096 count=1 2>/dev/null
                dd if="$part" bs=4096 count=1 2>/dev/null | cmp - /tmp/zero-block
                test "$(dd if=/dev/$mapper bs=4 count=1 2>/dev/null)" = hsqs
            fi'
    fi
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
if [ "$verity" = 1 ]; then
    echo "Inject a 4 KiB superblock fault into inactive B on the disposable disk"
    guest 'set -eu
        grep -qw rauc.slot=A /proc/cmdline
        part=/dev/disk/by-partlabel/rootfs_b
        test -b "$part"
        test "$(dd if="$part" bs=4 count=1 2>/dev/null)" = hsqs
        dd if=/dev/zero of="$part" bs=4096 count=1
        sync'
fi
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

if [ "$verity" = 1 ]; then
    echo "dm_verity_fec=PASS (B superblock recovered on read)" >>"$results_dir/summary.txt"
fi
echo "PASS: signed A->B update and automatic B->A rollback"
echo "results=$results_dir"
