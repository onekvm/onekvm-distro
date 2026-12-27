"""Exercise single and concurrent H.264 subscriptions in a disposable guest."""

import asyncio
import contextlib
from pathlib import Path
import re
import sys


URL = "rtsp://127.0.0.1:8554/onekvm"


async def request(client, seq, method, url, header, view=None):
    client.stdin.write(
        f"{method} {url} RTSP/1.0\r\nCSeq: {seq}\r\n{header}\r\n\r\n".encode()
    )
    await client.stdin.drain()
    # live555 can send the first interleaved packets before the PLAY reply.
    prefix = await client.stdout.readexactly(1)
    while view is not None and prefix == b"$":
        await view.packet(client.stdout)
        prefix = await client.stdout.readexactly(1)
    reply = prefix + await client.stdout.readuntil(b"\r\n\r\n")
    status, *lines = reply.decode("ascii").splitlines()
    fields = {}
    for line in lines:
        if line:
            name, value = line.split(":", 1)
            fields[name.lower()] = value.strip()
    if not status.startswith("RTSP/1.0 200 ") or fields.get("cseq") != str(seq):
        raise RuntimeError(f"{method} failed: {status}")
    body = await client.stdout.readexactly(int(fields.get("content-length", "0")))
    return fields, body


def video_track(sdp):
    for section in re.split(rb"(?m)^m=", sdp)[1:]:
        if not section.startswith(b"video "):
            continue
        track = re.search(rb"(?m)^a=control:(track\d+)\s*$", section)
        codec = re.search(rb"(?m)^a=rtpmap:(\d+) H264/90000\s*$", section)
        if track and codec and codec[1] in section.splitlines()[0].split()[3:]:
            return track[1].decode(), int(codec[1])
    raise RuntimeError("missing H.264 video track")


class Viewer:
    def __init__(self, payload_type=96, sample=None):
        self.payload_type = payload_type
        self.sample = sample
        self.frames = 0
        self.previous = None
        self.timestamp = None
        self.counted = None
        self.picture = False
        self.fragment = None
        self.complete_bytes = 0

    @property
    def timestamps(self):
        # One marker-terminated RTP picture consumes a distinct timestamp.
        return self.frames

    async def packet(self, reader):
        # live555 sends single NAL units or FU-A over channel 0 and RTCP on 1.
        # Count distinct marker-terminated pictures starting at a random access
        # point. Configuration packets and fragments alone do not count.
        header = await reader.readexactly(3)
        if header[0] not in (0, 1):
            raise RuntimeError("invalid RTSP interleaved channel")
        data = await reader.readexactly(int.from_bytes(header[1:], "big"))
        if header[0] == 1:
            return
        if len(data) < 14 or data[0] != 0x80 or data[1] & 0x7f != self.payload_type:
            raise RuntimeError("unexpected RTP header")
        seq = int.from_bytes(data[2:4], "big")
        if self.previous is not None and seq != (self.previous + 1) % 65536:
            raise RuntimeError("RTP sequence gap")
        self.previous = seq
        if self.timestamp != data[4:8]:
            if self.fragment is not None:
                raise RuntimeError("timestamp changed inside H.264 fragment")
            if self.picture:
                raise RuntimeError("timestamp changed before picture marker")
            self.timestamp = data[4:8]
        elif self.counted == self.timestamp:
            raise RuntimeError("RTP payload after picture marker")
        nal = data[12] & 31
        marker = data[1] & 0x80
        if data[12] & 0x80:
            raise RuntimeError("invalid H.264 NAL header")
        fragment = nal == 28
        if fragment:
            start, end, nal = data[13] & 0x80, data[13] & 0x40, data[13] & 31
            if len(data) < 15 or (marker and not end) or (start and end):
                raise RuntimeError("truncated H.264 fragment")
            if start:
                if self.fragment is not None:
                    raise RuntimeError("overlapping H.264 fragments")
                self.fragment = nal
            elif self.fragment != nal:
                raise RuntimeError("unmatched H.264 fragment")
        elif self.fragment is not None:
            raise RuntimeError("missing H.264 fragment end")
        if not self.frames and 1 <= nal <= 4:
            raise RuntimeError("RTSP did not start with an H.264 IDR")
        # Retain the initial SPS/PPS and every picture across joins and exits.
        if self.sample is not None and (self.frames or nal in (5, 7, 8)):
            if fragment:
                if start:
                    self.sample.write(b"\0\0\0\1" + bytes([(data[12] & 0xe0) | nal]))
                self.sample.write(data[14:])
            else:
                self.sample.write(b"\0\0\0\1" + data[12:])
        if fragment:
            if not end:
                return
            self.fragment = None
        self.picture |= nal in (1, 5)
        if marker and self.picture:
            self.frames += 1
            self.counted = self.timestamp
            self.picture = False
            if self.sample is not None:
                self.complete_bytes = self.sample.tell()

    async def receive(self, reader):
        while await reader.readexactly(1) == b"$":
            await self.packet(reader)
        raise RuntimeError("expected interleaved RTP")


@contextlib.asynccontextmanager
async def connection(ssh, port):
    client = await asyncio.create_subprocess_exec(
        *ssh, "-W", f"127.0.0.1:{port}", "root@127.0.0.1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
    )
    try:
        yield client
    finally:
        if client.returncode is None:
            client.terminate()
        await client.communicate()


@contextlib.asynccontextmanager
async def receiving(view, reader):
    view.task = asyncio.create_task(view.receive(reader))
    try:
        yield view
    finally:
        view.task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await view.task
    # Count the complete pictures on this connection, including any received
    # while the other viewer was connecting or disconnecting.
    Path(view.sample.name).with_suffix(".frames").write_text(f"{view.frames}\n")


@contextlib.asynccontextmanager
async def viewer(ssh, sample):
    async with connection(ssh, 8554) as client:
        _, sdp = await request(client, 1, "DESCRIBE", URL, "Accept: application/sdp")
        track, payload_type = video_track(sdp)
        fields, _ = await request(
            client, 2, "SETUP", URL + "/" + track,
            "Transport: RTP/AVP/TCP;unicast;interleaved=0-1",
        )
        session = fields["session"].split(";", 1)[0]
        view = Viewer(payload_type, sample)
        await request(client, 3, "PLAY", URL, f"Session: {session}", view)
        async with receiving(view, client.stdout):
            yield view
        # We may have cancelled the reader partway through one RTP picture.
        # Keep everything through the final marker, including the first IDR.
        sample.truncate(view.complete_bytes)


@contextlib.asynccontextmanager
async def desktop(ssh, sample, password, peer_id):
    from video_rustdesk import RustDeskViewer

    async with connection(ssh, 21118) as client:
        view = RustDeskViewer(sample)
        await view.connect(client, password, peer_id)
        async with receiving(view, client.stdout):
            yield view


async def progress(stage, *views):
    baseline = [v.timestamps for v in views]
    for _ in range(100):
        await asyncio.sleep(0.1)
        for v in views:
            if v.task.done():
                v.task.result()
        counts = [v.timestamps - n for v, n in zip(views, baseline)]
        if min(counts) >= 5:
            print(f"{stage}: H.264 timestamps {counts}", flush=True)
            return
    raise RuntimeError(f"{stage} stalled: {counts}")


async def check_pair(protocol, first, peer):
    await progress(f"{protocol} single", first)
    async with peer as second:
        await progress(f"{protocol} join", second)
        # Start both counters afresh once the late reader has video.
        await progress(f"{protocol} concurrent", first, second)
    await progress(f"{protocol} after disconnect", first)


async def main(directory, ssh, password):
    with contextlib.ExitStack() as files:
        def sample(name):
            return files.enter_context((directory / f"{name}.h264").open("wb"))

        async with desktop(ssh, sample("rustdesk"), password, b"qemu-first") as first:
            peer = desktop(ssh, sample("rustdesk-peer"), password, b"qemu-second")
            await check_pair("RustDesk", first, peer)

        async with viewer(ssh, sample("rtsp")) as first:
            await check_pair("RTSP", first, viewer(ssh, sample("rtsp-peer")))
            async with desktop(ssh, sample("rustdesk-mixed"), password, b"qemu-mixed") as other:
                await progress("RTSP + RustDesk", first, other)
            await progress("RTSP after RustDesk disconnect", first)


if __name__ == "__main__":
    task = main(Path(sys.argv[1]), sys.argv[2:], sys.stdin.buffer.readline().strip())
    asyncio.run(asyncio.wait_for(task, timeout=120))
