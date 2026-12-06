#!/bin/sh

set -eu

usage='usage: tools/extension-ci/upgrade.sh tailscale|netbird root@guest peer-ip baseline.ipks candidate.ipks'
[ "$#" -eq 5 ] || { echo "$usage" >&2; exit 2; }
extension=$1
target=$2
peer_ip=$3
baseline=$4
candidate=$5
package=onekvm-extension-$extension

case "$extension" in
    tailscale) url_setting=control_url; key_setting=auth_key ;;
    netbird) url_setting=management_url; key_setting=setup_key ;;
    *) echo "$usage" >&2; exit 2 ;;
esac
case "$target" in
    root@?*) ;;
    *) echo "Specify root@ for the disposable test guest" >&2; exit 2 ;;
esac
control_url=${ONEKVM_CI_CONTROL_URL:?Run inside tools/extension-ci/control.sh}
key_file=${ONEKVM_CI_GUEST_KEY_FILE:?Run inside tools/extension-ci/control.sh}
[ -s "$key_file" ] && [ -s "$baseline" ] && [ -s "$candidate" ] || exit 2
python3 - "$peer_ip" <<'PY'
from ipaddress import IPv4Address, IPv4Network
import sys

if IPv4Address(sys.argv[1]) not in IPv4Network("100.64.0.0/10"):
    sys.exit("Specify the reference peer's overlay IPv4 address")
PY

guest() {
    ssh -o BatchMode=yes -o ConnectTimeout=4 -o StrictHostKeyChecking=yes "$target" "$@"
}

installed_version() {
    installed=$(guest "opkg status '$1'")
    printf '%s\n' "$installed" | awk '$1 == "Version:" { print $2 }'
}

compare_versions() {
    [ -n "$1" ] && [ -n "$2" ] &&
        printf '%s\n%s\n' "$1" "$2" |
        guest 'read -r old; read -r new; opkg compare-versions "$new" ">=" "$old"'
}

connected_ip() {
    if [ "$extension" = tailscale ]; then
        jq -er 'select(.online and .loggedIn and .backendState == "Running")
            | .addresses[] | select(test("^[0-9]+(\\.[0-9]+){3}$"))'
    else
        jq -er 'select(.online and .managementConnected and .daemonStatus == "Connected")
            | .netbirdIp | split("/")[0] | select(test("^[0-9]+(\\.[0-9]+){3}$"))'
    fi
}

wait_for_traffic() {
    phase=$1
    for _attempt in $(seq 1 45); do
        if status=$(guest "onekvm-extension invoke '$extension' status" </dev/null 2>/dev/null) &&
            ip=$(printf '%s\n' "$status" | connected_ip 2>/dev/null) &&
            [ "$ip" != "$peer_ip" ] &&
            guest "ping -I '$ip' -c 1 -W 2 '$peer_ip'" </dev/null >/dev/null 2>&1; then
            printf '%s\n' "$ip"
            return
        fi
        sleep 1
    done
    echo "$extension: no overlay traffic during $phase" >&2
    return 1
}

guest "onekvm-extension status '$extension'" |
    jq -e '.active_version == null and .enabled == false' >/dev/null
guest "onekvm-extension install-local --enable-after-install=false" <"$baseline"
old_version=$(installed_version "$package")
old_runtime=$(installed_version "$extension")
[ -n "$old_version" ] && [ -n "$old_runtime" ] || {
    echo "Baseline $package or $extension runtime is missing" >&2
    exit 1
}

jq -nc --arg url_setting "$url_setting" --arg control_url "$control_url" \
    --arg key_setting "$key_setting" --rawfile key "$key_file" '
    {enabled:true,settings:{($url_setting):$control_url,($key_setting):($key | rtrimstr("\n"))}}' |
    guest "onekvm-extension configure '$extension'"
guest "onekvm-extension invoke '$extension' connect_key" </dev/null >/dev/null
before_ip=$(wait_for_traffic baseline)
echo "$extension $old_version enrolled at $before_ip and reached $peer_ip"

# Keep the next connection dependent on the existing client identity.
jq -nc --arg key_setting "$key_setting" '{settings:{($key_setting):""}}' |
    guest "onekvm-extension configure '$extension'"

guest "onekvm-extension install-local" <"$candidate"
new_version=$(installed_version "$package")
new_runtime=$(installed_version "$extension")
compare_versions "$old_version" "$new_version" && compare_versions "$old_runtime" "$new_runtime" &&
    { [ "$new_version" != "$old_version" ] || [ "$new_runtime" != "$old_runtime" ]; } || {
    echo "Expected an upgrade of $package or $extension without a downgrade" >&2
    exit 1
}
guest "onekvm-extension status '$extension'" | jq -e '.enabled' >/dev/null
[ "$(wait_for_traffic upgrade)" = "$before_ip" ] || {
    echo "$extension overlay identity changed after upgrade" >&2
    exit 1
}
echo "$extension $new_version reconnected and reached $peer_ip after upgrade"

boot_before=$(guest cat /proc/sys/kernel/random/boot_id)
guest 'systemctl reboot' || true
boot_after=
for _attempt in $(seq 1 60); do
    if boot_after=$(guest cat /proc/sys/kernel/random/boot_id 2>/dev/null) &&
        [ -n "$boot_after" ] && [ "$boot_after" != "$boot_before" ]; then
        break
    fi
    sleep 1
done
[ -n "$boot_after" ] && [ "$boot_after" != "$boot_before" ] || {
    echo "Guest failed to reboot" >&2
    exit 1
}
guest "onekvm-extension status '$extension'" | jq -e '.enabled' >/dev/null
[ "$(wait_for_traffic reboot)" = "$before_ip" ] || {
    echo "$extension overlay identity changed after reboot" >&2
    exit 1
}
echo "PASS: $package $old_version -> $new_version, $extension $old_runtime -> $new_runtime, same overlay address and peer reachable after reboot"
