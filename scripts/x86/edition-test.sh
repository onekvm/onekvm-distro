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
edition=${ONEKVM_EDITION:-standard}
case "$edition" in
    standard|pro) ;;
    *) echo "ONEKVM_EDITION must be standard or pro" >&2; exit 2 ;;
esac

image_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.wic.qcow2"
qemuboot_link="$DEPLOY_DIR/onekvm-image-$MACHINE.rootfs.qemuboot.conf"
[ -e "$image_link" ] && [ -e "$qemuboot_link" ] || {
    echo "missing x86 image" >&2
    exit 1
}

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
results_dir="$RESULTS_ROOT/oe-x86-$edition-edition-$timestamp"
mkdir -p "$results_dir"
test_image="$results_dir/onekvm-image-$MACHINE-edition.rootfs.wic.qcow2"
prepare_test_image "$(readlink -f "$image_link")" "$test_image"
qemuboot=$(readlink -f "$qemuboot_link")

start_qemu "$test_image" "$qemuboot" "$results_dir/qemu.log"
wait_for_ssh 1200

guest "ONEKVM_TEST_EDITION=$edition; "'set -eux
    attempt=0
    until wget -q -O /tmp/auth-status http://127.0.0.1/api/auth/status; do
        attempt=$((attempt + 1))
        [ "$attempt" -lt 100 ]
        sleep 0.1
    done
    cat /tmp/auth-status
    grep -q "\"edition\":\"$ONEKVM_TEST_EDITION\"" /tmp/auth-status
    grep -q '\''"configured":false'\'' /tmp/auth-status
    awk '\''$2 == "/" && $3 == "overlay" { found=1 } END { exit !found }'\'' /proc/mounts
    mountpoint -q /data
    ! blkid -L config >/dev/null 2>&1
    test -w /etc/onekvm

    wget -q -O /tmp/setup \
        --header="Content-Type: application/json" \
        --post-data='\''{"hostname":"onekvm-test","username":"admin","password":"admin-pass"}'\'' \
        http://127.0.0.1/api/auth/setup
    admin_auth=YWRtaW46YWRtaW4tcGFzcw==
    viewer_auth=dmlld2VyOnZpZXdlci1wYXNz
    operator_auth=b3BlcmF0b3I6b3BlcmF0b3ItcGFzcw==

    if [ "$ONEKVM_TEST_EDITION" = standard ]; then
        wget -q -O /tmp/viewer-created \
            --header="Authorization: Basic $admin_auth" \
            --header="Content-Type: application/json" \
            --post-data='\''{"username":"viewer","password":"viewer-pass","role":"user"}'\'' \
            http://127.0.0.1/api/auth/users

        wget -q -O /tmp/viewer-status \
            --header="Authorization: Basic $viewer_auth" \
            http://127.0.0.1/api/auth/status
        grep -q '\''"role":"user"'\'' /tmp/viewer-status
        grep -q '\''"permissions":\["console.control"\]'\'' /tmp/viewer-status

        wget -q -O /dev/null \
            --header="Authorization: Basic $viewer_auth" \
            http://127.0.0.1/api/status

        if wget -S -O /dev/null --header="Authorization: Basic $viewer_auth" \
            http://127.0.0.1/api/config 2>/tmp/config-response; then
            echo "viewer unexpectedly accessed settings" >&2
            exit 1
        fi
        grep -q "HTTP/1.1 403" /tmp/config-response

        if wget -S -O /dev/null --header="Authorization: Basic $viewer_auth" \
            http://127.0.0.1/api/auth/users 2>/tmp/users-response; then
            echo "viewer unexpectedly accessed user management" >&2
            exit 1
        fi
        grep -q "HTTP/1.1 403" /tmp/users-response

        if wget -S -O /dev/null --header="Authorization: Basic $admin_auth" \
            http://127.0.0.1/api/auth/groups 2>/tmp/groups-response; then
            echo "Standard edition unexpectedly exposed custom groups" >&2
            exit 1
        fi
        grep -q "HTTP/1.1 403" /tmp/groups-response
    else
        wget -q -O /tmp/group-created \
            --header="Authorization: Basic $admin_auth" \
            --header="Content-Type: application/json" \
            --post-data='\''{"id":"operators","name":"Operators","permissions":["console.control","settings.view"]}'\'' \
            http://127.0.0.1/api/auth/groups
        grep -q '\''"id":"operators"'\'' /tmp/group-created

        wget -q -O /tmp/operator-created \
            --header="Authorization: Basic $admin_auth" \
            --header="Content-Type: application/json" \
            --post-data='\''{"username":"operator","password":"operator-pass","role":"group","group":"operators"}'\'' \
            http://127.0.0.1/api/auth/users

        wget -q -O /tmp/operator-status \
            --header="Authorization: Basic $operator_auth" \
            http://127.0.0.1/api/auth/status
        grep -q '\''"group":"operators"'\'' /tmp/operator-status
        grep -q '\''"permissions":\["console.control","settings.view"\]'\'' /tmp/operator-status

        wget -q -O /dev/null \
            --header="Authorization: Basic $operator_auth" \
            http://127.0.0.1/api/config
        if wget -S -O /dev/null \
            --header="Authorization: Basic $operator_auth" \
            --header="Content-Type: application/json" \
            --post-data='\''{}'\'' \
            http://127.0.0.1/api/config 2>/tmp/operator-write-response; then
            echo "operator unexpectedly modified settings" >&2
            exit 1
        fi
        grep -q "HTTP/1.1 403" /tmp/operator-write-response
    fi

    test -s /etc/onekvm/config.json
    sync'

guest 'systemctl is-active --quiet onekvm.service'
stop_qemu

{
    printf 'result=PASS\nedition=%s\nroot_overlay=PASS\n' "$edition"
    if [ "$edition" = standard ]; then
        printf '%s\n' \
            'standard_console_access=PASS' \
            'standard_settings_rejected=PASS' \
            'standard_user_management_rejected=PASS' \
            'standard_custom_groups_rejected=PASS'
    else
        printf '%s\n' \
            'pro_custom_group=PASS' \
            'pro_group_settings_read=PASS' \
            'pro_group_settings_write_rejected=PASS'
    fi
} >"$results_dir/summary.txt"

echo "x86 $edition edition test passed: $results_dir"
