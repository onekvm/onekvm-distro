#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/qemu-lib.sh"
trap cleanup_test EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

RUNS=${1:-20}
MACHINE=${MACHINE:-onekvm-qemux86-64}
BUILD_DIR=${KAS_BUILD_DIR:-/work/build}
DEPLOY_DIR=${DEPLOY_DIR_IMAGE:-$BUILD_DIR/tmp/deploy/images/$MACHINE}
RESULTS_ROOT=${ONEKVM_TEST_RESULTS_DIR:-/work/test-results}
MAX_TOTAL_P95_MS=${MAX_TOTAL_P95_MS:-3200}
MAX_HEALTH_P95_MS=${MAX_HEALTH_P95_MS:-3300}

case "$RUNS" in
    ''|*[!0-9]*|0) echo "RUNS must be a positive integer" >&2; exit 2 ;;
esac

image_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.wic.qcow2"
qemuboot_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.qemuboot.conf"
[ -e "$image_link" ] || { echo "missing image: $image_link" >&2; exit 1; }
[ -e "$qemuboot_link" ] || { echo "missing qemuboot config: $qemuboot_link" >&2; exit 1; }

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
results_dir="$RESULTS_ROOT/oe-x86-cold-boot-$timestamp"
mkdir -p "$results_dir"
results="$results_dir/boot-times.tsv"
test_image="$results_dir/onekvm-image-$MACHINE.rootfs.wic.qcow2"
qemuboot=$(readlink -f "$qemuboot_link")

prepare_test_image "$(readlink -f "$image_link")" "$test_image"
printf 'run\tkernel_ms\tuserspace_ms\ttotal_ms\thealth_ready_ms\n' >"$results"

duration_ms() {
    printf '%s\n' "$1" | awk '
        /ms$/ { sub(/ms$/, ""); printf "%.0f\n", $1; next }
        /s$/  { sub(/s$/, ""); printf "%.0f\n", $1 * 1000; next }
        { exit 1 }
    '
}

validate_guest() {
    guest 'set -eu
        [ "$(systemctl is-system-running)" = running ]
        [ -z "$(systemctl --failed --no-legend --plain)" ]
        [ "$(systemctl is-active onekvm-rauc-health.service)" = active ]
        [ "$(systemctl is-active systemd-networkd-wait-online.service || true)" = inactive ]
        grep -q " / overlay rw[, ]" /proc/mounts
        test -L /etc/onekvm
        mountpoint -q /mnt/storage
        mountpoint -q /data
        curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status
        awk '\''NR > 1 && $2 == "00000000" && $4 == "0003" { found=1 } END { exit !found }'\'' /proc/net/route
        rauc status >/dev/null'
}

percentile() {
    column=$1
    rank=$2
    tail -n +2 "$results" | cut -f "$column" | sort -n | sed -n "${rank}p"
}

export TERM=${TERM:-xterm}

run=1
while [ "$run" -le "$RUNS" ]; do
    log="$results_dir/qemu-$run.log"
    echo "[$run/$RUNS] cold boot"
    start_qemu "$test_image" "$qemuboot" "$log"

    wait_for_ssh 300

    attempt=0
    while [ "$attempt" -lt 450 ]; do
        if guest '[ "$(systemctl is-active onekvm-rauc-health.service 2>/dev/null || true)" = active ]' 2>/dev/null; then
            break
        fi
        attempt=$((attempt + 1))
        sleep 0.1
    done
    [ "$attempt" -lt 450 ] || { echo "RAUC health did not become active" >&2; exit 1; }

    validate_guest

    analyze=$(guest systemd-analyze | tr -d '\r')
    kernel_raw=$(printf '%s\n' "$analyze" | sed -n 's/.*in \([^ ]*\) (kernel).*/\1/p')
    userspace_raw=$(printf '%s\n' "$analyze" | sed -n 's/.*+ \([^ ]*\) (userspace).*/\1/p')
    total_raw=$(printf '%s\n' "$analyze" | sed -n 's/.*= \([^ ]*\)[[:space:]]*$/\1/p')
    health_us=$(guest "systemctl show onekvm-rauc-health.service -p ActiveEnterTimestampMonotonic --value" | tr -d '\r')

    kernel_ms=$(duration_ms "$kernel_raw")
    userspace_ms=$(duration_ms "$userspace_raw")
    total_ms=$(duration_ms "$total_raw")
    health_ms=$((health_us / 1000))
    printf '%s\t%s\t%s\t%s\t%s\n' "$run" "$kernel_ms" "$userspace_ms" "$total_ms" "$health_ms" >>"$results"
    printf '  kernel=%sms userspace=%sms total=%sms health-ready=%sms\n' \
        "$kernel_ms" "$userspace_ms" "$total_ms" "$health_ms"

    stop_qemu

    if grep -Eq 'error: .*grub-core|disk .*not found|unknown filesystem' "$log"; then
        echo "GRUB error found in $log" >&2
        exit 1
    fi
    run=$((run + 1))
done

p50_rank=$(((RUNS + 1) / 2))
p95_rank=$(((RUNS * 95 + 99) / 100))

kernel_p50=$(percentile 2 "$p50_rank")
kernel_p95=$(percentile 2 "$p95_rank")
userspace_p50=$(percentile 3 "$p50_rank")
userspace_p95=$(percentile 3 "$p95_rank")
total_p50=$(percentile 4 "$p50_rank")
total_p95=$(percentile 4 "$p95_rank")
health_p50=$(percentile 5 "$p50_rank")
health_p95=$(percentile 5 "$p95_rank")

result=PASS
if [ "$MAX_TOTAL_P95_MS" -gt 0 ] && [ "$total_p95" -gt "$MAX_TOTAL_P95_MS" ]; then
    echo "total P95 exceeded ${MAX_TOTAL_P95_MS}ms" >&2
    result=FAIL
fi
if [ "$MAX_HEALTH_P95_MS" -gt 0 ] && [ "$health_p95" -gt "$MAX_HEALTH_P95_MS" ]; then
    echo "health-ready P95 exceeded ${MAX_HEALTH_P95_MS}ms" >&2
    result=FAIL
fi

summary="$results_dir/summary.txt"
{
    echo "result=$result"
    echo "runs=$RUNS"
    echo "percentile_method=nearest-rank"
    echo "kernel_p50_ms=$kernel_p50"
    echo "kernel_p95_ms=$kernel_p95"
    echo "userspace_p50_ms=$userspace_p50"
    echo "userspace_p95_ms=$userspace_p95"
    echo "total_p50_ms=$total_p50"
    echo "total_p95_ms=$total_p95"
    echo "health_ready_p50_ms=$health_p50"
    echo "health_ready_p95_ms=$health_p95"
    echo "max_total_p95_ms=$MAX_TOTAL_P95_MS"
    echo "max_health_ready_p95_ms=$MAX_HEALTH_P95_MS"
} | tee "$summary"

[ "$result" = PASS ] || exit 1
echo "PASS: results saved in $results_dir"
