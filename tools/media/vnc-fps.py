#!/usr/bin/env python3

import argparse
import json
import socket
import statistics
import struct
import sys
import threading
import time


ENCODING_TIGHT = 7
ENCODING_DESKTOP_SIZE = -223
ENCODING_CONTINUOUS_UPDATES = -313


class RFBClient:
    def __init__(self, host, port, timeout):
        self.sock = socket.create_connection((host, port), timeout)
        self.sock.settimeout(timeout)
        self.width = 0
        self.height = 0
        self.name = ""
        self.write_lock = threading.Lock()

    def close(self):
        self.sock.close()

    def read_exact(self, length):
        data = bytearray()
        while len(data) < length:
            chunk = self.sock.recv(length - len(data))
            if not chunk:
                raise EOFError(f"VNC server closed after {len(data)}/{length} bytes")
            data.extend(chunk)
        return bytes(data)

    def send_message(self, payload):
        with self.write_lock:
            self.sock.sendall(payload)

    def handshake(self, continuous=False):
        version = self.read_exact(12)
        if not version.startswith(b"RFB "):
            raise RuntimeError(f"invalid RFB version: {version!r}")
        self.sock.sendall(version)

        count = self.read_exact(1)[0]
        if count == 0:
            length = struct.unpack(">I", self.read_exact(4))[0]
            raise RuntimeError(self.read_exact(length).decode(errors="replace"))
        security_types = self.read_exact(count)
        if 1 not in security_types:
            raise RuntimeError("VNC server does not allow RFB None authentication")
        self.sock.sendall(b"\x01")
        status = struct.unpack(">I", self.read_exact(4))[0]
        if status != 0:
            raise RuntimeError(f"VNC security handshake failed with status {status}")

        self.sock.sendall(b"\x01")
        server_init = self.read_exact(24)
        self.width, self.height = struct.unpack(">HH", server_init[:4])
        name_length = struct.unpack(">I", server_init[20:24])[0]
        self.name = self.read_exact(name_length).decode(errors="replace")

        encodings = [ENCODING_TIGHT, ENCODING_DESKTOP_SIZE]
        if continuous:
            encodings.append(ENCODING_CONTINUOUS_UPDATES)
        payload = struct.pack(">BBH", 2, 0, len(encodings))
        payload += b"".join(struct.pack(">i", value) for value in encodings)
        self.send_message(payload)

    def request_update(self, incremental=True):
        self.send_message(
            struct.pack(
                ">BBHHHH",
                3,
                int(incremental),
                0,
                0,
                self.width,
                self.height,
            )
        )

    def continuous_updates(self, enabled):
        self.send_message(
            struct.pack(
                ">BBHHHH", 150, int(enabled), 0, 0, self.width, self.height
            )
        )

    def pointer_event(self, x, y, buttons=0):
        self.send_message(struct.pack(">BBHH", 5, buttons, x, y))

    def read_tight_length(self):
        length = 0
        for shift in (0, 7, 14):
            value = self.read_exact(1)[0]
            length |= (value & 0x7F) << shift
            if value & 0x80 == 0:
                return length
        return length

    def read_update(self):
        header = self.read_exact(4)
        if header[0] != 0:
            raise RuntimeError(f"unexpected RFB server message {header[0]}")

        frame_count = 0
        payload_bytes = 0
        resize_count = 0
        for _ in range(struct.unpack(">H", header[2:4])[0]):
            rectangle = self.read_exact(12)
            _, _, width, height, encoding = struct.unpack(">HHHHi", rectangle)
            if encoding == ENCODING_DESKTOP_SIZE:
                self.width, self.height = width, height
                resize_count += 1
                continue
            if encoding != ENCODING_TIGHT:
                raise RuntimeError(f"unexpected VNC encoding {encoding}")

            control = self.read_exact(1)[0]
            if control >> 4 != 9:
                raise RuntimeError(f"Tight rectangle is not JPEG: control=0x{control:02x}")
            length = self.read_tight_length()
            self.read_exact(length)
            frame_count += 1
            payload_bytes += length
        return frame_count, payload_bytes, resize_count


def percentile(values, percent):
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def measure(client, duration, mode, pointer_rate):
    if mode == "continuous":
        client.request_update(incremental=False)
        client.read_update()
        client.continuous_updates(True)

    frames = 0
    empty_updates = 0
    resize_updates = 0
    payload_bytes = 0
    intervals = []
    last_frame_at = None
    started_at = time.monotonic()
    deadline = started_at + duration
    pointer_stop = threading.Event()
    pointer_events_sent = 0

    def flood_pointer():
        nonlocal pointer_events_sent
        interval = 1.0 / pointer_rate
        next_event = time.monotonic()
        while not pointer_stop.is_set():
            client.pointer_event(client.width // 2, client.height // 2)
            pointer_events_sent += 1
            next_event += interval
            pointer_stop.wait(max(0.0, next_event - time.monotonic()))

    pointer_thread = None
    if pointer_rate > 0:
        pointer_thread = threading.Thread(target=flood_pointer, daemon=True)
        pointer_thread.start()

    try:
        while time.monotonic() < deadline:
            if mode == "request":
                client.request_update()
            update_frames, update_bytes, update_resizes = client.read_update()
            now = time.monotonic()
            if update_frames == 0 and update_resizes == 0:
                empty_updates += 1
            if update_frames:
                if last_frame_at is not None:
                    intervals.append(now - last_frame_at)
                last_frame_at = now
                frames += update_frames
                payload_bytes += update_bytes
            resize_updates += update_resizes
    finally:
        pointer_stop.set()
        if pointer_thread is not None:
            pointer_thread.join(timeout=1)

    elapsed = time.monotonic() - started_at
    if mode == "continuous":
        client.continuous_updates(False)

    return {
        "duration_seconds": round(elapsed, 3),
        "frames": frames,
        "fps": round(frames / elapsed, 2),
        "empty_updates": empty_updates,
        "resize_updates": resize_updates,
        "average_frame_kib": round(payload_bytes / max(frames, 1) / 1024, 1),
        "throughput_mbit_s": round(payload_bytes * 8 / elapsed / 1_000_000, 1),
        "pointer_events_sent": pointer_events_sent,
        "frame_interval_ms": {
            "p50": round(statistics.median(intervals) * 1000, 1) if intervals else 0,
            "p95": round(percentile(intervals, 95) * 1000, 1),
            "p99": round(percentile(intervals, 99) * 1000, 1),
            "max": round(max(intervals) * 1000, 1) if intervals else 0,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Measure OneKVM Tight-JPEG VNC FPS")
    parser.add_argument("host")
    parser.add_argument("--port", type=int, default=5900)
    parser.add_argument("--duration", type=float, default=10)
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--mode", choices=("continuous", "request"), default="request")
    parser.add_argument("--min-fps", type=float, default=0)
    parser.add_argument("--pointer-rate", type=float, default=0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.duration <= 0 or args.timeout <= 0 or args.pointer_rate < 0:
        parser.error("duration and timeout must be positive; pointer rate cannot be negative")

    client = RFBClient(args.host, args.port, args.timeout)
    try:
        client.handshake(continuous=args.mode == "continuous")
        result = measure(client, args.duration, args.mode, args.pointer_rate)
        result.update(
            {
                "server": client.name,
                "framebuffer": f"{client.width}x{client.height}",
                "mode": args.mode,
                "encoding": "tight-jpeg",
            }
        )
    finally:
        client.close()

    if args.json:
        print(json.dumps(result, separators=(",", ":")))
    else:
        interval = result["frame_interval_ms"]
        print(
            f"{result['server']} {result['framebuffer']} {result['encoding']} "
            f"mode={result['mode']}"
        )
        print(
            f"frames={result['frames']} fps={result['fps']:.2f} "
            f"empty={result['empty_updates']} resizes={result['resize_updates']} "
            f"pointer_events={result['pointer_events_sent']}"
        )
        print(
            f"average_frame={result['average_frame_kib']:.1f} KiB "
            f"throughput={result['throughput_mbit_s']:.1f} Mbit/s"
        )
        print(
            f"interval_ms p50={interval['p50']:.1f} p95={interval['p95']:.1f} "
            f"p99={interval['p99']:.1f} max={interval['max']:.1f}"
        )

    if result["fps"] < args.min_fps:
        print(
            f"FAIL: {result['fps']:.2f} FPS is below {args.min_fps:.2f} FPS",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
