"""What the light behind an Edifier Halo PixelBar should get, written from OpenRGB (commit a4d6ce27) EdifierHaloController: EdifierHaloController.cpp lines
83-120 and 168-204, RGBController_EdifierHaloPixelbarAmbient.cpp lines 65-73 and 141-160, EdifierHaloControllerDetect.cpp line 56, and not from the driver.

The static mode sets no speed, so it is 0, and SetAmbientLight makes that 1. Brightness 3 of 3 is sent as 3C."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "2d99:a106", "0100", 4, 1
OTHERS = [*(("2d99:a106", "0100", i) for i in (0, 3, 5)), ("2d99:a107", "0100", 4), ("2d99:a105", "0100", 4), ("1532:a106", "0100", 4)]


def described(way="o", size=63):
    return descriptor(0xFF14, 1, (way, size, 0x2E))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 64), described("o", 62), described("f", 63)]
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
MARK = 7  # both reports of a frame begin alike, the seventh byte tells them apart
KEEPS = True  # the source marks this mode with "automatic save" (RGBController_EdifierHaloPixelbarAmbient.cpp line 68)


def message(command, *data, wrong=0):
    """AA EC, a command, how many bytes follow (two bytes), these, and then the sum of all since AA."""
    data = [0xAA, 0xEC, command, 0, len(data), *data]
    return "o", pad(64, [0x2E, *data, sum(data) + wrong & 255])


POWER = message(0x6B, 0, 0, 0, 0, 1, 0xFF, 0xFF)


def light(r, g, b, effect=3, brightness=0x3C, speed=1, **wrong):
    return message(0x6B, 0x13, effect, r, g, b, brightness, speed, **wrong)


def frame(rgb):
    return [POWER, light(*rgb)]


def part(_, rgb):
    return frame(rgb)


def valid(way, r):
    return (way, r) == POWER or len(r) == 64 and (way, r) == light(*r[8:11])


CLOSING = frame(soft(LIGHTS))
NEVER = [
    *spoiled(POWER), *spoiled(light(9, 8, 7)), light(9, 8, 7, wrong=1), message(0x6B, 0, 0, 0, 0, 1, 0xFF, 0xFF, wrong=1), message(0x6B, 0, 0, 0, 0, 0, 0xFF, 0xFF),  # off
    *(light(9, 8, 7, effect=effect) for effect in (0, 1, 2, 4, 5, 6, 7)), *(light(9, 8, 7, brightness=bright) for bright in (0, 0x14, 0x28, 0x3D, 0xFF)),
    *(light(9, 8, 7, speed=speed) for speed in (0, 2, 10, 11)), message(0x6B, 0x13, 3, 9, 8, 7, 0x3C), message(0x6B, 0x13, 3, 9, 8, 7, 0x3C, 1, 0),
    message(0xEF, 3, 9, 8, 7), message(0xEF, 2, 9, 8, 7, 0, 1, 1, 0xFF, 0xFF), message(0xEF, 1, 9, 8, 7, 0, 1, 1, 1, 0xFF), message(0x6B), message(0x6C, 0x13, 3, 9, 8, 7, 0x3C, 1)]  # the screen
