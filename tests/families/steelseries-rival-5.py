"""What a SteelSeries Rival 5 should get, written from two sources and not from the driver:
rivalcfg (commit 189ff05f) rivalcfg/devices/rival5.py: 21, two bytes that say which of ten lights, their colors in a row, as an output report; 22 FF 03 its rainbow;
doc/devices/rival5.rst line 61. OpenRGB (commit a4d6ce27) SteelSeriesRival5Controller.cpp UpdateLEDs, SteelSeriesControllerDetect.cpp line 514 (interface
0, page FFC0): the same bytes for all ten at once, 21 FF 03, but as a feature report of 63 bytes. It goes out here as rivalcfg sends it, like all other
mice of this maker."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:183c", "0100", 0, 10
OTHERS = [*(("1038:183c", "0100", i) for i in (1, 2, 3)), ("1038:183d", "0100", 0), ("1038:1836", "0100", 0), ("1532:183c", "0100", 0)]
# Made up: that of an Aerox 3, 514 bytes feature, 64 in and out.
DESCRIPTOR = bytes.fromhex("06c0ff0901a10106c1ff150026ff00750809f09540810209f19540910209f2960202b102c0")
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
KEEPS = True  # OpenRGB: it "saves the current state automatically". rivalcfg: "not saved in the onboard memory anymore"
CLOSING = [("o", pad(65, [0, 0x22, 0xFF, 3]))]
COLORS = [("o", pad(65, [0, 0x21, 0xFF, 3]), rgb_at(4, 3, range(10)))]
frame, part, valid = family(COLORS, also=CLOSING)
MORE = [SimpleNamespace(ID="1038:183e", RELEASE=RELEASE, INTERFACE=0, LIGHTS=LIGHTS, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)]
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(CLOSING[0]), *(("o", pad(65, [0, *start])) for start in (
    [0x11], [0x11, 0], [0x27], [0x27, 1], [0x26], [0x26, 1, 0, 9, 8, 7], [0x23, 0x64], [0x23], [0x2A], [0x2B, 1], [0x2D], [0x21, 0xFF, 7], [0x21, 0xFF], [0x21, 0xFF, 3, *bytes(30), 1],
    [0x22, 0xFF], [0x22, 0xFF, 7], [0x22, 0, 0], [0x61, 0xFF, 3], [0x90]))]
# saving, the light at the start, reactive, brightness, buttons, polling rate, sensitivity, an eleventh light, other effects, the version
