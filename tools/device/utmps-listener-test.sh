#!/bin/sh
# Exercise idle exit/reactivation in an isolated database, even with live top.
set -eu

utmps_test_name=onekvm-utmps-listener-test-$$
utmps_test_dir=/run/$utmps_test_name
utmps_test_unit=/run/systemd/system/$utmps_test_name
cleanup() {
    systemctl stop "$utmps_test_name.service" "$utmps_test_name.socket" >/dev/null 2>&1 || true
    rm -f "$utmps_test_unit.service" "$utmps_test_unit.socket"
    systemctl daemon-reload
    rm -rf "$utmps_test_dir"
}
trap cleanup EXIT
install -d -o utmp -g utmp -m 0755 "$utmps_test_dir"
cat > "$utmps_test_unit.socket" <<EOF
[Socket]
ListenStream=$utmps_test_dir/socket
Accept=no
SocketMode=0666
RemoveOnStop=yes
EOF
cat > "$utmps_test_unit.service" <<EOF
[Service]
Type=exec
User=utmp
Group=utmp
WorkingDirectory=$utmps_test_dir
ExecStart=/usr/bin/utmps-utmpd -l
NoNewPrivileges=yes
TasksMax=41
TimeoutStopSec=5
EOF
systemctl daemon-reload
systemctl start "$utmps_test_name.socket"
systemctl is-active --quiet "$utmps_test_name.socket"
if systemctl is-active --quiet "$utmps_test_name.service"; then
    printf 'FAIL: listener started without a connection\n' >&2
    exit 1
fi
probe() {
    utmps-write -u -U "$utmps_test_dir/socket" -t 5000 -l root probe USER_PROCESS idle-probe
}
probe
utmps_test_pid=$(systemctl show "$utmps_test_name.service" -p MainPID --value)
[ "$utmps_test_pid" -gt 0 ]
for n in 1 2 3 4 5; do
    probe
    [ "$(systemctl show "$utmps_test_name.service" -p MainPID --value)" = "$utmps_test_pid" ]
done
printf 'PASS: queries reuse the same listener PID\n'
# Seed a tail of completed entries like a pre-upgrade runtime table. Keep
# the original probe live throughout reclamation.
for n in 1 2 3 4 5; do
    utmps-write -u -U "$utmps_test_dir/socket" -t 5000 -l root "a$n" USER_PROCESS "stale-$n"
done
utmps-write -u -U "$utmps_test_dir/socket" -t 5000 -l root late USER_PROCESS late-active
for n in 1 2 3 4 5; do
    utmps-write -u -U "$utmps_test_dir/socket" -t 5000 "a$n" DEAD_PROCESS "stale-$n"
done
[ "$(stat -c %s "$utmps_test_dir/utmp")" -gt 800 ]
utmps-write -u -U "$utmps_test_dir/socket" -t 5000 -l root hole USER_PROCESS before-live
utmpdump "$utmps_test_dir/utmp" 2>/dev/null | grep -q late-active
[ "$(stat -c %s "$utmps_test_dir/utmp")" -eq 2800 ]
printf 'PASS: reclamation preserves a later active record at its original offset\n'
utmps-write -u -U "$utmps_test_dir/socket" -t 5000 hole DEAD_PROCESS before-live
utmps-write -u -U "$utmps_test_dir/socket" -t 5000 late DEAD_PROCESS late-active
for n in 1 2 3 4 5 6 7 8 9 10; do
    utmps-write -u -U "$utmps_test_dir/socket" -t 5000 -l root "s$n" USER_PROCESS "short-$n"
    utmps-write -u -U "$utmps_test_dir/socket" -t 5000 "s$n" DEAD_PROCESS "short-$n"
done
[ "$(stat -c %s "$utmps_test_dir/utmp")" -le 800 ]
utmpdump "$utmps_test_dir/utmp" 2>/dev/null | grep -q idle-probe
printf 'PASS: dead slots are reused and the dead tail shrinks without overwriting the active record\n'
sleep 12
if systemctl is-active --quiet "$utmps_test_name.service"; then
    printf 'FAIL: listener did not exit after the idle timeout\n' >&2
    exit 1
fi
systemctl is-active --quiet "$utmps_test_name.socket"
[ "$(systemctl show "$utmps_test_name.service" -p MainPID --value)" = 0 ]
printf 'PASS: listener exits after 10 seconds idle; socket remains active\n'
probe
utmps_test_new_pid=$(systemctl show "$utmps_test_name.service" -p MainPID --value)
[ "$utmps_test_new_pid" -gt 0 ]
[ "$utmps_test_new_pid" != "$utmps_test_pid" ]
utmpdump "$utmps_test_dir/utmp" 2>/dev/null | grep -q idle-probe
printf 'PASS: socket reactivates the listener and preserves its database\n'
