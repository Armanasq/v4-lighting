"""What a Lenovo Legion K500 keyboard should get, written from OpenRGB (commit a4d6ce27) LenovoLegionK500Controller: LenovoK500Controller.cpp lines 133-139
and 163-239, RGBController_LenovoK500.cpp lines 156-170 (Static, brightness 2, speed 3), LenovoK500ControllerDetect.cpp line 37, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "17ef:60d5", "0100", 3, 1
OTHERS = [*(("17ef:60d5", "0100", i) for i in (0, 1, 2)), ("17ef:60d6", "0100", 3), ("17ef:619a", "0100", 3), ("1532:60d5", "0100", 3)]


def described(way="o", size=64):
    return descriptor(0xFF00, 1, ("f", 8, 0), (way, size, 0))  # made up: the source names the interface, but no usage


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 65), described("o", 63), described("f", 64)]
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
KEEPS = True  # the source marks this mode with "automatic save" (RGBController_LenovoK500.cpp line 159)
PALETTE = bytes.fromhex("ff000000 ffffff00 00ff0000 0000ff00 ff00ff00 ff00ffff 000000ff ff00")  # as it stands there; the color takes the first three
BEGIN = ("f", pad(9, [0, 0x14, 0, 0x5A]))
COLORS = [("o", pad(65, bytes([0, 1, 1, 2, 3]) + bytes(12) + PALETTE), rgb_at(0x11, 3, [0]))]
frame, part, valid = family(COLORS, [BEGIN], whole=True)
CLOSING = frame(soft(LIGHTS))


def changed(at, byte):
    base = bytearray(COLORS[0][1])
    base[at] = byte
    return "o", bytes(base)


NEVER = [*spoiled(COLORS[0][:2]), *spoiled(BEGIN), *(changed(2, mode) for mode in (0, *range(2, 13))), *(changed(3, bright) for bright in (0, 1, 3)),
         *(changed(4, speed) for speed in (0, 1, 2, 4)), changed(1, 0), changed(1, 2), changed(5, 1), changed(0x15, 0), changed(0x31, 1), changed(0x40, 1),
         *(("f", pad(9, start)) for start in ([0, 0x14], [0, 0x14, 1, 0x5A], [0, 0x14, 0, 0x5B], [0, 8, 2, 0x33, 0, 50, 0, 0, 1], [0, 9, 2, 50]))]
# other modes, brightnesses, speeds; the second color, the keys of the mode "Custom"; other features
