"""What an LG 27GN950-B monitor should get, written from OpenRGB (commit a4d6ce27) LGMonitorController: LGMonitorController.cpp lines 51-108, 157-174, 195-213
and 239-249, its header lines 17-45, RGBController_LGMonitor.cpp lines 146-157, LGMonitorControllerDetect.cpp line 45, and not from the driver.

The source sends the colors again when 500 ms have passed without a change. So the monitor falls back by itself, and closing sends nothing."""
import sys
from functools import reduce
from operator import xor
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "043e:9a8a", "0100", 1, 48
OTHERS = [("043e:9a8a", "0100", 0), ("043e:9a8a", "0100", 2), ("043e:9a57", "0100", 1), ("043e:9a8b", "0100", 1), ("1532:9a8a", "0100", 1)]  # 9a57 is untested in the source


def described(way="o", size=64):
    return descriptor(0xFF01, 1, (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 65), described("o", 63), described("f", 64)]
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0
GAP, FPS = 1, 20  # chosen by this project


def command(*data, reports=1, wrong=0):
    """S, C, the data, all of these xor each other, E, D; as many reports of 64 bytes as it takes, each with the number 0."""
    data = bytes([*b"SC", *data])
    data = (data + bytes([reduce(xor, data) ^ wrong]) + b"ED").ljust(64 * reports, b"\0")
    return [("o", b"\0" + data[i:i + 64]) for i in range(0, len(data), 64)]


ON, DIRECT = command(0xCF, 2, 2, 1, 0), command(0xCA, 2, 2, 3, 8)


def part(light, rgb):
    return command(0xC1, 2, 0x91, 0, *rgb, reports=3)


def frame(rgb):
    return [*ON, *DIRECT, *part(0, rgb)]


def valid(way, r):
    """The second and third report are nothing but colors, so any may go out that does not begin like a command, "SC". (A light 20 with exactly
    green 53 and blue 43 makes a second report that does.)"""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    return r[1:3] != b"SC" or (way, r) in ON + DIRECT or r[3:7] == b"\xC1\2\x91\0"


NEVER = [
    *(r for good in (ON[0], DIRECT[0], part(0, bytes(range(144)))[0]) for r in spoiled(good)),
    *command(0xCF, 2, 2, 2, 0), *(r for bright in (1, 6, 12, 255) for r in command(0xCF, 2, 2, 1, bright)),        # off, brightness
    *(r for mode in (0, 1, 2, 3, 4, 5, 6, 7, 9) for r in command(0xCA, 2, 2, 3, mode)),                            # its own effects, which it stores by itself
    *(r for slot in (1, 2, 3, 4) for r in command(0xCD, 2, 4, slot, 9, 8, 7)),                                     # the stored colors
    *command(0xCF, 2, 2, 1, 0, wrong=1), *command(0xCA, 2, 2, 3, 8, wrong=1), *command(0xCE, 2, 2, 1, 0), *command(0xC1, 2, 0x92, 0, *bytes(54)),
    *command(0xC1, 1, 0x91, 0), *command(0xC1, 2, 0x91, 1)]
# Light 20 (from 1) with green 53 and blue 43 would begin the second report like a command, and light 41 with blue 53 and light 42 with red 43 the third.
# Not from the source, which sends that: the driver takes one step off the second of the two. Added by who wrote the driver.
ODD, EVEN = bytearray(144), bytearray(144)
ODD[58:60] = EVEN[58:60] = ODD[122:124] = EVEN[122:124] = b"SC"
EVEN[59] = EVEN[123] = 0x42
PICTURES = [(bytes(ODD), part(0, EVEN))]
