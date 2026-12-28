"""What an AOC AGON AMM700 mousepad should get, written from OpenRGB (commit a4d6ce27) AOCMousematController.cpp SendDirect and SendPacket, .h lines 24 to 52,
AOCMousematControllerDetect.cpp, and not from the driver.

By hand: feature 20, brightness 03, speed 02 (medium, which the source always sends here), 00 clockwise, 01, 00 for steady, the color, and 23 bytes that never change."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "3938:1162", "0100", 1, 1
OTHERS = [*(("3938:1162", "0100", i) for i in (0, 2, 3)), ("3938:1178", "0100", 1), ("3938:1179", "0100", 1), ("3938:1163", "0100", 1), ("1532:1162", "0100", 1)]


def described(way="f", size=31, number=0x20, page=0xFF19, usage=0xFF19):
    return descriptor(page, usage, (way, size, number))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o"), described(size=59), described(size=30), described(number=0x21), described(page=0xFF00), described(usage=1)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 10  # chosen by this project
KEEPS = True  # the source marks the mousepad as saving by itself ("@save :robot:")
BASE = bytes([0x20, 3, 2, 0, 1, 0, 0, 0, 0, 0xFF, 0, 0, 0xFF, 0x3F, 0, 0xFF, 0xFF, 0, 0, 0xFF, 0, 0, 0, 0xFF, 0, 0xFF, 0xFF, 0xFF, 0, 0xFF, 0x32, 0x32])
COLORS = [("f", BASE, rgb_at(6, 3, [0]))]
frame, part, valid = family(COLORS)
CLOSING = frame(soft(LIGHTS))  # no way back in the source
NEVER = [*spoiled(COLORS[0][:2]), *(("f", BASE[:at] + bytes([BASE[at] ^ 1]) + BASE[at + 1:]) for at in range(32) if at not in (6, 7, 8)), ("f", pad(32, [0x20])), ("f", pad(60, BASE)),
         *(("f", BASE[:5] + bytes([mode]) + BASE[6:]) for mode in range(1, 256))]  # other effects
