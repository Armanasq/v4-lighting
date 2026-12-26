"""What a SteelSeries Rival 300 should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesRivalController.cpp lines 97-330, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1710", "0100", 0, 2
OTHERS = [("1038:1146", "0100", 0), ("1038:1710", "0100", 1), ("1038:1710", "0100", 2), ("1038:1711", "0100", 0), ("1532:1710", "0100", 0)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("o", 9, 0), ("i", 9, 0))  # made up. The answer is an input report, which has to be declared
ANSWERS, OPENING, VERSION = ["o 001000 2101"], [("o", bytes([0, 0x10, 0]))], 0  # its version, asked before anything else: OpenRGB GetFirmwareVersion, rivalcfg firmware_version
GAP, FPS = 2, 25  # chosen by this project
MARK = 3  # bytes in front of the first color
COLORS = [("o", pad(10, [0, 8, zone]), rgb_at(3, 3, [zone - 1])) for zone in (1, 2)]  # logo, wheel
frame, part, valid = family(COLORS, [("o", pad(10, [0, 7, zone, 1])) for zone in (1, 2)], also=OPENING)  # the steady effect of both
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), *(("o", pad(10, start)) for start in (
    [0, 9], [0, 3, 1, 8], [0, 3, 2, 8], [0, 4, 0, 1], [0, 0x31], [0, 7, 1, 3], [0, 7, 3, 1], [0, 8, 3, 9, 9, 9], [0, 8, 0, 9, 9, 9], [0, 5, 0, 9, 9, 9]))]
# save, sensitivity (two), polling rate, buttons, pulsating, a third zone, a zone 0, the Rival 100's color
