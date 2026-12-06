#!/bin/sh
# Run on the device as root after installing the systemd-activated utmps IPK.
set -eu

utmps_check_idle=1
case "${1:-}" in
    '') ;;
    --skip-idle) utmps_check_idle=0 ;;
    *) printf 'Usage: %s [--skip-idle]\n' "$0" >&2; exit 2 ;;
esac

fail() {
    printf 'FAIL: %s\n' "$*" >&2
    exit 1
}

systemctl is-active --quiet utmps.target
systemctl is-active --quiet utmps-utmpd.socket
systemctl is-active --quiet utmps-wtmpd.socket
systemctl is-enabled --quiet utmps.target

if ps -eo comm= | awk '$1 == "s6-ipcserverd" { found = 1 } END { exit !found }'; then
    fail 's6-ipcserverd is still running'
fi

# Readers remain unprivileged. A unique marker allows legitimate logins during
# the test without mistaking their database updates for unauthorized writes.
runuser -u nobody -- w
utmps_marker="utmps-probe-$$"
for option in -u -w; do
    if utmps_result=$(runuser -u nobody -- utmps-write "$option" -t 5000 -l root t107 USER_PROCESS "$utmps_marker" 2>&1); then
        fail "nobody forged a root record with $option"
    fi
    case "$utmps_result" in
        *'Operation not permitted'*) printf 'PASS: nobody cannot forge a root record (%s)\n' "$option" ;;
        *) fail "unexpected denial with $option: $utmps_result" ;;
    esac
done
for database in /run/utmps/utmp /var/log/wtmp; do
    utmps_dump=$(utmpdump "$database" 2>/dev/null)
    case "$utmps_dump" in
        *"$utmps_marker"*) fail "unauthorized probe appeared in $database" ;;
    esac
done

# A forged UCSPI environment cannot replace an authenticated Unix connection.
for daemon in utmps-utmpd utmps-wtmpd; do
    if utmps_result=$(env PROTO=IPC IPCREMOTEEUID=0 IPCREMOTEEGID=0 "$daemon" </dev/null 2>&1); then
        fail "$daemon accepted non-socket stdin"
    fi
    case "$utmps_result" in
        *'get peer credentials from stdin'*) printf 'PASS: %s requires kernel peer credentials\n' "$daemon" ;;
        *) fail "unexpected peer credential failure: $utmps_result" ;;
    esac
done

# With live top/w readers, the listener should stay active. Security checks
# still apply; test the idle timeout separately during a quiet interval.
if [ "$utmps_check_idle" = 0 ]; then
    printf 'PASS: security checks (idle check skipped for live readers)\n'
    exit 0
fi

# Allow the 10-second listener timeout and a bounded scheduling margin.
utmps_trial=0
while [ "$(systemctl show system-utmps.slice -p TasksCurrent --value)" != 0 ]; do
    utmps_trial=$((utmps_trial + 1))
    [ "$utmps_trial" -lt 15 ] || fail 'utmps listeners did not exit after idle timeout (check active top/w queries)'
    sleep 1
done
printf 'PASS: no idle utmps worker or s6 listener remains\n'
