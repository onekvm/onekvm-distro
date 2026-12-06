#!/usr/bin/env python3
"""Exercise the real event loop on a private bus, without outbound HTTP."""
import os
import pathlib
import shlex
import subprocess
import tempfile
import time

root = pathlib.Path(__file__).resolve().parents[1]
flags = shlex.split(subprocess.check_output(
    ['pkg-config', '--cflags', '--libs', 'libsystemd'], text=True))


def wait_for(predicate, seconds=3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(.02)
    assert predicate(), 'event loop did not reach the expected state'


with tempfile.TemporaryDirectory() as directory:
    work = pathlib.Path(directory)
    reporter = work / 'reporter'
    reporter.write_text('''#!/bin/sh
set -eu
directory=${2%/*}
echo $$ >> "$directory/calls"
if test -f "$directory/block"; then
  sleep 60 &
  transfer=$!
  trap 'kill "$transfer" 2>/dev/null || :; wait "$transfer" 2>/dev/null || :; exit 1' TERM INT
  touch "$directory/blocked"
  wait "$transfer"
fi
read -r uptime rest < /proc/uptime
read -r boot < /proc/sys/kernel/random/boot_id
delay=60
if test -f "$directory/short"; then delay=2; fi
printf '2 %s %064d %s 30 1\\n' "$boot" 0 "$(( ${uptime%%.*} + delay ))" > "$2"
''')
    reporter.chmod(0o755)
    emitter = work / 'emitter.c'
    emitter.write_text('''#include <systemd/sd-bus.h>
#include <stdio.h>
int main(void) {
  sd_bus *bus = 0;
  if (sd_bus_open_system(&bus) < 0 || sd_bus_request_name(bus, "org.onekvm.Core1", 0) < 0) return 1;
  puts("ready"); fflush(stdout);
  while (getchar() != EOF) {
    if (sd_bus_emit_signal(bus, "/org/onekvm/Core1/Status", "org.onekvm.Core1.Status", "ConfigChanged", "") < 0) return 1;
    sd_bus_flush(bus);
  }
  sd_bus_unref(bus);
}
''')
    program = work / 'monitor'
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                    '-DDISCOVERY_REPORTER="' + str(reporter) + '"',
                    str(root / 'files/onekvm-discovery-monitor.c'), *flags,
                    '-o', str(program)], check=True)
    subprocess.run(['cc', str(emitter), *flags, '-o', str(work / 'emitter')], check=True)
    bus = subprocess.Popen(['dbus-daemon', '--session', '--nofork', '--print-address=1'],
                           stdout=subprocess.PIPE, text=True)
    owner = monitor = None
    try:
        environment = dict(os.environ, DBUS_SYSTEM_BUS_ADDRESS=bus.stdout.readline().strip())
        owner = subprocess.Popen([str(work / 'emitter')], env=environment,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        assert owner.stdout.readline().strip() == 'ready'
        monitor = subprocess.Popen([str(program), '--state', str(work / 'schedule')], env=environment)

        def calls():
            path = work / 'calls'
            return path.read_text().splitlines() if path.exists() else []

        wait_for(lambda: len(calls()) == 1)
        time.sleep(.1)
        assert len(calls()) == 1, 'idle loop started extra CLI reports'
        owner.stdin.write('c'); owner.stdin.flush()
        wait_for(lambda: len(calls()) >= 2)
        # A short fixture schedule exercises the actual deadline wait.
        (work / 'short').touch()
        owner.stdin.write('c'); owner.stdin.flush()
        wait_for(lambda: len(calls()) >= 3)
        wait_for(lambda: len(calls()) >= 4, seconds=4)
        (work / 'short').unlink()
        (work / 'block').touch()
        previous = len(calls())
        owner.stdin.write('c'); owner.stdin.flush()
        wait_for(lambda: len(calls()) > previous)
        wait_for(lambda: (work / 'blocked').exists())
        active_child = int(calls()[-1])
        monitor.terminate()
        assert monitor.wait(timeout=3) == 0
        wait_for(lambda: not pathlib.Path('/proc', str(active_child)).exists())
    finally:
        for process in (monitor, owner, bus):
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait()

print('discovery event, deadline and cancellation tests passed')
