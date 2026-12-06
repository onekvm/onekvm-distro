#!/usr/bin/env python3
"""Verify real SSH accounting on a device, without closing existing sessions."""

import argparse
import os
import re
import selectors
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="device SSH target, e.g. root@<device>")
    args = parser.parse_args()
    base = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10"]

    def run(command):
        return subprocess.run(
            base + ["-T", args.host, command], check=True,
            text=True, capture_output=True, timeout=30,
        ).stdout

    def records(database):
        dump = run("utmpdump " + database + " 2>/dev/null")
        result = []
        for line in dump.splitlines():
            fields = re.findall(r"\[([^\]]*)\]", line)
            if len(fields) >= 5:
                result.append((int(fields[0]), int(fields[1]), fields[4].strip()))
        return result

    def assert_logged(pid, line, active):
        deadline = time.monotonic() + 10
        while True:
            entries = records("/run/utmps/utmp")
            expected = (7, pid, line)
            # Dead slots may already be reused by the observer's SSH login.
            # Require disappearance from utmp and the paired wtmp history.
            if (expected in entries) == active:
                break
            if time.monotonic() >= deadline:
                raise AssertionError(f"missing {expected}: {entries}")
            time.sleep(0.2)
        history = records("/var/log/wtmp")
        assert (7, pid, line) in history, (pid, line, history)
        if not active:
            assert (8, pid, line) in history, (pid, line, history)

    @contextmanager
    def held(pty=False, control=None):
        command = "printf 'ACCOUNTING_PID=%s\\n' \"$$\"; IFS= read -r release; exit 0"
        options = ["-tt" if pty else "-T"]
        if control:
            options += ["-S", control, "-o", "ControlMaster=no"]
        process = subprocess.Popen(
            base + options + [args.host, command], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                deadline = time.monotonic() + 15
                while True:
                    if not selector.select(max(0, deadline - time.monotonic())):
                        raise AssertionError("SSH command did not print its PID")
                    line = process.stdout.readline()
                    if not line:
                        raise AssertionError(process.stderr.read())
                    match = re.search(r"ACCOUNTING_PID=(\d+)", line)
                    if match:
                        pid = int(match[1])
                        break
            entries = records("/run/utmps/utmp")
            lines = [line for kind, entry_pid, line in entries if kind == 7 and entry_pid == pid]
            assert len(lines) == 1, (pid, entries)
            line = lines[0]
            assert line.startswith("pts/") if pty else line == f"ssh/{pid}", line
            assert_logged(pid, line, True)
            yield process, pid, line
        finally:
            if process.poll() is None:
                try:
                    process.stdin.write("release\n")
                    process.stdin.flush()
                except BrokenPipeError:
                    pass
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
            process.stdin.close()
            process.stdout.close()
            process.stderr.close()
        assert_logged(pid, line, False)

    existing = [record for record in records("/run/utmps/utmp")
                if record[0] == 7 and record[2].startswith("pts/")]
    assert run("readlink /usr/bin/who").strip().endswith("who.coreutils")
    with held() as (_, pid, line):
        for command in ("who", "/bin/busybox who", "who /run/utmps/utmp", "w"):
            output = run(command)
            # procps w has an eight-character TTY column; who shows the full
            # line. Also identify the held command so another truncated PID
            # cannot satisfy this check by accident.
            if command == "w":
                assert line[:8] in output and "ACCOUNTING_PID" in output, (command, output)
            else:
                assert line in output, (command, output)
            print(f"PASS: {command} sees {line}", flush=True)
    print("PASS: non-PTY login and logout", flush=True)

    with held(pty=True):
        pass
    print("PASS: PTY login and logout", flush=True)

    for status in (0, 0, 0, 0, 0, 7):
        result = subprocess.run(
            base + ["-T", args.host, f"printf '%s\\n' \"$$\"; exit {status}"],
            text=True, capture_output=True, timeout=15,
        )
        assert result.returncode == status, result
        pid = int(result.stdout.strip())
        assert_logged(pid, f"ssh/{pid}", False)
    print("PASS: fast exits and nonzero exit status", flush=True)

    with held() as first, held() as second, held() as third:
        lines = [item[2] for item in (first, second, third)]
        assert len(set(lines)) == 3
        output = run("who")
        assert all(line in output for line in lines), output
    print("PASS: concurrent command channels have separate records", flush=True)

    with tempfile.TemporaryDirectory(prefix="onekvm-ssh-accounting-") as directory:
        control = str(Path(directory) / "master")
        master = subprocess.Popen(
            base + ["-M", "-S", control, "-N", args.host],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        try:
            deadline = time.monotonic() + 15
            while not os.path.exists(control):
                assert master.poll() is None, master.stderr.read()
                assert time.monotonic() < deadline, "ControlMaster did not start"
                time.sleep(0.1)
            with held(control=control) as first, held(control=control) as second:
                assert first[1] != second[1]
        finally:
            master.terminate()
            master.wait(timeout=10)
            master.stderr.close()
    print("PASS: multiple commands on one SSH connection", flush=True)

    with held() as (process, _, _):
        process.kill()
        process.wait(timeout=10)
    print("PASS: client disconnect clears the active record", flush=True)

    current = records("/run/utmps/utmp")
    assert all(record in current for record in existing), (existing, current)
    print("PASS: pre-existing interactive sessions preserved", flush=True)


if __name__ == "__main__":
    main()
