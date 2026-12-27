#!/usr/bin/env bash
# Install local build outputs only inside a disposable x86 guest.
set -euo pipefail
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
source "$SCRIPT_DIR/qemu-lib.sh"
MACHINE=onekvm-qemux86-64
BUILD_DIR=${KAS_BUILD_DIR:-/work/build}
DEPLOY_DIR=${DEPLOY_DIR_IMAGE:-$BUILD_DIR/tmp/deploy/images/$MACHINE}
ipks=${DEPLOY_DIR_IPK:-$BUILD_DIR/tmp/deploy/ipk}
prefix="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs"
root=${ONEKVM_TEST_RESULTS_DIR:-/work/test-results}
mkdir -p "$root"
if [[ -n ${ONEKVM_X86_ATTEMPT:-} ]]; then
    results_dir="$root/oe-x86-video-$ONEKVM_X86_ATTEMPT"
    mkdir -m 700 "$results_dir"
else
    results_dir=$(mktemp -d "$root/oe-x86-video-XXXXXX")
fi
disk="$results_dir/onekvm-image-$MACHINE.rootfs.wic.qcow2"
cleanup() {
    cleanup_test
    rm -f "$disk"
    echo "results=$results_dir"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

standalone=(vnc rdp sunshine)
ids=("${standalone[@]}" rustdesk rtsp)
packages=()
add_package() {
    local package=$1
    local -a files
    files=("$ipks"/*/"${package}_"*.ipk)
    if [[ ${#files[@]} != 1 || ! -f ${files[0]} ]]; then
        echo "Expected one IPK for $package under $ipks" >&2
        exit 1
    fi
    packages+=("${files[0]}")
}
for package in libjson-c5 "${ids[@]/#/onekvm-extension-}"; do
    add_package "$package"
done
# Select the known system-library fixture before installation. Never retry a
# rejected extension-host transaction with opkg.
rdp_install=$(python3 "$SCRIPT_DIR/video-probe.py" rdp-install "$ipks"/*/onekvm-extension-rdp_*.ipk)
if [[ $rdp_install == opkg ]]; then
    add_package uriparser
    add_package onekvm-freerdp
fi
sha256sum "${packages[@]}" >"$results_dir/packages.sha256"
prepare_test_image "$(readlink -f "$prefix.wic.qcow2")" "$disk"
start_qemu "$disk" "$prefix.qemuboot.conf" "$results_dir/qemu.log"
wait_for_healthy_slot
guest 'mkdir -m 700 /run/video-ipks'
copy_to_guest /run/video-ipks/ "${packages[@]}"
guest 'cd /run/video-ipks && opkg install libjson-c5_*.ipk'

finish_extension() {
    local id=$1
    guest "set -e
        onekvm-extension health $id
        onekvm-extension disable $id
        onekvm-extension remove onekvm-extension-$id
        onekvm-extension purge $id"
    # systemd identifies the failing service even if the kernel shortens the
    # process name or a restart hides the failure from the health check.
    guest 'journalctl -b -o cat --no-pager _PID=1' |
        python3 "$SCRIPT_DIR/video-probe.py" guest-log "$results_dir" "$id" --journal
    echo "$id PASS" | tee -a "$results_dir/summary.txt"
}

start_extension() {
    local id=$1 extra=
    echo "Checking $id"
    if [[ $id == rdp && $rdp_install == opkg ]]; then
        echo "Testing legacy RDP with system FreeRDP via opkg" | tee -a "$results_dir/summary.txt"
        guest 'set -e
            cd /run/video-ipks
            opkg install uriparser_*.ipk onekvm-freerdp_*.ipk onekvm-extension-rdp_*.ipk
            onekvm-extension activate rdp'
    else
        # Permit the locally built unsigned IPK only for this guest transaction.
        guest "set -e
            set -- /run/video-ipks/onekvm-extension-${id}_*.ipk
            marker=/run/onekvm/allow-unsigned-extension-packages
            umask 077
            trap 'rm -f \"\$marker\"' EXIT
            : >\"\$marker\"
            onekvm-extension install-local --enable-after-install=false <\"\$1\""
    fi
    guest "onekvm-extension validate $id"
    case $id in
        rustdesk) extra=",\"access_control_enabled\":true,\"password\":\"$rustdesk_password\",\"fps\":30,\"max_clients\":2" ;;
        # The simulated encoder is H.264 only. RTSP must use Core's actual
        # codec for SDP and RTP even if the saved preference is H.265.
        rtsp) extra=',"codec":"h265"' ;;
        rdp) extra=",\"password\":\"$(openssl rand -hex 16)\"" ;;
    esac
    printf '{"settings":{"service_enabled":true,"listen_address":"127.0.0.1"%s}}\n' "$extra" |
        guest "onekvm-extension configure $id" >/dev/null
    guest "onekvm-extension enable $id"
    # Use SSH stdio forwarding so the guest ports stay private.
    python3 "$SCRIPT_DIR/video-probe.py" "$id" ssh $ssh_opts -i "$ssh_fixture/key" -o IdentitiesOnly=yes
}

for id in "${standalone[@]}"; do
    start_extension "$id"
    finish_extension "$id"
done

# Both services must remain available until the mixed stream check completes.
rustdesk_password=$(openssl rand -hex 16)
start_extension rustdesk
start_extension rtsp
python3 "$SCRIPT_DIR/video-rtsp.py" "$results_dir" ssh $ssh_opts -i "$ssh_fixture/key" \
    -o IdentitiesOnly=yes <<<"$rustdesk_password" | tee -a "$results_dir/summary.txt"
finish_extension rustdesk
finish_extension rtsp
stop_qemu
python3 "$SCRIPT_DIR/video-probe.py" guest-log "$results_dir" shutdown
