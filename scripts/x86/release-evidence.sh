#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
REPO_DIR=$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)
WORKSPACE_DIR=$("$REPO_DIR/scripts/build-config.sh" workspace)
if [ -f "$REPO_DIR/.git" ]; then
    common_gitdir=$(git -C "$REPO_DIR" rev-parse --path-format=absolute --git-common-dir)
    KAS_WORK_DIR=${KAS_WORK_DIR:-$(dirname -- "$common_gitdir")/.oe}
fi
KAS_WORK_DIR=${KAS_WORK_DIR:-$REPO_DIR/.oe}
MACHINE=${MACHINE:-onekvm-qemux86-64}
BUILD_DIR=${KAS_BUILD_DIR:-$KAS_WORK_DIR/build}
DEPLOY_DIR=${DEPLOY_DIR_IMAGE:-$BUILD_DIR/tmp/deploy/images/$MACHINE}
IPK_DIR=${DEPLOY_DIR_IPK:-$BUILD_DIR/tmp/deploy/ipk}
LICENSE_DIR=${DEPLOY_DIR_LICENSES:-$BUILD_DIR/tmp/deploy/licenses/onekvm_qemux86_64}
RESULTS_ROOT=${ONEKVM_TEST_RESULTS_DIR:-$KAS_WORK_DIR/test-results}
RELEASE_ROOT=${ONEKVM_RELEASE_ROOT:-$KAS_WORK_DIR/release}
release_id=${ONEKVM_RELEASE_ID:-$(date -u +%Y%m%dT%H%M%SZ)}
release_dir="$RELEASE_ROOT/$release_id"

case "$release_id" in
    ''|*[!A-Za-z0-9._-]*) echo "invalid release ID: $release_id" >&2; exit 2 ;;
esac
[ ! -e "$release_dir" ] || { echo "release directory already exists: $release_dir" >&2; exit 1; }

latest_pass() {
    pattern=$1
    latest=$(find "$RESULTS_ROOT" -maxdepth 1 -type d -name "$pattern" -print | LC_ALL=C sort | tail -n 1)
    [ -n "$latest" ] && [ -f "$latest/summary.txt" ] &&
        grep -Fxq 'result=PASS' "$latest/summary.txt" || {
        echo "latest test did not pass: $pattern" >&2
        exit 1
    }
    printf '%s\n' "$latest"
}

cold=$(latest_pass 'oe-x86-cold-boot-*')
ab=$(latest_pass 'oe-x86-ab-20*')
power=$(latest_pass 'oe-x86-power-cut-*')
security=$(latest_pass 'oe-x86-security-*')
storage=$(latest_pass 'oe-x86-storage-*')
cycles=$(latest_pass 'oe-x86-ab-cycles-*')
build_paths=$(latest_pass 'oe-x86-build-repro-*')
grep -Fxq "runs=${OE_X86_BOOT_RUNS:-20}" "$cold/summary.txt" || {
    echo "cold boot run count does not match acceptance configuration" >&2
    exit 1
}
grep -Fxq "rounds=${OE_X86_AB_CYCLES:-20}" "$cycles/summary.txt" || {
    echo "A/B cycle count does not match acceptance configuration" >&2
    exit 1
}

mkdir -p "$release_dir/artifacts" "$release_dir/ipk-feed" \
    "$release_dir/manifest" "$release_dir/sbom" \
    "$release_dir/licenses" "$release_dir/test-report"

require_file() {
    [ -f "$1" ] || { echo "missing release input: $1" >&2; exit 1; }
}

copy_artifact() {
    source=$1
    destination=$2
    require_file "$source"
    resolved=$(readlink -f "$source")
    cp --reflink=auto --sparse=always "$resolved" "$release_dir/artifacts/$destination"
    printf '%s <- %s\n' "$destination" "$(basename "$resolved")" >>"$release_dir/artifact-sources.txt"
}

image_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.wic.qcow2"
rootfs_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.squashfs"
bundle_link="$DEPLOY_DIR/onekvm-bundle-$MACHINE.fwup"
kernel_link="$DEPLOY_DIR/bzImage"
modules_link="$DEPLOY_DIR/modules-$MACHINE.tgz"
initramfs_link="$DEPLOY_DIR/onekvm-initramfs-$MACHINE.cpio.gz"
boot_link="$DEPLOY_DIR/onekvm-boot-image-$MACHINE.ext4"

copy_artifact "$image_link" onekvm-x86-disk.wic.qcow2
copy_artifact "$boot_link" onekvm-x86-boot.ext4
copy_artifact "$rootfs_link" onekvm-x86-rootfs.squashfs
copy_artifact "$bundle_link" onekvm-x86-update.fwup
copy_artifact "$kernel_link" onekvm-x86-bzImage
copy_artifact "$modules_link" onekvm-x86-modules.tgz
copy_artifact "$initramfs_link" onekvm-x86-initramfs.cpio.gz

for arch in all onekvm_qemux86_64 x86_64_generic-v3; do
    mkdir -p "$release_dir/ipk-feed/$arch"
    for index in Packages Packages.gz Packages.asc; do
        require_file "$IPK_DIR/$arch/$index"
        cp "$IPK_DIR/$arch/$index" "$release_dir/ipk-feed/$arch/$index"
    done
done

manifest_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.manifest"
testdata_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.testdata.json"
image_spdx_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.spdx.json"
initramfs_spdx_link="$DEPLOY_DIR/onekvm-initramfs-$MACHINE.spdx.json"
for source in "$manifest_link" "$testdata_link"; do
    require_file "$source"
    cp "$(readlink -f "$source")" "$release_dir/manifest/$(basename "$source")"
done
for source in "$image_spdx_link" "$initramfs_spdx_link"; do
    require_file "$source"
    cp "$(readlink -f "$source")" "$release_dir/sbom/$(basename "$source")"
done

image_basename=$(basename "$(readlink -f "$image_link")" .wic.qcow2)
image_license_dir="$LICENSE_DIR/$image_basename"
[ -d "$image_license_dir" ] || { echo "missing image license deployment: $image_license_dir" >&2; exit 1; }
cp -R "$image_license_dir/." "$release_dir/licenses/"

collect_result() {
    label=$1
    source_dir=$2
    destination="$release_dir/test-report/$label"
    mkdir -p "$destination"
    find "$source_dir" -maxdepth 1 -type f \( \
        -name 'summary.txt' -o -name '*.tsv' -o -name '*.sha256' -o \
        -name 'reproducibility.txt' -o -name 'rauc-status-*.txt' -o \
        -name '*grubenv.txt' -o -name '*journal.txt' -o \
        -name '*injection.txt' -o -name 'plugin-auto-disable.txt' -o \
        -name 'readonly-config.txt' -o -name 'remove-and-purge.txt' \
    \) -exec cp {} "$destination/" \;
    printf '%s=%s\n' "$label" "$(basename "$source_dir")" >>"$release_dir/test-report/index.txt"
}

collect_result cold-boot "$cold"
collect_result ab-smoke "$ab"
collect_result power-cut "$power"
collect_result security "$security"
collect_result storage "$storage"
collect_result ab-cycles "$cycles"
collect_result build-paths "$build_paths"

testdata=$(readlink -f "$testdata_link")
json_value() {
    sed -n "s/^[[:space:]]*\"$1\": \"\([^\"]*\)\",\{0,1\}$/\1/p" "$testdata" | head -n 1
}

record_repo() {
    name=$1
    directory=$2
    if [ -e "$directory/.git" ]; then
        commit=$(git -C "$directory" rev-parse HEAD)
        dirty=false
        [ -z "$(git -C "$directory" status --porcelain)" ] || dirty=true
        printf '%s=%s dirty=%s\n' "$name" "$commit" "$dirty"
    else
        printf '%s=MISSING dirty=unknown\n' "$name"
    fi
}

{
    echo "release_id=$release_id"
    echo "generated_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "machine=$MACHINE"
    echo "target_sys=$(json_value TARGET_SYS)"
    echo "distro_version=$(json_value DISTRO_VERSION)"
    echo "build_id=$(json_value ONEKVM_BUILD_ID)"
    echo "kas_container=${KAS_IMAGE:-ghcr.io/siemens/kas/kas:5.2}"
    echo "host=$(uname -srmo)"
    record_repo onekvm-distro "$REPO_DIR"
    record_repo onekvm-core "$WORKSPACE_DIR/onekvm-core"
    record_repo onekvm-ui "$WORKSPACE_DIR/onekvm-ui"
    record_repo onekvm-video-v4l2 "$WORKSPACE_DIR/onekvm-video-v4l2"
    record_repo bitbake "$KAS_WORK_DIR/bitbake"
    record_repo openembedded-core "$KAS_WORK_DIR/openembedded-core"
    record_repo meta-openembedded "$KAS_WORK_DIR/meta-openembedded"
    record_repo meta-rauc "$KAS_WORK_DIR/meta-rauc"
    echo "core_license=CLOSED"
    printf 'reproducibility=%s\n' "$(tail -n 1 "$build_paths/reproducibility.txt")"
} >"$release_dir/build-metadata.txt"

(
    cd "$release_dir"
    find . -type f ! -name SHA256SUMS -print | LC_ALL=C sort | while IFS= read -r file; do
        sha256sum "$file"
    done >SHA256SUMS
)

ln -sfn "$release_id" "$RELEASE_ROOT/latest"
echo "PASS: release evidence archived with SHA-256 manifest"
echo "release=$release_dir"
