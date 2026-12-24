"""What a SteelSeries Aerox 3 should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesAerox3Controller.cpp lines 78-125; closing from rivalcfg (commit 189ff05f)
devices/aerox3.py, its default lighting, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1836", "0100", 3, 3
OTHERS = [("1038:1146", "0100", 0), ("1038:1836", "0100", 0), ("1038:1836", "0100", 1), ("1038:1837", "0100", 3), ("1532:1836", "0100", 3)]
# The real one: 514 bytes feature, 64 in and out.
DESCRIPTOR = bytes.fromhex("06c0ff0901a10106c1ff150026ff00750809f09540810209f19540910209f2960202b102c0")
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
CLOSING = [("o", bytes([0, 0x22, 7]))]  # rainbow on all three; rivalcfg adds no zeros here
COLORS = [("o", pad(65, [0, 0x21, 1 << zone]), rgb_at(3 + 3 * zone, 3, [zone])) for zone in range(3)]
frame, part, valid = family(COLORS, also=CLOSING)
NEVER = [*spoiled(COLORS[0][:2]), ("f", pad(65, [0, 0x2D])), *(("o", pad(65, start)) for start in (
    [0, 0x2D], [0, 0x23, 100], [0, 0x11], [0, 0x27, 1], [0, 0x26, 1], [0, 0x2A], [0, 0x2B, 1], [0, 0x21, 8], [0, 0x21, 1, 0, 0, 0, 9], [0, 0x61, 1])), ("f", pad(65, [0, 0x90]))]
# sensitivity (OpenRGB's start), brightness, save, default lighting, reactive, buttons, polling rate, a fourth light, zone 2's color in zone 1's
