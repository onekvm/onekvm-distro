#!/usr/bin/env python3
"""Generate one machine's EDID presets and installation list."""

import argparse
from pathlib import Path

from edid_modes import common_presets, product_id


EDID_DIR = Path(__file__).resolve().parent
MACHINES = ("sg200x", "pro", "picokvm", "go")


# name, pixel clock (kHz), active/blanking, sync front porch/width, polarity, VIC.
# 1440p uses DMT 0x58 (CVT reduced blanking), nominally 59.95 Hz.
PRO_MODES = [
    ("720p60", 74250, 1280, 370, 720, 30, 110, 40, 5, 5, 0x1E, 4),
    ("1080p60", 148500, 1920, 280, 1080, 45, 88, 44, 4, 5, 0x1E, 16),
    ("1440p60", 241500, 2560, 160, 1440, 41, 48, 32, 3, 5, 0x1A, 0),
    ("2160p30", 297000, 3840, 560, 2160, 90, 176, 88, 8, 10, 0x1E, 95),
]
MODE_1080P120 = (
    "1080p120", 297000, 1920, 280, 1080, 45, 88, 44, 4, 5, 0x1E, 63,
)

MODE_1440P30 = (
    "1440p30", 120360, 2560, 160, 1440, 35, 48, 32, 3, 5, 0x1A, 0,
)

# SG200x originally shipped these three presets separately from its catalogue.
# Keep their original timings, display flags and range descriptors.
SG200X_MODES = [
    (("720p90", 112860, 1280, 370, 720, 40, 110, 40, 5, 5, 0x1E, 0), 90, 150),
    (("1440p30", 120360, 2560, 160, 1440, 35, 48, 32, 3, 5, 0x1E, 0), 60, 150),
    (("1620p30", 150480, 2880, 160, 1620, 30, 48, 32, 3, 5, 0x1E, 0), 60, 160),
]


def timing(mode, image_width, image_height):
    _, clock, w, hb, h, vb, hf, hs, vf, vs, flags, _ = mode
    d = bytearray(18)
    d[:2] = (clock // 10).to_bytes(2, "little")
    d[2:8] = bytes((w & 255, hb & 255, (w >> 8) << 4 | hb >> 8,
                    h & 255, vb & 255, (h >> 8) << 4 | vb >> 8))
    d[8:12] = bytes((hf & 255, hs & 255, (vf & 15) << 4 | vs & 15,
                     (hf >> 8) << 6 | (hs >> 8) << 4 | (vf >> 4) << 2 | vs >> 4))
    d[12:15] = bytes((image_width & 255, image_height & 255,
                     (image_width >> 8) << 4 | image_height >> 8))
    d[17] = flags
    return d


def descriptor(tag, payload):
    return b"\0\0\0" + bytes((tag, 0)) + payload


def data_block(tag, payload):
    return bytes(((tag << 5) | len(payload),)) + bytes(payload)


def checksum(block):
    block[127] = -sum(block[:127]) & 255
    return block


def generate_pro_mode(index, modes=PRO_MODES, display_name=None, *, factory=False):
    assert 0 <= index < len(modes)
    mode = modes[index]
    name = mode[0]
    clock = max(m[1] for m in modes[:index + 1])
    base = bytearray(128)
    base[:8] = bytes.fromhex("00ffffffffffff00")
    base[8:10] = bytes.fromhex("3d76")  # OKV (OneKVM).
    width, height = mode[2], mode[4]
    refresh = int(name.split("p")[1])
    product = 0x630C if factory else product_id(width, height, refresh)
    base[10:12] = product.to_bytes(2, "little")
    base[16:25] = bytes((1, 36, 1, 3, 0x80, 64, 36, 120, 0x0E))
    base[25:35] = bytes.fromhex("ee91a3544c99260f5054")  # sRGB.
    base[35:38] = bytes((0xA1, 0x08, 0))  # BIOS-safe established timings.
    base[38:54] = b"\x01\x01" * 8
    base[54:72] = timing(mode, 640, 360)
    label = (display_name or "OneKVM " + (name.replace("2160p", "4K")
                                         if index >= 3 else name.removesuffix("60"))).encode()
    assert len(label) <= 12
    base[72:90] = descriptor(0xFC, (label + b"\n").ljust(13, b" "))
    max_h = max(49, max((m[1] + m[2] + m[3] - 1) // (m[2] + m[3])
                        for m in modes[:index + 1]))
    max_v = max(75, max((m[1] * 1000 + (m[2] + m[3]) * (m[4] + m[5]) - 1)
                        // ((m[2] + m[3]) * (m[4] + m[5]))
                        for m in modes[:index + 1]))
    limits = bytes((24, max_v, 15, max_h, (clock + 9999) // 10000, 0, 10))
    base[90:108] = descriptor(0xFD, limits + b" " * 6)
    base[108:126] = descriptor(0x10, bytes(13))
    base[126] = 1

    # Each preset advertises its preferred timing and lower-bandwidth modes.
    # The first base DTD is preferred. 1440p has no CTA VIC.
    vics = [m[-1] for m in reversed(modes[:index + 1]) if m[-1]]
    vics.append(1)  # 640x480p60.
    blocks = data_block(2, vics)
    blocks += data_block(1, (0x09, 0x04, 0x07))  # Stereo LPCM, 48 kHz, 16/20/24 bit.
    blocks += data_block(4, (1, 0, 0))  # Front left/right.
    hdmi = [3, 12, 0, 0x10, 0, 0, min(60, (clock + 4999) // 5000)]
    if index >= 3:
        hdmi += [0x20, 0, 0x20, 1]  # HDMI 1.4 VIC 1: 3840x2160p30.
    blocks += data_block(3, hdmi)
    # VCDB: selectable RGB/YCbCr quantization; CE and IT modes underscanned.
    blocks += data_block(7, (0, 0xCA))
    cta = bytearray(128)
    # The preferred timing is the base-block DTD.  The optional CTA DTD for
    # 2160p30 is an additional mode and must not be advertised as native.
    cta[:4] = bytes((2, 3, 4 + len(blocks), 0xf1 if factory else 0xf0))
    cta[4:4 + len(blocks)] = blocks
    if index >= 3:
        offset = 4 + len(blocks)
        cta[offset:offset + 18] = timing(modes[2], 640, 360)
    return bytes(checksum(base) + checksum(cta))


def generate_sg200x_mode(mode, max_vertical_hz, max_horizontal_khz):
    name, clock, width, _, height, *_ = mode
    refresh = int(name.split("p")[1])
    base = bytearray(128)
    base[:10] = bytes.fromhex("00ffffffffffff003d76")
    base[10:12] = product_id(width, height, refresh).to_bytes(2, "little")
    base[16:25] = bytes((1, 36, 1, 3, 0x80, 37, 21, 120, 0x0A))
    base[38:54] = b"\x01\x01" * 8
    base[54:72] = timing(mode, 370, 210)
    label = ("OneKVM " + name[:name.index("p") + 1] + "\n").encode()
    base[72:90] = descriptor(0xFC, label.ljust(13, b" "))
    limits = bytes((24, max_vertical_hz, 15, max_horizontal_khz, 25, 0, 10))
    base[90:108] = descriptor(0xFD, limits + b" " * 6)
    base[108:126] = descriptor(0x10, bytes(13))
    base[126] = 1

    blocks = data_block(2, (1,))  # 640x480p60 fallback.
    blocks += data_block(1, (0x09, 0x04, 0x07))
    blocks += data_block(4, (1, 0, 0))
    blocks += data_block(3, (3, 12, 0, 0x10, 0, 0, (clock + 4999) // 5000))
    blocks += data_block(7, (0, 0xCA))
    cta = bytearray(128)
    cta[:4] = bytes((2, 3, 4 + len(blocks), 0xf0))
    cta[4:4 + len(blocks)] = blocks
    return bytes(checksum(base) + checksum(cta))


def machine_presets(machine):
    # Keep 1080p60 in the Pro mode table as a fallback for other Pro presets.
    # The shared factory EDID uses its historical product ID and CTA flags.
    yield "1080p60", generate_pro_mode(1, factory=True)
    if machine in ("pro", "go"):
        yield "720p60", generate_pro_mode(0)
    if machine == "go":
        return
    if machine == "pro":
        yield "1440p60", generate_pro_mode(2)
        yield "2160p30", generate_pro_mode(3)
        yield "1080p120", generate_pro_mode(
            2, modes=(*PRO_MODES[:2], MODE_1080P120), display_name="OneKVM 120Hz")
        yield "1440p30", generate_pro_mode(
            2, modes=(*PRO_MODES[:2], MODE_1440P30), display_name="OneKVM QHD30")
    if machine == "sg200x":
        for mode, max_vertical_hz, max_horizontal_khz in SG200X_MODES:
            yield mode[0], generate_sg200x_mode(mode, max_vertical_hz, max_horizontal_khz)
    yield from common_presets(machine)


def generate_presets(machine, destination):
    destination.mkdir(parents=True, exist_ok=True)
    entries = {"factory.edid.bin": "1080p60.edid.bin"}
    for name, data in machine_presets(machine):
        filename = f"{name}.edid.bin"
        source = f"{machine}/{filename}" if name == "1440p30" else filename
        path = destination / source
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        entries[filename] = source
    (destination / f"{machine}.list").write_text(
        "".join(f"{entries[name]} {name}\n" for name in sorted(entries)),
        encoding="ascii",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--machine", required=True, choices=MACHINES)
    parser.add_argument("--output", type=Path, default=EDID_DIR,
                        help="destination directory (default: this script's directory)")
    args = parser.parse_args()
    generate_presets(args.machine, args.output)
