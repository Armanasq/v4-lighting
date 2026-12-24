"""What a SteelSeries Aerox 9 Wireless on its cable should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesAeroxWirelessController.cpp lines 69-260; rivalcfg (commit 189ff05f) devices/aerox9_wireless_wired.py and
aerox3_wireless_wireless.py have the same bytes without the zeros behind them, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:185a", "0100", 3, 3
OTHERS = [("1038:1146", "0100", 0), ("1038:185a", "0100", 0), ("1038:185a", "0100", 1), ("1038:185b", "0100", 3), ("1532:185a", "0100", 3)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0), ("f", 64, 0))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
CLOSING = [("o", pad(64, [0, 0x22, 0xFF]))]  # rainbow
COLORS = [("o", pad(64, [0, 0x21, 1, zone]), rgb_at(4, 3, [zone])) for zone in range(3)]
frame, part, valid = family(COLORS, also=CLOSING)
NEVER = [*spoiled(COLORS[0][:2]), ("f", pad(64, [0, 0x2D])), *(("o", pad(64, start)) for start in (
    [0, 0x2D], [0, 0x23, 10], [0, 0x23, 15, 1], [0, 0x29], [0, 0x11], [0, 0x27, 1], [0, 0x26, 1, 0, 9, 9, 9], [0, 0x2A], [0, 0x2B, 1],
    [0, 0x21, 1, 3], [0, 0x61, 1, 0], [0, 0x92]))]
# sensitivity (OpenRGB's start), brightness, dimming, sleep, save, default lighting, the reactive color, buttons, polling rate, a fourth light, the wireless twin, battery
