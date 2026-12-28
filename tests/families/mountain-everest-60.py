"""What a Mountain Everest 60 keyboard should get, written from OpenRGB (commit a4d6ce27) MountainKeyboardController: Mountain60KeyboardController.cpp
SelectMode, SendDirect and the three it calls, UpdateData; its header; RGBController_Mountain60Keyboard.cpp (the numbers of the lights, their order, full
brightness 4, the thread that sends 08 every 500 ms) and MountainKeyboardControllerDetect.cpp lines 22 to 31, and not from the driver.

Feature reports of 64 bytes without a number, each begins with a command and 46 23 EA, and one is read after each:
    16 .. 01 00 00 00 07         choose the picture that the computer sends
    34 .. brightness C0          a picture follows
    35 .. 0E 00 00 00 colors     14 lights: number, red, green, blue. The last one has 0A and is filled with FF
    36 ..                        it is complete
    08 ..                        "need to send a specific packet frequently so that leds get updated"

Not sent on purpose: 03, "reset", which it sends when it opens the keyboard, 17, an effect, and 1A, which stores. When it chooses the picture OpenRGB sends the last two as well, as it compares the
wrong constant (color_mode != MODE_FLAG_HAS_PER_LED_COLOR). An owner's colors changed only after 03 (OpenRGB issue 5469), so it may stay as it is.

Chosen by this project: 08 follows each picture, and the picture is sent again every half second. What the answers say is made up."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, soft, spoiled

X = -1  # no light
# A light bar all around, and the number pad that can be put beside it, with one of its own
KEYS = [
    [169, 126, 127, 128, 129, 130, 131, 132, 133, 134, 135, 136, 137, 138, 139, 140, 141, 191, 170, 171, 172, 173, 174],
    [168, 0, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, X, 142, 190, 38, 39, 40, 41, 175],
    [167, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, X, 143, 189, 59, 60, 61, 62, 176],
    [166, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, X, 76, X, 144, 188, 80, 81, 82, X, 177],
    [165, 84, X, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 97, 99, 56, 145, 187, 101, 102, 103, X, 178],
    [164, 105, 106, 107, X, X, X, 110, X, X, X, 113, 115, 119, 120, 121, 146, 186, 122, X, 124, 125, 179],
    [163, 162, 161, 160, 159, 158, 157, 156, 155, 154, 153, 152, 151, 150, 149, 148, 147, 185, 184, 183, 182, 181, 180]]
NUMBERS = [number for row in KEYS for number in row if number != X]
ID, RELEASE, INTERFACE, LIGHTS, VERSION = "3282:0005", "0100", 2, 7 * 23, 0
OTHERS = [*(("3282:0005", "0100", i) for i in (0, 1, 3)), ("3282:0001", "0100", 2), ("3282:0001", "0100", 3), ("3282:0007", "0100", 2), ("1532:0005", "0100", 2)]
GAP, FPS, MARK, AGAIN = 2, 5, 9, 500


def described(way="f", size=64, page=0xFFFF):
    return descriptor(page, 1, (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o"), described(size=63), described(size=65), described(page=0xFF00)]


def report(command, *data, fill=0):
    return "f", bytes([0, command, 0x46, 0x23, 0xEA, *data]).ljust(65, bytes([fill]))


def heard(reports):
    return [one for each in reports for one in (each, ("a", bytes(65)))]


ANSWERS = [f"f 00 {bytes([0, *range(1, 65)]).hex()}"]
OPENING = heard([report(0x16, 1, 0, 0, 0, 7)])


def frame(rgb):
    lights = [byte for place, number in enumerate(number for row in KEYS for number in row) if number != X for byte in (number, *rgb[place * 3:place * 3 + 3])]
    parts = [lights[i:i + 56] for i in range(0, len(lights), 56)]
    return heard([report(0x34, 100, 0xC0), *(report(0x35, 0x0E if len(one) == 56 else 0x0A, 0, 0, 0, *one, fill=0xFF) for one in parts), report(0x36), report(0x08)])


def part(light, rgb):
    return frame(rgb)


def valid(way, r):
    r = bytes(r)
    dark = frame(bytes(LIGHTS * 3))
    if (way, r) in OPENING + dark[:2] + dark[-4:]:
        return True
    return any(way == "f" and len(r) == 65 and r[:9] == one[:9] and all(r[i] == one[i] for i in range(9, 65) if (i - 9) % 4 == 0 or one[5] == 0x0A and i >= 9 + 28)
               for _, one in dark[2:-4:2])


CLOSING = frame(soft(LIGHTS))  # nothing in the source says which effect it showed before
MORE = [SimpleNamespace(ID="3282:0006", RELEASE="0100", INTERFACE=2, LIGHTS=LIGHTS, DESCRIPTOR=DESCRIPTOR, VERSION=0, ANSWERS=ANSWERS, OPENING=OPENING, CLOSING=CLOSING, frame=frame)]
GOOD = [one for one in OPENING + frame(bytes(range(1, 200)) * 3) if one[0] == "f"]
NEVER = [*(report(command) for command in range(256) if command not in (8, 0x36)), *(report(command, 7) for command in range(256)), *(report(0x16, 1, 0, 0, 0, mode) for mode in range(256) if mode != 7),
         *(report(0x34, bright, 0xC0) for bright in range(256) if bright != 100), report(0x17, 1, 0, 0x32, 100, 0, 0, 0, 255, 0, 0), report(0x35, 0x0E, 0, 0, 0, fill=0xFF), report(0x35, 0x0A, 0, 0, 0, fill=0xFF),
         *(wrong for one in (GOOD[0], GOOD[1], GOOD[-2], GOOD[-1]) for wrong in spoiled(one)), *(("f", GOOD[2][1][:at] + b"\xf0" + GOOD[2][1][at + 1:]) for at in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 61)),
         ("o", GOOD[2][1]), ("f", GOOD[2][1] + b"\0"), ("f", GOOD[2][1][:64]), ("o", bytes(65)), ("a", b"\1" + bytes(64)), ("a", bytes(64))]
