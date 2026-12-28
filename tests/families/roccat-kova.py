"""What a Roccat Kova of 2016 and a Nyth should get, written from roccat-tools (commit 1e29179) and not from the driver:
kova2016/libroccatkova2016/kova2016_gfx.c and nyth/libroccatnyth/nyth_gfx.c, the live colors (GfxData), kova2016_talk.c and nyth_talk.c, talkfx_off;
KNOWN_LIMITATIONS: one color counts for both lights. The bytes below are those that the source's own structures give when a C compiler lays them out.
After each report that tool waits 150 ms (kova2016_device.c and nyth_device.c)."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:2cee", "0100", 0, 1
OTHERS = [("1e7d:2cee", "0100", 1), ("1e7d:2cee", "0100", 2), ("1e7d:2ced", "0100", 0), ("1532:2cee", "0100", 0)]
SIZES = ("f", 2, 4), ("f", 27, 6), ("f", 7, 9), ("f", 15, 0x10)  # as long as the source sends them
DESCRIPTOR = descriptor(0x0B, 0, *SIZES)  # made up
WRONG_SIZES = [descriptor(0x0B, 0, *SIZES[:3]), descriptor(0x0B, 0, *SIZES[:3], ("f", 14, 0x10)), descriptor(0x0B, 0, *SIZES[:3], ("o", 15, 0x10)), descriptor(0xFF00, 1, *SIZES)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS, MARK = 150, 6, 10  # the source waits so long; bytes in front of the first color
CLOSING = [("f", bytes.fromhex("1010ffffff0000000000000000000000"))]


def frame(rgb, model=3):
    return [("f", bytes([0x10, 0x10, 0, 0, 0, 1, model, 1, 1, 2, *rgb, *rgb]))]


def part(_, rgb):
    return frame(rgb)


def valid(way, r):
    r = bytes(r)
    return (way, r) in CLOSING or len(r) == 16 and [(way, r)] == frame(r[10:13])


assert frame(b"\x11\x22\x33")[0][1] == bytes.fromhex("10100000000103010102112233112233")
MORE = [SimpleNamespace(ID=i, RELEASE=RELEASE, INTERFACE=0, LIGHTS=1, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=lambda rgb, m=m: frame(rgb, m))
        for i, m in (("1e7d:2cef", 3), ("1e7d:2cf0", 3), ("1e7d:2e7c", 4), ("1e7d:2e7d", 4))]
GOOD = frame(bytes([1, 2, 3]))[0][1]
NEVER = [*spoiled(frame(bytes(3))[0]), *(("f", GOOD[:at] + bytes([GOOD[at] ^ 4]) + GOOD[at + 1:]) for at in range(1, 16)), ("f", frame(bytes(3), 4)[0][1]), ("f", CLOSING[0][1][:-1] + b"\1"),
         ("f", pad(28, [6, 0x1C])), ("f", bytes([4, 0, 0x80])), ("f", pad(8, [9, 8, 1])), ("f", pad(1026, [0x1B])), ("f", bytes([0x1C, 3, 1])), ("f", bytes([5, 4, 0, 0])), ("f", pad(6, [0x0F, 6]))]
# other modes and two colors, the Nyth's number, the stored profile, what asks for it, a reset, firmware, the profile in use, the sensor
