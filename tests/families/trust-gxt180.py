"""What a Trust GXT 180 mouse should get, written from OpenRGB (commit a4d6ce27) TrustGXT180Controller.cpp SetMode, RGBController_TrustGXT180.cpp (Static,
brightness 5 of 5; it sets no speed), TrustControllerDetect.cpp line 74, and not from the driver.

By hand: feature 03 06 BB AA 2A 00 0A 00, the color, 01 for steady, 00, 05 for the brightness, 00 for the speed."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "145f:0248", "0100", 1, 1
OTHERS = [*(("145f:0248", "0100", i) for i in (0, 2, 3)), ("145f:026d", "0100", 1), ("145f:0249", "0100", 1), ("1532:0248", "0100", 1)]


def described(way="f", size=63, number=3, page=0xFFA0):
    return descriptor(page, 1, (way, size, number))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("f", 64), described("f", 62), described("o", 63), described(number=4), described(page=0xFF00)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
KEEPS = True  # the source marks this mode with "automatic save"
COLORS = [("f", pad(64, [3, 6, 0xBB, 0xAA, 0x2A, 0, 0x0A, 0, 0, 0, 0, 1, 0, 5]), rgb_at(8, 3, [0]))]
frame, part, valid = family(COLORS)
HAND = [("f", pad(64, bytes.fromhex("0306bbaa2a000a00112233010005")))]
assert frame(b"\x11\x22\x33") == HAND
PICTURES = [(b"\x11\x22\x33", HAND)]
CLOSING = frame(soft(LIGHTS))  # no way back in the source


def changed(at, byte):
    return "f", COLORS[0][1][:at] + bytes([byte]) + COLORS[0][1][at + 1:]


NEVER = [*spoiled(COLORS[0][:2]), *(changed(11, mode) for mode in range(256) if mode != 1), *(changed(13, bright) for bright in range(256) if bright != 5),
         *(changed(at, 0xA5) for at in (*range(8), 12, *range(14, 64)))]  # other effects, brightnesses, and everything that the source does not send
