"""Exercise the QEMU video checks without starting a VM."""
import asyncio
import contextlib
import importlib.util
import io
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch


def load(name):
    path = Path(__file__).resolve().parents[1] / "x86" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rtsp = load("video-rtsp")
probe = load("video-probe")
rustdesk = load("video_rustdesk")
decoder = load("video-decode")


def interleaved(seq, timestamp, payload, marker=True):
    rtp = struct.pack(">BBHII", 0x80, 96 | (0x80 if marker else 0), seq, timestamp, 1)
    return struct.pack(">cBH", b"$", 0, len(rtp + payload)) + rtp + payload


class Responses(unittest.TestCase):
    def test_only_legacy_rdp_packages_with_system_freerdp_use_opkg(self):
        control = ("Package: onekvm-extension-rdp\nVersion: 0.1.3-r0\n"
                   "Depends: onekvm-core, onekvm-freerdp (>= 3.24.2), libjson-c5\n")
        self.assertEqual(probe.rdp_install_mode(control), "opkg")
        self.assertEqual(probe.rdp_install_mode(control.replace("0.1.3", "0.1.2")), "opkg")
        self.assertEqual(probe.rdp_install_mode(control.split("Depends:")[0]
                                               + "Depends: onekvm-freerdp\n"), "opkg")
        for different in ("", control.split("Depends:")[0],
                          control.replace("onekvm-freerdp (>= 3.24.2), ", ""),
                          control.replace("onekvm-freerdp", "onekvm-freerdp-dev"),
                          control.replace("0.1.3-r0", "0.1.3-r0.debug123"),
                          control.replace("0.1.3", "0.1.4"),
                          control.replace("extension-rdp", "extension-vnc")):
            with self.subTest(control=different):
                self.assertEqual(probe.rdp_install_mode(different), "host")

    def test_guest_fault_after_handshake_fails_even_if_health_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            log = directory / "qemu.log"
            log.write_bytes(b"Started onekvm-protocol-vnc[907]\r\n"
                            b"onekvm-protocol-vnc[907]: abort\r\n\xff")
            probe.check_guest_log(directory, "vnc")
            for line in (b"onekvm login: [   12.937881] onekvm-protocol[1022]: segfault at 1234",
                         b"onekvm-protocol-sunshine[92]: abort at 0 (core dumped)",
                         b"[  15.1] traps: onekvm-protocol-rtsp[123] general protection fault"):
                log.write_bytes(line + b"\r\n")
                with self.assertRaisesRegex(SystemExit, "guest video process crashed"):
                    probe.check_guest_log(directory, "shutdown")
            summary = (directory / "summary.txt").read_text()
            self.assertEqual(summary.count("FAIL"), 3)
            self.assertNotIn("1234", summary)

    def test_missing_console_fails_with_a_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            with self.assertRaisesRegex(SystemExit, "could not read qemu.log"):
                probe.check_guest_log(directory, "shutdown")
            self.assertEqual((directory / "summary.txt").read_text(),
                             "FAIL could not read qemu.log by end of shutdown\n")

    def test_systemd_identifies_failure_even_without_a_kernel_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "qemu.log").touch()
            probe.check_guest_log(directory, "rdp", [
                b"onekvm-extension-rdp.service: Deactivated successfully.",
                b"other.service: Failed with result 'exit-code'.",
            ])
            for failure in (b"Main process exited, code=killed, status=11/SEGV",
                            b"Failed with result 'core-dump'."):
                with self.assertRaisesRegex(SystemExit, "onekvm-extension-rdp.service failed"):
                    probe.check_guest_log(directory, "sunshine", [
                        b"onekvm-extension-rdp.service: " + failure,
                    ])
            self.assertNotIn("status=", (directory / "summary.txt").read_text())

    def test_vnc_requires_a_complete_server_init(self):
        greeting = b"RFB 003.008\n\x02\x01\x02"
        init = struct.pack(">IHHBB14xI", 0, 1280, 720, 32, 24, 6) + b"OneKVM"
        reply = greeting + init
        self.assertTrue(probe.valid("vnc", reply))
        for end in range(len(reply)):
            self.assertFalse(probe.valid("vnc", reply[:end]))
        self.assertFalse(probe.valid("vnc", greeting[:13] + b"\x02\x10" + init))
        for index, value in [(3, 1), (4, 0), (8, 0), (9, 33)]:
            changed = bytearray(init)
            changed[index] = value
            self.assertFalse(probe.valid("vnc", greeting + changed))

    def test_sunshine_recognizes_challenge_without_phrase(self):
        reply = (b'HTTP/1.1 200 OK\r\n\r\n<root status_code="400"><paired>0</paired>'
                 b'<error>no pairing session</error></root>')
        self.assertTrue(probe.valid("sunshine-pair", reply))
        self.assertFalse(probe.valid("sunshine-pair", reply.replace(
            b"no pairing session", b"unknown pairing phase")))

    def test_select_h264_video_only(self):
        sdp = (b"m=audio 0 RTP/AVP 96\r\na=control:track1\r\n"
               b"m=video 0 RTP/AVP 98\r\na=rtpmap:98 H264/90000\r\na=control:track2\r\n")
        self.assertEqual(rtsp.video_track(sdp), ("track2", 98))
        with self.assertRaises(RuntimeError):
            rtsp.video_track(sdp.replace(b"rtpmap:98", b"rtpmap:96"))


class RustDeskVideo(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def frame(pts, nal, key):
        data = b"\x00\x00\x00\x01" + bytes([nal, 1])
        frame = b"\x0a\x06" + data + bytes([16, key, 24, pts])
        return b"\x0a" + bytes([len(frame)]) + frame

    async def test_direct_login_and_pictures(self):
        reader = asyncio.StreamReader()
        # Hash, followed by a LoginResponse containing PeerInfo.
        reader.feed_data(b"\x20\x4a\x06\x0a\x01s\x12\x01n" +
                         b"\x19\x00\x42\x04\x12\x02\x08\x01")
        reader.feed_eof()
        client = type("Client", (), {"stdin": self, "stdout": reader})()
        desktop = rustdesk.RustDeskViewer()
        await desktop.connect(client, b"test", b"qemu-second")
        self.assertEqual(int.from_bytes(self.packet[:2], "little") >> 2, len(self.packet) - 2)
        request = dict(rustdesk.fields(self.packet[2:]))[7]
        self.assertEqual(dict(rustdesk.fields(request))[4], b"qemu-second")
        self.assertEqual(len(dict(rustdesk.fields(request))[2]), 32)
        encoded = (self.frame(1, 0x65, True) + self.frame(1, 0x41, False) +
                   self.frame(2, 0x67, False) + self.frame(3, 0x41, False))
        desktop.video(b"\x52" + bytes([len(encoded)]) + encoded)
        self.assertEqual(desktop.frames, 3)
        self.assertEqual(desktop.timestamps, 2)
        late = self.frame(2, 0x41, False)
        with self.assertRaises(RuntimeError):
            desktop.video(b"\x52" + bytes([len(late)]) + late)

    def test_sample_includes_video_payloads_beyond_startup(self):
        sample = io.BytesIO()
        desktop = rustdesk.RustDeskViewer(sample)
        for pts in range(7):
            encoded = self.frame(pts, 0x41 if pts else 0x65, not pts)
            desktop.video(b"\x52" + bytes([len(encoded)]) + encoded)
        self.assertEqual(desktop.frames, 7)
        self.assertEqual(sample.getvalue(), b"\0\0\0\1\x65\1" + b"\0\0\0\1\x41\1" * 6)

    def write(self, packet):
        self.packet = packet

    async def drain(self):
        pass

    def test_reject_missing_idr_and_truncated_fields(self):
        for nal, key in [(0x41, True), (0x67, True), (0x65, False), (0xe5, True)]:
            encoded = self.frame(1, nal, key)
            with self.assertRaises(RuntimeError):
                rustdesk.RustDeskViewer().video(b"\x52" + bytes([len(encoded)]) + encoded)
        for data in [b"\x0a\x03a", b"\x80", b"\x08\x80", b"\x00"]:
            with self.assertRaises(ValueError):
                list(rustdesk.fields(data))

    async def test_reject_header_only_and_oversized_packet(self):
        self.assertIsNone(rustdesk.NAL_HEADER.search(b"\x00\x00\x01\x65"))
        reader = asyncio.StreamReader()
        reader.feed_data(b"\xff\xff\xff\xff")
        with self.assertRaises(ValueError):
            await rustdesk.message(reader)


class InterleavedVideo(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.viewer = rtsp.Viewer()
        self.reader = asyncio.StreamReader()

    async def packet(self, *args):
        self.reader.feed_data(interleaved(*args)[1:])
        await self.viewer.packet(self.reader)

    async def test_reject_partial_or_predicted_start(self):
        for payload in (b"\x7c\x45a", b"\x61b", b"\x7c\x81c"):
            with self.subTest(payload=payload):
                self.viewer = rtsp.Viewer()
                with self.assertRaises(RuntimeError):
                    await self.packet(1, 1, payload, False)
                self.assertEqual(self.viewer.frames, 0)

    async def test_reject_split_or_reused_picture_timestamp(self):
        await self.packet(1, 3, b"\x65a", False)
        with self.assertRaisesRegex(RuntimeError, "before picture marker"):
            await self.packet(2, 4, b"\x65b")
        self.viewer = rtsp.Viewer()
        await self.packet(1, 3, b"\x65a")
        with self.assertRaisesRegex(RuntimeError, "after picture marker"):
            await self.packet(2, 3, b"\x65b")

    async def test_complete_multislice_keyframe_and_sequence_wrap(self):
        await self.packet(65534, 3, b"\x67c", False)
        await self.packet(65535, 3, b"\x7c\x85d", False)
        self.assertEqual(self.viewer.frames, 0)
        await self.packet(0, 3, b"\x7c\x45e", False)
        self.assertEqual(self.viewer.frames, 0)
        await self.packet(1, 3, b"\x65f")
        await self.packet(2, 4, b"\x61g")
        self.assertEqual(self.viewer.frames, 2)

    async def test_reject_fragment_corruption(self):
        for event in [(2, 2, b"\x7c\x45a"), (2, 1, b"\x7c\x41b"),
                      (2, 1, b"\x7c\x05c"), (3, 1, b"\x7c\x45d"), (2, 1, b"\x61e")]:
            with self.subTest(event=event):
                self.viewer = rtsp.Viewer()
                await self.packet(1, 1, b"\x7c\x85a", False)
                with self.assertRaises(RuntimeError):
                    await self.packet(*event)
                self.assertEqual(self.viewer.frames, 0)

    async def test_annex_b_sample_starts_at_idr_and_reassembles_fu_a(self):
        sample = io.BytesIO()
        self.viewer = rtsp.Viewer(sample=sample)
        await self.packet(2, 2, b"\x67s", False)
        await self.packet(3, 2, b"\x68p", False)
        await self.packet(4, 2, b"\x7c\x85a", False)
        await self.packet(5, 2, b"\x7c\x05b", False)
        await self.packet(6, 2, b"\x7c\x45c")
        for seq in range(7, 12):
            await self.packet(seq, seq, b"\x61d")
        self.assertEqual(self.viewer.frames, 6)
        nals = [b"\x67s", b"\x68p", b"\x65abc"] + [b"\x61d"] * 5
        self.assertEqual(sample.getvalue(), b"".join(b"\0\0\0\1" + nal for nal in nals))

    async def test_disconnect_discards_only_the_unfinished_tail(self):
        @contextlib.asynccontextmanager
        async def transport(*args):
            yield type("Client", (), {"stdout": self.reader})()

        sdp = b"m=video 0 RTP/AVP 96\r\na=control:track1\r\na=rtpmap:96 H264/90000\r\n"
        replies = [({}, sdp), ({"session": "abc"}, b""), ({}, b"")]
        self.reader.feed_data(interleaved(1, 1, b"\x65a"))
        for seq in range(2, 9):
            self.reader.feed_data(interleaved(seq, seq, b"\x61b"))
        self.reader.feed_data(interleaved(9, 9, b"\x61c", False) +
                              interleaved(10, 9, b"\x7c\x81d", False))
        with tempfile.TemporaryDirectory() as tmp, patch.object(rtsp, "connection", transport), \
                patch.object(rtsp, "request", side_effect=replies):
            path = Path(tmp) / "late.h264"
            with path.open("wb") as sample:
                async with rtsp.viewer([], sample) as view:
                    await asyncio.sleep(0)
                    self.assertEqual(view.fragment, 1)
            self.assertEqual(path.with_suffix(".frames").read_text(), "8\n")
            self.assertEqual(path.read_bytes(), b"\0\0\0\1\x65a" + b"\0\0\0\1\x61b" * 7)

    async def test_play_can_receive_rtp_before_reply(self):
        self.reader.feed_data(interleaved(1, 1, b"\x65a") +
                              b"RTSP/1.0 200 OK\r\nCSeq: 3\r\n\r\n")
        self.reader.feed_eof()
        client = type("Client", (), {"stdin": self, "stdout": self.reader})()
        fields, _ = await rtsp.request(client, 3, "PLAY", rtsp.URL, "Session: 1", self.viewer)
        self.assertEqual(fields["cseq"], "3")
        self.assertEqual(self.viewer.frames, 1)

    def write(self, request):
        self.assertTrue(request.startswith(b"PLAY "))

    async def drain(self):
        pass


class ConcurrentViewers(unittest.IsolatedAsyncioTestCase):
    async def test_first_reader_survives_peer_disconnect(self):
        first, second = object(), object()
        events = []

        @contextlib.asynccontextmanager
        async def peer():
            events.append("open")
            yield second
            events.append("close")

        async def record(stage, *views):
            events.append((stage, views))

        with patch.object(rtsp, "progress", record):
            await rtsp.check_pair("RustDesk", first, peer())
        self.assertEqual(events, [
            ("RustDesk single", (first,)), "open", ("RustDesk join", (second,)),
            ("RustDesk concurrent", (first, second)), "close",
            ("RustDesk after disconnect", (first,)),
        ])

    async def test_concurrent_check_rejects_an_idle_first_reader(self):
        first, second = rustdesk.RustDeskViewer(), rustdesk.RustDeskViewer()
        first.timestamps = 42
        first.task = second.task = asyncio.get_running_loop().create_future()

        async def tick(_):
            first.frames += 1  # Repeated timestamps do not demonstrate progress.
            second.timestamps += 1

        with patch.object(rtsp.asyncio, "sleep", tick):
            with self.assertRaisesRegex(RuntimeError, r"stalled: \[0, 100\]"):
                await rtsp.progress("RustDesk concurrent", first, second)


class HostDecoding(unittest.TestCase):
    streams = ("rtsp", "rtsp-peer", "rustdesk", "rustdesk-peer", "rustdesk-mixed")

    def write_counts(self, directory):
        for name in self.streams:
            (Path(directory) / f"{name}.frames").write_text("5\n")

    def test_decodes_each_client_including_both_rustdesk_peers(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(decoder.shutil, "which"):
            self.write_counts(tmp)
            with patch.object(decoder, "decode", return_value=5) as decode:
                decoder.check(Path(tmp))
            self.assertCountEqual([call.args[0].name for call in decode.call_args_list],
                                  [f"{name}.h264" for name in self.streams])

    def test_five_startup_pictures_cannot_hide_lost_pictures_later(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(decoder.shutil, "which"):
            self.write_counts(tmp)
            (Path(tmp) / "rustdesk-mixed.frames").write_text("6\n")
            with patch.object(decoder, "decode", return_value=5):
                with self.assertRaisesRegex(RuntimeError, "decoded 5 pictures for 6 access units"):
                    decoder.check(Path(tmp))
            self.assertIn("FAIL rustdesk-mixed.h264", (Path(tmp) / "summary.txt").read_text())

    def test_requires_five_decoded_pictures(self):
        with patch.object(decoder.subprocess, "run") as run:
            run.return_value.stdout = "#tb 0: 1/60\n" + "0, data\n" * 4
            with self.assertRaises(RuntimeError):
                decoder.decode(Path("rtsp.h264"))
            run.return_value.stdout += "0, data\n"
            self.assertEqual(decoder.decode(Path("rtsp.h264")), 5)
            run.return_value.stdout += "0, data\n"
            self.assertEqual(decoder.decode(Path("rtsp.h264")), 6)

    def test_records_missing_decoder_as_skipped(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(decoder.shutil, "which", return_value=None):
            decoder.check(Path(tmp))
            self.assertIn("SKIP", (Path(tmp) / "summary.txt").read_text())

    def test_identifies_failed_stream_and_propagates_decoder_error(self):
        failure = subprocess.CalledProcessError(1, ["ffmpeg", "-i", "/work/rtsp-peer.h264"])
        with tempfile.TemporaryDirectory() as tmp, patch.object(decoder.shutil, "which"):
            self.write_counts(tmp)
            with patch.object(decoder, "decode", side_effect=[5, failure]):
                with self.assertRaises(subprocess.CalledProcessError):
                    decoder.check(Path(tmp))
            summary = (Path(tmp) / "summary.txt").read_text()
            self.assertIn("FAIL rtsp-peer.h264", summary)
            self.assertNotIn("/work/", summary)
            self.assertNotIn("SKIP", summary)
