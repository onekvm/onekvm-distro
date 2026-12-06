#!/bin/sh

set -eu

MACHINE=${MACHINE:-onekvm-qemux86-64}
BUILD_DIR=${KAS_BUILD_DIR:-/work/build}
DEPLOY_DIR="$BUILD_DIR/tmp/deploy/images/$MACHINE"
RESULTS_ROOT=${ONEKVM_TEST_RESULTS_DIR:-/work/test-results}
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
results_dir="$RESULTS_ROOT/oe-x86-build-repro-$timestamp"
mkdir -p "$results_dir"
results_dir=$(CDPATH= cd -- "$results_dir" && pwd)

record_artifacts() {
    (
        cd "$DEPLOY_DIR"
        sha256sum "onekvm-image-$MACHINE.rootfs.wic.qcow2" \
            "onekvm-bundle-$MACHINE.fwup" >"$results_dir/$1.sha256"
        sha256sum "onekvm-image-$MACHINE.rootfs.squashfs" bzImage \
            "onekvm-initramfs-$MACHINE.cpio.gz" >"$results_dir/$1.payload.sha256"
    )
}

echo "[1/3] sstate-hit rebuild"
bitbake onekvm-image onekvm-bundle >"$results_dir/sstate-hit.log" 2>&1
record_artifacts sstate-hit

echo "[2/3] clean top-level image and bundle rebuild"
bitbake -c cleansstate onekvm-image onekvm-bundle >"$results_dir/clean.log" 2>&1
bitbake onekvm-image onekvm-bundle >>"$results_dir/clean.log" 2>&1
record_artifacts clean
if cmp -s "$results_dir/sstate-hit.sha256" "$results_dir/clean.sha256"; then
    echo "top-level clean rebuild was byte-identical" >"$results_dir/reproducibility.txt"
else
    echo "top-level clean rebuild changed signed/disk container bytes" >"$results_dir/reproducibility.txt"
fi

echo "[3/3] no-network fetch audit and offline rebuild"
bitbake -R /repo/kas/offline.conf --runall=fetch onekvm-image onekvm-bundle \
    >"$results_dir/offline.log" 2>&1
bitbake -R /repo/kas/offline.conf onekvm-image onekvm-bundle \
    >>"$results_dir/offline.log" 2>&1
record_artifacts offline
cmp "$results_dir/clean.payload.sha256" "$results_dir/offline.payload.sha256"
if cmp -s "$results_dir/clean.sha256" "$results_dir/offline.sha256"; then
    echo "offline rebuild was byte-identical, including signed/disk containers" >>"$results_dir/reproducibility.txt"
else
    echo "offline rebuild preserved the payloads and changed signed/disk container bytes" >>"$results_dir/reproducibility.txt"
fi

grep -q 'all succeeded' "$results_dir/sstate-hit.log"
grep -q 'all succeeded' "$results_dir/clean.log"
grep -q 'all succeeded' "$results_dir/offline.log"

echo 'result=PASS' >"$results_dir/summary.txt"
echo "PASS: sstate, clean top-level and no-network build paths; offline payload hashes match"
echo "results=$results_dir"
