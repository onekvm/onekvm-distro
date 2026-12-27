"""Check protocol responses and process stability in the disposable guest."""

from email.parser import Parser
from pathlib import Path
import re
import runpy
import subprocess
import struct
import sys
import time

RFB_VERSION = b"RFB 003.008\n"

# Linux reports only the first 15 characters of the task name on some kernels.
# A clean protocol reply can precede a crash during client or plugin shutdown.
PROTOCOL_FAULT = re.compile(
    rb"\bonekvm-protocol(?:-[a-z]+)?\[\d+\]:?\s+"
    rb"(?:segfault|general protection fault|(?:trap )?invalid opcode|bus error|abort at)\b"
)
UNIT_FAILURE = re.compile(
    rb"^(onekvm-extension-(?:vnc|rdp|sunshine|rustdesk|rtsp)(?:@helper)?\.service): "
    rb"(?:Failed with result |Main process exited, code=(?:killed|dumped), status=\d+/"
    rb"(?:SEGV|ABRT|BUS|FPE|ILL|TRAP)\b)"
)


def rdp_install_mode(control):
    # Old and self-contained builds can have the same recipe version.
    fields = Parser().parsestr(control, headersonly=True)
    if (fields.get("Package") == "onekvm-extension-rdp"
            and fields.get("Version") in ("0.1.2-r0", "0.1.3-r0")
            and re.search(r"(?:^|,)\s*onekvm-freerdp\s*(?:\([^)]*\)\s*)?(?:,|$)",
                          fields.get("Depends", ""))):
        return "opkg"
    return "host"


def check_guest_log(directory, stage, journal=()):
    def fail(reason):
        # Only publish the unit name or stage, never guest log contents.
        message = f"FAIL {reason} by end of {stage}"
        with (directory / "summary.txt").open("a") as summary:
            print(message, file=summary)
        raise SystemExit(message)

    for line in journal:
        match = UNIT_FAILURE.match(line)
        if match:
            fail(f"guest unit {match[1].decode()} failed")
    try:
        with (directory / "qemu.log").open("rb") as log:
            for line in log:
                if PROTOCOL_FAULT.search(line):
                    fail("guest video process crashed (see qemu.log)")
    except OSError:
        fail("could not read qemu.log")


PROBES = {
    # The loopback-only guest uses security type None and shared ClientInit.
    "vnc": (5900, RFB_VERSION + b"\x01\x01"),
    "rustdesk": (21118, b""),
    "rtsp": (8554, b"OPTIONS rtsp://127.0.0.1:8554/onekvm RTSP/1.0\r\nCSeq: 1\r\n\r\n"),
    "rdp": (3389, bytes.fromhex("03000013 0ee00000000000 01000800 03000000")),
    "sunshine": (47989, b"GET /serverinfo HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"),
    # Moonlight sends clientchallenge without a phrase parameter. A fresh
    # server must recognize the phase and reject it without a pairing session.
    "sunshine-pair": (47989, b"GET /pair?clientchallenge=00 HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"),
}


def valid(name, data):
    if name == "vnc":
        if not data.startswith(RFB_VERSION) or len(data) < 13:
            return False
        # ServerInit follows the offered security types and SecurityResult.
        offset = 13 + data[12]
        if 1 not in data[13:offset] or len(data) < offset + 28:
            return False
        status, width, height, bpp, depth, size = struct.unpack_from(">IHHBB14xI", data, offset)
        return (status == 0 and width > 0 and height > 0 and bpp in (8, 16, 32) and 0 < depth <= bpp
                and 0 < size <= len(data) - offset - 28)
    if name == "rustdesk":
        # RustDesk length prefix followed by protobuf Message.hash (field 9).
        if not data:
            return False
        size = (data[0] & 3) + 1
        length = int.from_bytes(data[:size], "little") >> 2
        return length > 2 and len(data) >= size + length and data[size:size + 1] == b"\x4a"
    if name == "rtsp":
        return data.startswith(b"RTSP/1.0 200 ") and b"cseq: 1\r\n" in data.lower()
    if name == "rdp":
        # X.224 Connection Confirm with RDP_NEG_RSP selecting NLA.
        return (data.startswith(bytes.fromhex("03000013 0ed0"))
                and data[11:12] == b"\x02"  # byte 12 holds optional server flags
                and data[13:19] == bytes.fromhex("0800 02000000"))
    if name == "sunshine-pair":
        return (data.startswith(b"HTTP/1.1 200 ") and b'status_code="400"' in data
                and b"<paired>0</paired>" in data and b"<error>no pairing session</error>" in data)
    return (data.startswith(b"HTTP/1.1 200 ") and b"<hostname>OneKVM</hostname>" in data)


def main(name, ssh):
    port, request = PROBES[name]
    deadline = time.monotonic() + 45
    while True:
        try:
            result = subprocess.run(
                [*ssh, "-W", f"127.0.0.1:{port}", "root@127.0.0.1"],
                input=request, capture_output=True, timeout=4, check=False,
            )
            data = result.stdout
        except subprocess.TimeoutExpired as exc:
            data = exc.stdout or b""
        if valid(name, data):
            return
        if time.monotonic() >= deadline:
            prefix = data[:19] if name == "rdp" else data[:4]
            raise SystemExit(f"{name}: unexpected reply ({len(data)} bytes, prefix {prefix.hex()})")
        time.sleep(1)


if __name__ == "__main__":
    if sys.argv[1] == "rdp-install":
        read_control = runpy.run_path(str(Path(__file__).with_name("make-opkg-index.py")))["read_control"]
        print(rdp_install_mode(read_control(Path(sys.argv[2]))))
    elif sys.argv[1] == "guest-log":
        journal = sys.stdin.buffer if "--journal" in sys.argv[4:] else ()
        check_guest_log(Path(sys.argv[2]), sys.argv[3], journal)
    else:
        main(sys.argv[1], sys.argv[2:])
        if sys.argv[1] == "sunshine":
            main("sunshine-pair", sys.argv[2:])
