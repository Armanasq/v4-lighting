"""What a SteelSeries Arctis Nova 3 headset should get, written from OpenRGB (commit a4d6ce27) SteelSeriesArctisNova3Controller.cpp SetDirect, SelectZone and
ApplyZone, .h lines 17 to 19, RGBController_SteelSeriesArctisNova3.cpp DeviceUpdateLEDs, SteelSeriesControllerDetect.cpp line 523, and not from the driver.

Each of the two lights, the right one first, gets three reports, all with the number 6: 521 bytes with the color, 64 that choose its light, 64 that
apply. Applying is what the source's Save sends too, so every color counts as stored. What the fixed bytes between are, the source does not say."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:12ec", "0100", 4, 2
OTHERS = [*(("1038:12ec", "0100", i) for i in (0, 3, 5)), ("1038:12ed", "0100", 4), ("1038:12e0", "0100", 4), ("1532:12ec", "0100", 4)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 63, 7), ("o", 520, 6))  # made up: the source sends two lengths under one number
WRONG_SIZES = [descriptor(0xFF00, 1, ("o", 520, 6)), descriptor(0xFFC0, 2, ("o", 520, 6))]  # whether the real one declares 520 or 63 bytes is not known
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 10  # chosen by this project
KEEPS = True


def color(zone):
    base = bytearray(521)
    for at, byte in {0: 6, 1: 0xAA, 2: 1 - zone, 0x0D: 0x98, 0x0E: 0x3A, 0x15: 0x55, 0x17: 0x96, 0x1D: 1, 0x25: 2, 0x30: 0xFF}.items():
        base[at] = byte
    return "o", bytes(base), rgb_at(0x2D, 3, [zone])


COLORS = [color(0), color(1)]
SELECT = [("o", pad(64, [6, 0xA5, which, 0x0A])) for which in (2, 1)]
APPLY = [("o", pad(64, [6, which])) for which in (9, 0xA3)]
_, _, valid = family(COLORS, SELECT, APPLY)


def frame(rgb):
    return [("o", bytes(rgb[places[i]] if i in places else byte for i, byte in enumerate(base))) if report == 0 else (SELECT, APPLY)[report - 1][zone]
            for zone, (_, base, places) in enumerate(COLORS) for report in range(3)]


def part(_, rgb):
    return frame(rgb)


CLOSING = frame(soft(LIGHTS))  # no way back in the source
NEVER = [*(wrong for report in SELECT + APPLY + [one[:2] for one in COLORS] for wrong in spoiled(report)), *(("o", COLORS[0][1][:at] + b"\x5a" + COLORS[0][1][at + 1:]) for at in range(521) if at not in (0x2D, 0x2E, 0x2F)),
         *(("o", pad(64, [6, 0xA5, which, state])) for which in range(4) for state in (0, 1, 0x0B, *([0x0A] if which in (0, 3) else []))), *(("o", pad(64, [6, command])) for command in range(256) if command not in (9, 0xA3))]
# another light, off, every other command, such as the sound of the headset, which its interface has too
