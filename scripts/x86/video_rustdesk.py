"""Read H.264 pictures from the disposable guest's direct-IP RustDesk service."""

import hashlib
import re

# Annex B start code, a NAL header with forbidden_zero_bit clear, and
# at least one payload byte. A bare header does not make a picture.
NAL_HEADER = re.compile(rb"\x00\x00\x01([\x00-\x7f])(?=.)", re.S)


def varint(data, offset):
    value = 0
    for shift in range(0, 64, 7):
        if offset >= len(data):
            break
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, offset
    raise ValueError("invalid RustDesk protobuf integer")


def fields(data):
    """Decode just the protobuf wire types used by Hash, LoginResponse and VideoFrame."""
    offset = 0
    while offset < len(data):
        tag, offset = varint(data, offset)
        number, wire = divmod(tag, 8)
        if not number or wire not in (0, 2):
            raise ValueError("unexpected RustDesk protobuf field")
        value, offset = varint(data, offset)
        if wire == 2:
            end = offset + value
            if end > len(data):
                raise ValueError("truncated RustDesk protobuf field")
            value, offset = data[offset:end], end
        yield number, value


async def message(reader):
    first = await reader.readexactly(1)
    header = first + await reader.readexactly(first[0] & 3)
    size = int.from_bytes(header, "little") >> 2
    if not 0 < size <= 16 * 1024 * 1024:
        raise ValueError("invalid RustDesk message length")
    return dict(fields(await reader.readexactly(size)))


def login(challenge, password, peer_id):
    # This fixed LoginRequest uses only one-byte field tags and lengths.
    def string(number, data):
        return bytes([number * 8 + 2, len(data)]) + data

    salt, nonce = challenge[1], challenge[2]
    first = hashlib.sha256(password + salt).digest()
    response = hashlib.sha256(first + nonce).digest()
    decoding = string(10, b"\x10\x01")  # SupportedDecoding.ability_h264
    request = string(7, string(2, response) + string(4, peer_id) +
                     string(5, b"OneKVM") + string(6, decoding) +
                     string(11, b"1.5.5") + string(13, b"Linux"))
    return ((len(request) << 2) | 1).to_bytes(2, "little") + request


class RustDeskViewer:
    def __init__(self, sample=None):
        self.frames = 0
        self.timestamps = 0
        self.sample = sample
        self.last_pts = None

    async def connect(self, client, password, peer_id=b"qemu-video"):
        challenge = await message(client.stdout)
        client.stdin.write(login(dict(fields(challenge[9])), password, peer_id))
        await client.stdin.drain()
        reply = await message(client.stdout)
        if 8 not in reply or not dict(fields(reply[8])).get(2):
            raise RuntimeError("RustDesk login failed")

    def video(self, payload):
        # VideoFrame.h264s contains a repeated list of EncodedVideoFrame.
        for number, encoded in fields(dict(fields(payload))[10]):
            if number != 1:
                continue
            frame = dict(fields(encoded))
            pts = frame.get(3, 0)
            types = {m[1][0] & 31 for m in NAL_HEADER.finditer(frame[1])}
            if not self.frames and (not frame.get(2) or 5 not in types):
                raise RuntimeError("RustDesk did not start with an H.264 IDR")
            if self.last_pts is not None and pts < self.last_pts:
                raise RuntimeError("RustDesk H.264 timestamp moved backwards")
            if self.sample is not None:
                self.sample.write(frame[1])
            if types.intersection((1, 5)):
                # Each EncodedVideoFrame carries one access unit. The plugin
                # rounds PTS down to milliseconds, so two can share a timestamp.
                self.frames += 1
                if pts != self.last_pts:
                    self.last_pts = pts
                    self.timestamps += 1

    async def receive(self, reader):
        while True:
            packet = await message(reader)
            if 6 in packet:
                self.video(packet[6])
