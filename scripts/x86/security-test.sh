#!/bin/sh

set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$SCRIPT_DIR/qemu-lib.sh"

MACHINE=${MACHINE:-onekvm-qemux86-64}
BUILD_DIR=${KAS_BUILD_DIR:-/work/build}
DEPLOY_DIR=${DEPLOY_DIR_IMAGE:-$BUILD_DIR/tmp/deploy/images/$MACHINE}
RESULTS_ROOT=${ONEKVM_TEST_RESULTS_DIR:-/work/test-results}
FEED_UID="OneKVM Development Feed <dev-feed@onekvm.local>"

image_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.wic.qcow2"
qemuboot_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.qemuboot.conf"
bundle_link="$DEPLOY_DIR/onekvm-bundle-$MACHINE.fwup"
ipk_dir="$BUILD_DIR/tmp/deploy/ipk"
for artifact in "$image_link" "$qemuboot_link" "$bundle_link"; do
    [ -e "$artifact" ] || { echo "missing artifact: $artifact" >&2; exit 1; }
done

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
results_dir="$RESULTS_ROOT/oe-x86-security-$timestamp"
feeds_dir="$results_dir/feeds"
mkdir -p "$feeds_dir"
test_image="$results_dir/onekvm-image-$MACHINE-security.rootfs.wic.qcow2"
qemuboot=$(readlink -f "$qemuboot_link")
bundle=$(readlink -f "$bundle_link")

http_pid=
boot_number=0

cleanup() {
    if [ -n "$http_pid" ] && kill -0 "$http_pid" 2>/dev/null; then
        kill "$http_pid" 2>/dev/null || true
        wait "$http_pid" 2>/dev/null || true
    fi
    cleanup_test
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
prepare_test_image "$(readlink -f "$image_link")" "$test_image"

start_vm() {
    boot_number=$((boot_number + 1))
    log="$results_dir/qemu-$boot_number.log"
    start_qemu "$test_image" "$qemuboot" "$log"
    wait_for_healthy_slot "" 900
    guest 'set -eu
        [ "$(systemctl is-system-running)" = running ]
        [ -z "$(systemctl --failed --no-legend --plain)" ]
        curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status'
}

sign_index() {
    directory=$1
    gzip -n -c "$directory/Packages" >"$directory/Packages.gz"
    gpg --batch --yes --homedir /work/signing/gnupg --local-user "$FEED_UID" \
        --pinentry-mode loopback --passphrase-file /work/signing/passphrase \
        --armor --detach-sign --output "$directory/Packages.asc" "$directory/Packages"
}

configure_feed() {
    relative_url=$1
    guest "set -e
        printf '%s\\n' 'src/gz onekvm-metadata http://10.0.2.2:8080/$relative_url' \
            'src/gz onekvm-extensions http://10.0.2.2:8080/$relative_url' >/etc/opkg/onekvm-feed.conf
        rm -f /data/pkg-state/opkg/lists/* /run/onekvm/opkg-update.json"
}

expect_manager_reject() {
    name=$1
    shift
    if guest "$*" >"$results_dir/$name.txt" 2>&1; then
        echo "expected Plugin Manager rejection: $name" >&2
        exit 1
    fi
}

prepare_test_feeds() {
    mkdir -p "$feeds_dir/valid" "$feeds_dir/tampered" "$feeds_dir/expired" \
        "$results_dir/wrong-arch-work" "$feeds_dir/wrong-arch"
    smoke_ipk=$(find "$ipk_dir" -maxdepth 2 -name 'onekvm-extension-smoke_1.0.0-*_x86_64*.ipk' | sort | tail -1)
    metadata_ipk=$(find "$ipk_dir/all" -maxdepth 1 -name 'onekvm-feed-metadata_*.ipk' | sort | tail -1)
    indexer=$(find "$BUILD_DIR/tmp/work" -path '*/onekvm-image/*/recipe-sysroot-native/usr/bin/opkg-make-index' -print -quit)
    [ -n "$smoke_ipk" ] && [ -n "$metadata_ipk" ] && [ -x "$indexer" ] || {
        echo "missing security test packages or opkg-make-index" >&2
        exit 1
    }
    valid_feed="$feeds_dir/valid"
    cp "$smoke_ipk" "$metadata_ipk" "$valid_feed/"
    "$indexer" --checksum sha256 -f -p "$valid_feed/Packages" "$valid_feed"
    sign_index "$valid_feed"

    cp "$valid_feed/Packages" "$feeds_dir/tampered/Packages"
    printf '\n# tampered after signing\n' >>"$feeds_dir/tampered/Packages"
    gzip -n -c "$feeds_dir/tampered/Packages" >"$feeds_dir/tampered/Packages.gz"
    cp "$valid_feed/Packages.asc" "$feeds_dir/tampered/Packages.asc"

    sed 's/^X-OneKVM-Feed-Valid-Until:.*/X-OneKVM-Feed-Valid-Until: 2020-01-01T00:00:00Z/' \
        "$valid_feed/Packages" >"$feeds_dir/expired/Packages"
    sign_index "$feeds_dir/expired"

    work="$results_dir/wrong-arch-work"
    (cd "$work" && ar x "$smoke_ipk")
    mkdir -p "$work/control"
    tar -xzf "$work/control.tar.gz" -C "$work/control"
    sed -i 's/^Architecture:.*/Architecture: aarch64/' "$work/control/control"
    tar -czf "$work/control.tar.gz" -C "$work/control" .
    wrong_repo="$feeds_dir/wrong-arch"
    (cd "$work" && ar cr "$wrong_repo/$(basename "$smoke_ipk")" debian-binary control.tar.gz data.tar.gz)
    cp "$metadata_ipk" "$wrong_repo/"
    "$indexer" --checksum sha256 -f -p "$wrong_repo/Packages" "$wrong_repo"
    sign_index "$wrong_repo"
}

prepare_rauc_cases() {
    mkdir -p "$results_dir/rauc-alt"
    openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
        -keyout "$results_dir/rauc-alt/key.pem" \
        -out "$results_dir/rauc-alt/cert.pem" -days 30 \
        -subj '/CN=Untrusted OneKVM Test/' >/dev/null 2>&1
    native_rauc="$BUILD_DIR/tmp/sysroots-components/x86_64/rauc-native/usr/bin/rauc"
    [ -x "$native_rauc" ]
    "$native_rauc" resign --no-verify \
        --key="$results_dir/rauc-alt/key.pem" \
        --cert="$results_dir/rauc-alt/cert.pem" \
        "$bundle" "$results_dir/rauc-wrong-cert.fwup" >/dev/null
    cp "$bundle" "$results_dir/rauc-corrupt.fwup"
    python3 - "$results_dir/rauc-corrupt.fwup" <<'PY'
import sys

with open(sys.argv[1], "r+b") as bundle:
    bundle.seek(1024 * 1024)
    byte = bundle.read(1)
    if len(byte) != 1:
        sys.exit("RAUC bundle is too small for the corruption fixture")
    bundle.seek(-1, 1)
    bundle.write(bytes([byte[0] ^ 1]))
PY
    dd if="$bundle" of="$results_dir/rauc-unsigned.fwup" bs=1M count=4 2>/dev/null
}

prepare_test_feeds
prepare_rauc_cases
python3 -m http.server 8080 --bind 0.0.0.0 --directory "$feeds_dir" >"$results_dir/http.log" 2>&1 &
http_pid=$!
attempt=0
while [ "$attempt" -lt 100 ]; do
    if curl -fsS -o /dev/null http://127.0.0.1:8080/valid/Packages; then
        break
    fi
    attempt=$((attempt + 1))
    sleep 0.1
done
[ "$attempt" -lt 100 ] || { echo "feed HTTP server failed" >&2; exit 1; }

start_vm

guest 'set -eu
    grep -qx "option check_signature 1" /etc/opkg/opkg.conf
    grep -qx "option gpg_trust_level TrustAny" /etc/opkg/opkg.conf
    grep -qx "option signature_type gpg-asc" /etc/opkg/opkg.conf
    grep -qx "option gpg_dir /run/onekvm/opkg-gpg" /etc/opkg/opkg.conf
    test "$(stat -c %a /etc/opkg/gpg)" = 700
    test "$(stat -c %a /run/onekvm/opkg-gpg)" = 700
    test -w /run/onekvm/opkg-gpg/trustdb.gpg
    grep -q " /mnt/.rofs squashfs ro[, ]" /proc/mounts'

echo "[1/7] valid signed feed and extension lifecycle"
configure_feed valid
guest 'set +e
    opkg-key fingerprint
    gpg --batch --homedir /etc/opkg/gpg --with-colons --list-keys
    opkg -V4 update' >"$results_dir/opkg-trust-debug.txt" 2>&1 || true
guest 'onekvm-extension install onekvm-extension-smoke'
guest 'onekvm-extension validate smoke 1.0.0; onekvm-extension enable smoke; systemctl is-active --quiet onekvm-extension-smoke.service'
guest 'set -eu
    test -s /etc/onekvm/extensions/smoke.json
    mkdir -p /data/onekvm/app-data/smoke
    printf data >/data/onekvm/app-data/smoke/persist'

echo "[2/7] untrusted feed, option injection and local IPK rejection"
guest "printf '%s\\n' 'src/gz onekvm-metadata http://untrusted.invalid/feed' >/etc/opkg/onekvm-feed.conf"
expect_manager_reject untrusted-feed 'onekvm-extension install onekvm-extension-smoke'
guest "printf '%s\\n' 'option check_signature 0' >/etc/opkg/onekvm-feed.conf"
expect_manager_reject option-injection 'onekvm-extension install onekvm-extension-smoke'
expect_manager_reject local-ipk 'onekvm-extension install /tmp/onekvm-extension-smoke.ipk'

echo "[3/7] tampered signed feed rejection"
configure_feed tampered
expect_manager_reject tampered-feed 'onekvm-extension install onekvm-extension-smoke'
grep -q 'Bad signature' "$results_dir/tampered-feed.txt"

echo "[4/7] valid signature with expired metadata rejection"
configure_feed expired
expect_manager_reject expired-feed 'onekvm-extension install onekvm-extension-smoke'
grep -q 'feed expired at 2020-01-01T00:00:00Z' "$results_dir/expired-feed.txt"

echo "[5/7] signed wrong-architecture IPK rejection"
configure_feed wrong-arch
expect_manager_reject wrong-architecture 'onekvm-extension install onekvm-extension-smoke'

echo "[6/7] corrupt, unsigned and untrusted-certificate RAUC bundle rejection"
copy_to_guest /tmp/ "$bundle" "$results_dir/rauc-corrupt.fwup" \
    "$results_dir/rauc-unsigned.fwup" "$results_dir/rauc-wrong-cert.fwup"
guest "rauc info /tmp/$(basename "$bundle")" >"$results_dir/rauc-valid.txt"
if guest 'rauc install /tmp/rauc-corrupt.fwup' >"$results_dir/rauc-corrupt.fwup.txt" 2>&1; then
    echo "corrupt RAUC payload was installed" >&2
    exit 1
fi
for bad in rauc-unsigned.fwup rauc-wrong-cert.fwup; do
    if guest "rauc info /tmp/$bad" >"$results_dir/$bad.txt" 2>&1; then
        echo "invalid RAUC bundle was accepted: $bad" >&2
        exit 1
    fi
done

echo "[7/7] incompatible plugin does not start or block boot"
guest "sed -i 's/\"api_version\": 1/\"api_version\": 99/' /data/onekvm/apps/smoke/1.0.0/manifest.json; sync"
stop_qemu
start_vm
guest 'set -eu
    [ "$(onekvm-extension status smoke | sed -n "s/.*\"running\":[[:space:]]*\(true\|false\).*/\1/p")" = false ]
    if systemctl is-active --quiet onekvm-extension-smoke.service; then exit 1; fi
    [ -z "$(systemctl --failed --no-legend --plain)" ]
    curl -kfsS -o /dev/null https://127.0.0.1/api/auth/status'
expect_manager_reject plugin-auto-disable 'onekvm-extension validate smoke 1.0.0'
grep -q 'unsupported plugin API version 99' "$results_dir/plugin-auto-disable.txt"

guest "sed -i 's/\"api_version\": 99/\"api_version\": 1/' /data/onekvm/apps/smoke/1.0.0/manifest.json; onekvm-extension activate smoke 1.0.0; onekvm-extension enable smoke; onekvm-extension remove onekvm-extension-smoke"
guest 'set -eux
    [ -s /etc/onekvm/extensions/smoke.json ]
    [ "$(cat /data/onekvm/app-data/smoke/persist)" = data ]
    onekvm-extension purge smoke
    [ ! -e /etc/onekvm/extensions/smoke.json ]
    [ ! -e /data/onekvm/app-data/smoke ]' >"$results_dir/remove-and-purge.txt" 2>&1
stop_qemu

cat >"$results_dir/summary.txt" <<'EOF'
result=PASS
signed_feed_and_plugin_lifecycle=PASS
untrusted_feed_and_option_injection_rejected=PASS
tampered_and_expired_feed_rejected=PASS
local_and_wrong_architecture_ipk_rejected=PASS
corrupt_unsigned_wrong_certificate_rauc_rejected=PASS
incompatible_plugin_did_not_start_or_block_boot=PASS
EOF

echo "PASS: package feed, IPK, RAUC and incompatible plugin security policy"
echo "results=$results_dir"
