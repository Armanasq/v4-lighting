"""What a SteelSeries Aerox 3 Wireless without its cable should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesAeroxWirelessController.cpp lines 69-260; rivalcfg (commit 189ff05f) devices/aerox9_wireless_wired.py and
aerox3_wireless_wireless.py have the same bytes without the zeros behind them, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1838", "0100", 3, 3
OTHERS = [("1038:1146", "0100", 0), ("1038:1838", "0100", 0), ("1038:1838", "0100", 1), ("1038:1839", "0100", 3), ("1532:1838", "0100", 3)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0), ("f", 64, 0))  # made up
# Made up: the sources read an answer after every report and do not say what is in it.
ASKS = False  # each color is answered, but opening asks nothing. The source passes over a missing answer: the mouse sleeps
ANSWERS = [f"o 00{c:02x} {c:02x}" + "00" * 63 for c in (0x61, 0x62)]
OPENING, VERSION = [], 0
GAP, FPS = 2, 25  # chosen by this project
CLOSING = [("o", pad(64, [0, 0x62, 0xFF]))]  # rainbow
COLORS = [("o", pad(64, [0, 0x61, 1, zone]), rgb_at(4, 3, [zone])) for zone in range(3)]
frame, part, valid = family(COLORS, also=CLOSING)
NEVER = [*spoiled(COLORS[0][:2]), ("f", pad(64, [0, 0x2D])), *(("o", pad(64, start)) for start in (
    [0, 0x6D], [0, 0x63, 10], [0, 0x63, 15, 1], [0, 0x69], [0, 0x51], [0, 0x67, 1], [0, 0x66, 1, 0, 9, 9, 9], [0, 0x6A], [0, 0x6B, 1],
    [0, 0x61, 1, 3], [0, 0x21, 1, 0], [0, 0xD2]))]
# sensitivity (OpenRGB's start), brightness, dimming, sleep, save, default lighting, the reactive color, buttons, polling rate, a fourth light, the cable twin, battery
