#!/usr/bin/env python3
"""Check a direct Core HTTPS connection against idle OneKVM kTLS TX counters."""

import argparse
from contextlib import closing
import http.client
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import time


INTERVAL = 6
PROBE = Path(__file__).with_name("measure-ktls-tx.sh")
REMOTE = """
set -eu
service_stamp() {
    pid=$(systemctl show onekvm.service -p MainPID --value)
    test "$pid" -gt 0
    echo "stamp $(cat /proc/sys/kernel/random/boot_id) $pid"
}
service_stamp
sh -s -- %d
service_stamp
""" % INTERVAL


def request_page(args):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if args.cafile:
        context.load_verify_locations(cafile=args.cafile)
    else:
        context.load_default_certs()
    context.set_alpn_protocols(["http/1.1"])
    if args.aes128:
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.set_ciphers("ECDHE-ECDSA-AES128-GCM-SHA256")
    name = args.server_name or args.host
    # The address may differ from the verified DNS name on the certificate.
    with socket.create_connection((args.host, args.port), timeout=4) as tcp:
        with context.wrap_socket(tcp, server_hostname=name) as tls:
            protocol, cipher = tls.version(), tls.cipher()[0]
            with closing(http.client.HTTPSConnection(name, args.port, context=context)) as client:
                client.auto_open = False
                client.sock = tls
                client.request("GET", "/", headers={"Connection": "close", "Accept-Encoding": "identity"})
                reply = client.getresponse()
                size = len(reply.read(2 * 1024 * 1024 + 1))
                if reply.status != 200 or not 64 <= size <= 2 * 1024 * 1024:
                    raise ValueError(f"Unexpected homepage response (HTTP {reply.status}, {size} bytes)")
                if reply.length:
                    raise ValueError("Incomplete homepage response")
    return protocol, cipher, size


def verdict(output, cipher):
    stamps = []
    before = {}
    delta = {}
    for line in output.splitlines():
        if line.startswith("stamp "):
            stamps.append(line)
            continue
        fields = line.split()
        if len(fields) != 4 or not (fields[1].isdigit() or fields[1] == "-"):
            continue
        if fields[-1] in ("reset", "unavailable"):
            return "ambiguous", "A counter changed source or decreased"
        name, a, b, diff = fields
        if name in delta or int(b) - int(a) != int(diff) or (int(diff) < 0 and not name.startswith("TlsCurr")):
            return "ambiguous", "Inconsistent counter sample"
        before[name] = int(a)
        delta[name] = int(diff)
    if len(stamps) != 2 or stamps[0] != stamps[1]:
        return "ambiguous", "Core or the system restarted during the check"
    if any(delta.get(k) for k in ("ktls_errors", "dma_timeouts", "ctr_inplace", "TlsTxRekeyError")):
        return "error", "An engine or TLS error counter increased"
    if before.get("eip130_poisoned") or any(delta.get(k) for k in (
        "eip130_poisoned", "eip130_errors", "eip130_timeouts", "eip130_unexpected_irqs", "eip130_recoveries",
    )):
        return "error", "EIP-130 reported a device-wide error or recovery"
    if not {"TlsTxSw", "TlsCurrTxSw"} <= delta.keys():
        return "unavailable", "No kernel TLS TX counters"
    if (before["TlsCurrTxSw"] or delta["TlsCurrTxSw"] or delta["TlsTxSw"] > 1
            or before.get("TlsCurrTxDevice") or delta.get("TlsCurrTxDevice") or delta.get("TlsTxDevice")):
        return "ambiguous", "Retry with no other TLS traffic or NIC TLS offload"
    dma = delta.get("ktls_dma_calls", 0)
    if delta["TlsTxSw"] == 0:
        if dma:
            return "ambiguous", "Engine activity without a new kTLS TX connection"
        return "userspace", "No new kTLS TX connection. Check the mode, kernel and both OpenSSL libraries"
    if not dma and delta.get("eip130_requests"):
        return "kernel-only", "kTLS TX observed. EIP-130 activity cannot be attributed to this connection alone"
    if (not dma or "ktls_errors" not in delta
            or not any(line.startswith("Registered provider ") for line in output.splitlines())):
        return "kernel-only", "kTLS TX observed. OneKVM engine use is unconfirmed"
    if "AES" not in cipher or "GCM" not in cipher:
        return "ambiguous", "The negotiated cipher does not explain the engine activity"
    return "hardware", "One kTLS TX connection and OneKVM DMA activity observed"


def check(args):
    command = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
               "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=2"]
    if args.ssh_config:
        command += ["-F", args.ssh_config]
    command += ["--", args.device, REMOTE]
    lines = []
    result = None
    started = time.monotonic()
    with PROBE.open("rb") as script, subprocess.Popen(
        command, stdin=script, stdout=subprocess.PIPE, text=True
    ) as process:
        for line in process.stdout:
            lines.append(line)
            if line.startswith("Start a new transfer now."):
                if result is not None:
                    raise ValueError("More than one probe window")
                result = request_page(args)
                if time.monotonic() - started >= INTERVAL:
                    raise ValueError("Could not confirm the request finished within the sample")
                print(f"HTTPS {result[0]} {result[1]} HTTP 200, {result[2]} bytes")
            elif not line.startswith("stamp "):
                print(line, end="")
        if process.wait() or result is None:
            raise ValueError("SSH counter probe failed")
    state, message = verdict("".join(lines), result[1])
    print(f"{state}  {message}")
    return 0 if state == "hardware" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", help="Trusted SSH destination for the same idle device")
    parser.add_argument("host", help="Address of the direct HTTPS listener")
    parser.add_argument("--port", type=int, default=443)
    parser.add_argument("--server-name", help="DNS name to verify on the certificate (defaults to host)")
    parser.add_argument("--cafile", help="Trusted PEM certificate file (defaults to system trust)")
    parser.add_argument("--ssh-config", help="Local SSH config file")
    parser.add_argument("--aes128", action="store_true", help="Offer only TLS 1.2 ECDHE-ECDSA AES-128-GCM")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.device.startswith("-"):
        parser.error("Invalid port or SSH destination")
    try:
        return check(args)
    except (OSError, ValueError, http.client.HTTPException) as error:
        print(f"Check failed. {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
