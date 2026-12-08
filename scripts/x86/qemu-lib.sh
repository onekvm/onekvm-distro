#!/bin/sh

QEMU_LIB_DIR=${QEMU_LIB_DIR:-${ONEKVM_DISTRO_DIR:+$ONEKVM_DISTRO_DIR/scripts/x86}}
QEMU_LIB_DIR=${QEMU_LIB_DIR:-${SCRIPT_DIR:-$(dirname -- "$0")}}
qemu_tools="ssh scp ssh-keygen"
qemu_mode=oe
if [ "${ONEKVM_PREBUILT_X86:-0}" = 1 ] || ! command -v runqemu >/dev/null 2>&1; then
    qemu_mode=host
    qemu_tools="$qemu_tools qemu-system-x86_64 qemu-img mcopy python3"
fi
for tool in $qemu_tools; do
    command -v "$tool" >/dev/null || {
        echo "Required QEMU test tool missing: $tool" >&2
        return 1
    }
done

qemu_pid=
qemu_accel=kvm
ssh_fixture=
ephemeral_feed_gpg=
ssh_opts="-p 2222 -o BatchMode=yes -o ConnectTimeout=1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
scp_opts="-O -P 2222 -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"

resolve_qemu_accel() {
    requested=${ONEKVM_QEMU_ACCEL:-auto}
    case "$requested" in
        kvm)
            if [ ! -c /dev/kvm ] || [ ! -r /dev/kvm ] || [ ! -w /dev/kvm ]; then
                echo "ONEKVM_QEMU_ACCEL=kvm requested, but /dev/kvm is not readable/writable" >&2
                return 1
            fi
            qemu_accel=kvm
            ;;
        tcg)
            qemu_accel=tcg
            ;;
        auto)
            if [ -c /dev/kvm ] && [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
                qemu_accel=kvm
            else
                qemu_accel=tcg
                echo "note: /dev/kvm unavailable; falling back to QEMU TCG software emulation" >&2
            fi
            ;;
        *)
            echo "unsupported ONEKVM_QEMU_ACCEL: $requested (expected auto, kvm, or tcg)" >&2
            return 1
            ;;
    esac
}

prepare_ssh_fixture() {
    if [ -z "$ssh_fixture" ]; then
        ssh_fixture=$(mktemp -d)
        ssh-keygen -q -t ed25519 -N '' -f "$ssh_fixture/key"
        printf 'set ssh authorized-key "%s"\n' "$(cat "$ssh_fixture/key.pub")" \
            >"$ssh_fixture/firstboot.txt"
    fi
}

enable_test_ssh() {
    # The factory preset disables SSH. Start it on the disposable test disk.
    sed -i '/^set cmdline=/ { / systemd.wants=dropbear.socket"$/! s/"$/ systemd.wants=dropbear.socket"/; }' "$1"
    grep -q '^set cmdline=.* systemd.wants=dropbear.socket"$' "$1"
}

prepare_oe_test_image() (
    # The first WIC partition is the EFI filesystem mounted at /boot.
    # Provision the key on the disposable disk through the normal firstboot
    # importer so the archived image and signed update remain pristine.
    native_root=$(find "$BUILD_DIR/tmp/work" -path '*/onekvm-image/*/recipe-sysroot-native/usr/bin/wic' -print -quit)
    native_root=${native_root%/usr/bin/wic}
    [ -n "$native_root" ] || { echo "Could not locate the x86 image's native WIC tools" >&2; return 1; }
    "$native_root/usr/bin/qemu-img" convert -O raw "$1" "$ssh_fixture/disk.wic"
    export PATH="$native_root/usr/bin:$PATH" BUILDDIR="$BUILD_DIR"
    esp="$ssh_fixture/disk.wic:1"
    wic cp "$ssh_fixture/firstboot.txt" "$esp/firstboot.txt" -n "$native_root"
    wic cp "$esp/EFI/BOOT/grub.cfg" "$ssh_fixture/grub.cfg" -n "$native_root"
    enable_test_ssh "$ssh_fixture/grub.cfg"
    wic cp "$ssh_fixture/grub.cfg" "$esp/EFI/BOOT/grub.cfg" -n "$native_root"
    "$native_root/usr/bin/qemu-img" convert -O qcow2 "$ssh_fixture/disk.wic" "$2"
)

prepare_host_test_image() (
    raw="$ssh_fixture/disk.wic"
    qemu-img convert -O raw "$1" "$raw"
    esp_offset=$(python3 - "$raw" <<'PY'
import struct
import sys

with open(sys.argv[1], "rb") as disk:
    disk.seek(512)
    header = disk.read(512)
    if len(header) != 512 or header[:8] != b"EFI PART":
        sys.exit("Expected a GPT disk with 512-byte sectors")
    entries_lba, entry_count, entry_size = struct.unpack_from("<QII", header, 72)
    if not entries_lba or not entry_count or entry_size < 128:
        sys.exit("Invalid GPT partition table")
    disk.seek(entries_lba * 512)
    entry = disk.read(48)
    if len(entry) != 48 or not any(entry[:16]):
        sys.exit("GPT partition 1 is missing")
    start_lba, end_lba = struct.unpack_from("<QQ", entry, 32)
    if not 0 < start_lba <= end_lba:
        sys.exit("Invalid GPT partition 1 range")
    print(start_lba * 512)
PY
    )
    export MTOOLS_SKIP_CHECK=1
    esp="$raw@@$esp_offset"
    mcopy -o -i "$esp" "$ssh_fixture/firstboot.txt" ::firstboot.txt
    mcopy -o -i "$esp" ::EFI/BOOT/grub.cfg "$ssh_fixture/grub.cfg"
    enable_test_ssh "$ssh_fixture/grub.cfg"
    mcopy -o -i "$esp" "$ssh_fixture/grub.cfg" ::EFI/BOOT/grub.cfg
    qemu-img convert -O qcow2 "$raw" "$2"
)

prepare_test_image() {
    prepare_ssh_fixture
    if [ "$qemu_mode" = host ]; then
        prepare_host_test_image "$@"
    else
        prepare_oe_test_image "$@"
    fi
    rm -f "$ssh_fixture/disk.wic"
}

cleanup_qemu() {
    if [ -n "$qemu_pid" ] && kill -0 "$qemu_pid" 2>/dev/null; then
        kill "$qemu_pid" 2>/dev/null || true
        wait "$qemu_pid" 2>/dev/null || true
    fi
    qemu_pid=
}

cleanup_test() {
    cleanup_qemu
    if [ -n "$ephemeral_feed_gpg" ]; then
        gpgconf --homedir "$ephemeral_feed_gpg" --kill gpg-agent || true
        ephemeral_feed_gpg=
    fi
    if [ -n "$ssh_fixture" ]; then
        rm -rf -- "$ssh_fixture"
        ssh_fixture=
    fi
}

guest() {
    # shellcheck disable=SC2086
    ssh $ssh_opts -i "$ssh_fixture/key" -o IdentitiesOnly=yes root@127.0.0.1 "$@"
}

copy_to_guest() {
    destination=$1
    shift
    # shellcheck disable=SC2086
    scp $scp_opts -i "$ssh_fixture/key" -o IdentitiesOnly=yes "$@" "root@127.0.0.1:$destination"
}

start_qemu() {
    image=$1
    qemuboot=$2
    log=$3
    [ -z "$qemu_pid" ] || { echo "QEMU is already running" >&2; return 1; }
    resolve_qemu_accel || return 1
    if [ "$qemu_mode" = host ]; then
        firmware="$(dirname -- "$qemuboot")/ovmf.qcow2"
        if [ ! -r "$firmware" ] && [ -n "${DEPLOY_DIR_IMAGE:-}" ]; then
            firmware="$DEPLOY_DIR_IMAGE/ovmf.qcow2"
        fi
        if [ ! -f "$ssh_fixture/ovmf.qcow2" ]; then
            [ -r "$firmware" ] || { echo "Missing QEMU firmware: $firmware" >&2; return 1; }
            cp -- "$firmware" "$ssh_fixture/ovmf.qcow2"
        fi
        if [ "$qemu_accel" = kvm ]; then
            set -- -cpu host -enable-kvm
        else
            set -- -cpu max -accel tcg
        fi
        qemu-system-x86_64 \
            -device virtio-net-pci,netdev=net0,mac=52:54:00:12:35:02 \
            -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2222-:22 \
            -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0 \
            -drive file="$image",if=virtio,format=qcow2 \
            -usb -device usb-tablet -usb -device usb-kbd \
            -drive if=pflash,format=qcow2,file="$ssh_fixture/ovmf.qcow2" \
            "$@" -machine q35,i8042=off -smp 4 -m 2048 \
            -serial mon:stdio -serial null -nographic >"$log" 2>&1 &
    elif [ "$qemu_accel" = kvm ]; then
        runqemu "$image" "$qemuboot" nographic slirp ovmf kvm >"$log" 2>&1 &
    else
        runqemu "$image" "$qemuboot" nographic slirp ovmf >"$log" 2>&1 &
    fi
    qemu_pid=$!
}

make_opkg_index() (
    feed_dir=$1
    build_work=${BUILD_DIR:-${KAS_BUILD_DIR:-/work/build}}/tmp/work
    indexer=
    if [ -d "$build_work" ]; then
        indexer=$(find "$build_work" -path '*/recipe-sysroot-native/usr/bin/opkg-make-index' -print -quit)
    fi
    if [ -n "$indexer" ] && [ -x "$indexer" ]; then
        "$indexer" --checksum sha256 -f -p "$feed_dir/Packages" "$feed_dir"
    else
        python3 "$QEMU_LIB_DIR/make-opkg-index.py" "$feed_dir" "$feed_dir/Packages"
    fi
    gzip -n -c "$feed_dir/Packages" >"$feed_dir/Packages.gz"
)

sign_test_feed() {
    feed_dir=$1
    if [ "${ONEKVM_PREBUILT_X86:-0}" != 1 ] && [ -r /work/signing/passphrase ]; then
        for gpg_home in /work/signing/gnupg-p256 /work/signing/gnupg; do
            if [ -d "$gpg_home" ]; then
                gpg --batch --yes --homedir "$gpg_home" --pinentry-mode loopback \
                    --passphrase-file /work/signing/passphrase \
                    --local-user 'OneKVM Development Feed <dev-feed@onekvm.local>' \
                    --armor --detach-sign --output "$feed_dir/Packages.asc" "$feed_dir/Packages"
                return
            fi
        done
    fi

    prepare_ssh_fixture
    feed_uid='OneKVM CI Test Feed <ci-feed@onekvm.local>'
    if [ -z "$ephemeral_feed_gpg" ]; then
        ephemeral_feed_gpg="$ssh_fixture/ephemeral-gpg"
        mkdir -m 0700 "$ephemeral_feed_gpg"
        gpg --batch --homedir "$ephemeral_feed_gpg" --pinentry-mode loopback --passphrase '' \
            --quick-generate-key "$feed_uid" nistp256 sign 0
        fingerprint=$(gpg --batch --homedir "$ephemeral_feed_gpg" --with-colons --list-keys "$feed_uid" |
            awk -F: '$1 == "fpr" { print $10; exit }')
        [ -n "$fingerprint" ] || return 1
        printf '%s:6:\n' "$fingerprint" |
            gpg --batch --homedir "$ephemeral_feed_gpg" --import-ownertrust
        gpg --batch --homedir "$ephemeral_feed_gpg" --armor --export "$feed_uid" \
            >"$ephemeral_feed_gpg/feed-public.asc"
    fi
    gpg --batch --yes --homedir "$ephemeral_feed_gpg" --pinentry-mode loopback --passphrase '' \
        --local-user "$feed_uid" --armor --detach-sign \
        --output "$feed_dir/Packages.asc" "$feed_dir/Packages"
}

install_test_feed_trust() (
    [ -n "$ephemeral_feed_gpg" ] || exit 0
    trust_stage=$(guest 'mktemp -d /tmp/onekvm-ci-feed.XXXXXX')
    trap 'guest "rm -rf -- \"$trust_stage\"" || true' EXIT
    copy_to_guest "$trust_stage/" "$ephemeral_feed_gpg/pubring.kbx" \
        "$ephemeral_feed_gpg/trustdb.gpg" "$ephemeral_feed_gpg/feed-public.asc"
    guest "set -eu
        install -d -m 0700 /etc/opkg/gpg /run/onekvm/opkg-gpg
        chmod 0700 /etc/opkg/gpg /run/onekvm/opkg-gpg
        for ring in /etc/opkg/gpg /run/onekvm/opkg-gpg; do
            install -m 0600 \"$trust_stage/pubring.kbx\" \"$trust_stage/trustdb.gpg\" \"\$ring/\"
        done
        install -m 0644 \"$trust_stage/feed-public.asc\" /etc/opkg/gpg/feed-public.asc
        chown -R root:root /etc/opkg/gpg /run/onekvm/opkg-gpg"
)

wait_for_ssh() {
    limit=${1:-300}
    if [ "$qemu_accel" = tcg ]; then
        limit=$((limit * 4))
    fi
    qemu_wait_attempt=0
    while [ "$qemu_wait_attempt" -lt "$limit" ]; do
        if ! kill -0 "$qemu_pid" 2>/dev/null; then
            echo "QEMU exited before SSH became ready" >&2
            return 1
        fi
        if guest true 2>/dev/null; then
            return 0
        fi
        qemu_wait_attempt=$((qemu_wait_attempt + 1))
        sleep 0.1
    done
    echo "SSH did not become ready" >&2
    return 1
}

wait_for_healthy_slot() {
    expected_slot=${1:-}
    limit=${2:-900}
    if [ "$qemu_accel" = tcg ]; then
        limit=$((limit * 4))
    fi
    qemu_wait_attempt=0
    while [ "$qemu_wait_attempt" -lt "$limit" ]; do
        if ! kill -0 "$qemu_pid" 2>/dev/null; then
            echo "QEMU exited while waiting for a healthy slot" >&2
            return 1
        fi
        if [ -n "$expected_slot" ]; then
            if guest "[ \"\$(cat /run/onekvm/slot 2>/dev/null || true)\" = '$expected_slot' ] && [ \"\$(systemctl is-active onekvm-rauc-health.service 2>/dev/null || true)\" = active ]" 2>/dev/null; then
                return 0
            fi
        elif guest '[ "$(systemctl is-active onekvm-rauc-health.service 2>/dev/null || true)" = active ]' 2>/dev/null; then
            return 0
        fi
        qemu_wait_attempt=$((qemu_wait_attempt + 1))
        sleep 0.1
    done
    echo "guest did not become healthy" >&2
    return 1
}

wait_for_qemu_exit() {
    limit=${1:-300}
    if [ "$qemu_accel" = tcg ]; then
        limit=$((limit * 4))
    fi
    qemu_wait_attempt=0
    while kill -0 "$qemu_pid" 2>/dev/null && [ "$qemu_wait_attempt" -lt "$limit" ]; do
        qemu_wait_attempt=$((qemu_wait_attempt + 1))
        sleep 0.1
    done
    if kill -0 "$qemu_pid" 2>/dev/null; then
        echo "QEMU did not exit" >&2
        return 1
    fi
    wait "$qemu_pid" 2>/dev/null || true
    qemu_pid=
}

stop_qemu() {
    for attempt in 1 2 3; do
        if ! kill -0 "$qemu_pid" 2>/dev/null || guest 'systemctl --no-block poweroff' >/dev/null 2>&1; then
            break
        fi
        sleep 0.5
    done
    wait_for_qemu_exit 600
}

power_cut_qemu() {
    child=$(ps -eo pid=,ppid=,comm= | awk -v parent="$qemu_pid" '$2 == parent && $3 ~ /^qemu-system/ { print $1; exit }')
    if [ -n "$child" ]; then
        kill -KILL "$child"
    else
        kill -KILL "$qemu_pid"
    fi
    wait_for_qemu_exit 300
}
