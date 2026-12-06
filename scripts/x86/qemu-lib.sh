#!/bin/sh

command -v runqemu >/dev/null
command -v ssh >/dev/null
command -v scp >/dev/null

qemu_pid=
ssh_fixture=
ssh_opts="-p 2222 -o BatchMode=yes -o ConnectTimeout=1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"
scp_opts="-O -P 2222 -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"

prepare_test_image() {
    source_image=$1
    test_disk=$2
    if [ -z "$ssh_fixture" ]; then
        ssh_fixture=$(mktemp -d)
        ssh-keygen -q -t ed25519 -N '' -f "$ssh_fixture/key"
        printf 'set ssh authorized-key "%s"\n' "$(cat "$ssh_fixture/key.pub")" \
            >"$ssh_fixture/firstboot.txt"
    fi

    # The first WIC partition is the EFI filesystem mounted at /boot.
    # Provision the key on the disposable disk through the normal firstboot
    # importer so the archived image and signed update remain pristine.
    native_root=$(find "$BUILD_DIR/tmp/work" -path '*/onekvm-image/*/recipe-sysroot-native/usr/bin/wic' -print -quit)
    native_root=${native_root%/usr/bin/wic}
    [ -n "$native_root" ] || { echo "Could not locate the x86 image's native WIC tools" >&2; return 1; }
    "$native_root/usr/bin/qemu-img" convert -O raw "$source_image" "$ssh_fixture/disk.wic"
    (
        export PATH="$native_root/usr/bin:$PATH" BUILDDIR="$BUILD_DIR"
        esp="$ssh_fixture/disk.wic:1"
        wic cp "$ssh_fixture/firstboot.txt" "$esp/firstboot.txt" -n "$native_root"
        wic cp "$esp/EFI/BOOT/grub.cfg" "$ssh_fixture/grub.cfg" -n "$native_root"
        # The factory preset disables SSH. Ask systemd to start the socket
        # only on this disposable disk, including reboots into the other slot.
        sed -i '/^set cmdline=/s/"$/ systemd.wants=dropbear.socket"/' "$ssh_fixture/grub.cfg"
        grep -q '^set cmdline=.* systemd.wants=dropbear.socket"$' "$ssh_fixture/grub.cfg"
        wic cp "$ssh_fixture/grub.cfg" "$esp/EFI/BOOT/grub.cfg" -n "$native_root"
    )
    "$native_root/usr/bin/qemu-img" convert -O qcow2 "$ssh_fixture/disk.wic" "$test_disk"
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
    if [ -n "$ssh_fixture" ]; then
        rm -f "$ssh_fixture/key" "$ssh_fixture/key.pub" "$ssh_fixture/firstboot.txt" \
            "$ssh_fixture/disk.wic" "$ssh_fixture/grub.cfg"
        rmdir "$ssh_fixture"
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
    runqemu "$image" "$qemuboot" nographic slirp ovmf kvm >"$log" 2>&1 &
    qemu_pid=$!
}

wait_for_ssh() {
    limit=${1:-300}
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
