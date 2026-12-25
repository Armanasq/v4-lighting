"""What a Turtle Beach Command Series KP7 should get, written from OpenRGB (commit a4d6ce27) and not from the driver. All in TurtleBeachKP7Controller:
TurtleBeachKP7Controller.cpp EnterDirectMode lines 86-109, SendFrame 133-187, sent again every 50 ms 189-210; its .h: interface 4 (32), EF and the page, 62 and 37
bytes of colors 34-49, "reverts to its onboard hue shift effect if it stops hearing from the host" 59-64; TurtleBeachKP7ControllerDetect.cpp 33: any page;
RGBController_TurtleBeachKP7.cpp led_order 37-48, matrix_map 65-74, one after the other 219-237.

The picture is chosen by this project: row 0 the three indicators, rows 1-7 the source's matrix, row 8 the two lights at the wrist.
By hand, first light (Num Lock indicator) 11 22 33, which is number 28, so byte 84 of the colors and 22 of the second page: 0E 00 01 00 00; EF 00; EF 01, 22 zeros,
11 22 33; the last two 64 bytes with zeros. Number 20 lies on both pages: red and green at 62 and 63 of the first, blue at 2 of the second.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "10f5:503a", "0100", 4, 45
SIZES = ("i", 63, 0xEF), ("o", 63, 0xEF), ("f", 4, 0x0E), ("f", 63, 0x11)
PAGE = 0xFF00, 1  # made up
DESCRIPTOR = descriptor(*PAGE, *SIZES)
OTHERS = [*((ID, RELEASE, n) for n in (0, 1, 2, 3, 5)), *((number, RELEASE, 4) for number in ("10f5:5039", "10f5:503b", "10f5:503e", "1e7d:503a", "1532:503a")),
          *((ID, RELEASE, 4, {"descriptor": descriptor(*PAGE, *wrong)}) for wrong in (
              (("o", 62, 0xEF), SIZES[2]), (("o", 64, 0xEF), SIZES[2]), (SIZES[1], ("f", 5, 0x0E)), (SIZES[1], ("f", 3, 0x0E)), SIZES[1:2], SIZES[2:3], (("f", 63, 0xEF), SIZES[2]), (SIZES[1], ("o", 4, 0x0E))))]
ANSWERS, OPENING, VERSION = [], [("f", bytes([0x0E, 0, 1, 0, 0]))], 0
GAP, FPS = 2, 20  # chosen by this project
AGAIN = 50  # ms, the source's
MARK = 2
_ = None
NUMBERS = [  # of the device, for each place of the picture
    28, 29, 30, _, _,
    21, 0, 7, 14, _,
    8, 22, 15, 1, 11,
    23, 2, 9, 4, 18,
    10, 24, 16, 25, 5,
    17, 3, 13, 12, 19,
    27, _, 6, 20, _,
    _, _, _, 26, _,
    31, 32, _, _, _]
PLACES = {number: place for place, number in enumerate(NUMBERS) if number is not None}
assert sorted(PLACES) == list(range(33))
BYTES = {number * 3 + c: place * 3 + c for number, place in PLACES.items() for c in range(3)}
DIRECT = ("f", bytes([0x0E, 0, 1, 0, 0]))
COLORS = [("o", pad(64, [0xEF, 0]), {2 + at: i for at, i in BYTES.items() if at < 62}), ("o", pad(64, [0xEF, 1]), {2 + at - 62: i for at, i in BYTES.items() if at >= 62})]
frame, _part, valid = family(COLORS, [], also=OPENING)
CLOSING = []  # it goes back by itself


def part(light, rgb):
    """The source always sends both pages."""
    return frame(rgb)


assert OPENING == [("f", bytes.fromhex("0e00010000"))]
HAND = [("o", b"\xef\0" + bytes(62)), ("o", b"\xef\1" + bytes(22) + b"\x11\x22\x33" + bytes(37))]
LIT, UPPER = pad(135, [0x11, 0x22, 0x33]), bytes(33 * 3) + b"\x11\x22\x33" + bytes(11 * 3)  # UPPER: the lower Enter, number 20
assert frame(LIT) == HAND and NUMBERS[33] == 20
PICTURES = [(LIT, HAND), (UPPER, [("o", b"\xef\0" + bytes(60) + b"\x11\x22"), ("o", b"\xef\1\x33" + bytes(61))])]
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(COLORS[1][:2]), *spoiled(DIRECT), *(("f", bytes(start)) for start in ([0x0E, 0, 0, 0, 0], [0x0E, 0, 2, 0, 0], [0x0E, 1, 1, 0, 0], [0x0E, 0, 1, 1, 0], [0x0E, 0, 1, 0, 1])),
         *(("o", pad(64, start)) for start in ([0xEF, 2], [0xEF, 0xFF], [0xEF, 2, 9, 9, 9], [0xEF, 1, *bytes(37), 9])), ("o", pad(64, [0xEF, 1])[:39]), ("f", pad(64, [0x11])), ("f", pad(64, [0x11, 1, 1])),
         ("f", bytes([0x0E, 6, 1, 1, 0, 255]))]
# direct mode off and other switches, a third page, a 34th light, a page without its zeros, macros and profiles, a Roccat's switch
