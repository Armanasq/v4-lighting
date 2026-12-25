"""What a HyperX QuadCast 2 S should get, written from OpenRGB (commit a4d6ce27) and not from the driver: HyperXMicrophoneV2Controller/
HyperXMicrophoneV2Controller.cpp WaitForResponse lines 113-150 (the answer to a report has its first two bytes at 14 and 15), SendColorPackets 152-180, SendDirect
182-213, SaveColors 215-271; its .h: 64 bytes, 20 lights in a report, 108 in all; HyperXMicrophoneV2ControllerDetect.cpp 41: interface 1, page FF13 usage FF00;
RGBController_HyperXMicrophoneV2.cpp led_mapping 67-79 (9 x 12: columns 0-5 the front, 6-11 the rear), sent again after a second 127-137.

The source calls the first byte a report number, but sends 40 and 42 as well: a device without numbers would get the same 64 bytes, so MORE has one.
By hand, first light (front, top left) 11 22 33, which is number 26: 44 01 06; 44 02 00; 44 02 01 00, 18 zeros, 11 22 33; 44 02 02 to 44 02 05; all 64 bytes with zeros.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "03f0:02b5", "0100", 1, 108
SIZES = ("o", 63, 0x44), ("i", 63, 0x44)
DESCRIPTOR = descriptor(0xFF13, 0xFF00, *SIZES)
OTHERS = [*((ID, RELEASE, n) for n in (0, 2, 3)), *((number, RELEASE, 1) for number in ("03f0:02b4", "03f0:02b6", "03f0:0f8b", "03f0:0e8c", "0951:171f", "0951:02b5")),
          *((ID, RELEASE, 1, {"descriptor": wrong}) for wrong in (
              descriptor(0xFF90, 0xFF00, *SIZES), descriptor(0xFF13, 1, *SIZES), descriptor(0xFF13, 0xFF00, ("o", 62, 0x44)), descriptor(0xFF13, 0xFF00, ("o", 64, 0x44)),
              descriptor(0xFF13, 0xFF00, ("o", 63, 0)), descriptor(0xFF13, 0xFF00, ("f", 63, 0x44)), descriptor(0xFF13, 0xFF00, ("o", 63, 0x42))))]
ASKS = False  # each report is answered, but opening asks nothing. The source waits up to 2 s for each and goes on without it
OPENING, VERSION = [], 0
GAP, FPS = 2, 20  # chosen by this project
NUMBERS = [
    26, 27, 44, 45, 62, 63, 80, 81, 98, 99, 8, 9,
    25, 28, 43, 46, 61, 64, 79, 82, 97, 100, 7, 10,
    24, 29, 42, 47, 60, 65, 78, 83, 96, 101, 6, 11,
    23, 30, 41, 48, 59, 66, 77, 84, 95, 102, 5, 12,
    22, 31, 40, 49, 58, 67, 76, 85, 94, 103, 4, 13,
    21, 32, 39, 50, 57, 68, 75, 86, 93, 104, 3, 14,
    20, 33, 38, 51, 56, 69, 74, 87, 92, 105, 2, 15,
    19, 34, 37, 52, 55, 70, 73, 88, 91, 106, 1, 16,
    18, 35, 36, 53, 54, 71, 72, 89, 90, 107, 0, 17]
assert sorted(NUMBERS) == list(range(108))
SHOWN = [NUMBERS.index(number) for number in range(108)]  # the place in the picture of each light


def out(*start):
    return "o", pad(64, start)


HEADER = out(0x44, 1, 6)
COLORS = [(*out(0x44, 2, n), rgb_at(4, 3, SHOWN[n * 20:n * 20 + 20])) for n in range(6)]
frame, part, valid = family(COLORS, [HEADER], whole=True)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: a soft white stays
ANSWERS = [f"o 44{command:02x} {(b'D' + bytes(range(1, 14)) + bytes([0x44, command])).ljust(64, bytes(1)).hex()}" for command in (1, 2)]  # made up but for bytes 14 and 15
FIRST = pad(LIGHTS * 3, [0x11, 0x22, 0x33])
HAND = [("o", bytes.fromhex(start) + bytes(64 - len(start) // 2)) for start in ("440106", "440200", "44020100" + "00" * 18 + "112233", "440202", "440203", "440204", "440205")]
assert frame(FIRST) == HAND
PICTURES = [(FIRST, HAND)]
MORE = [SimpleNamespace(ID=ID, RELEASE=RELEASE, INTERFACE=1, LIGHTS=LIGHTS, DESCRIPTOR=descriptor(0xFF13, 0xFF00, ("o", 64, 0), ("i", 64, 0)), ANSWERS=ANSWERS, OPENING=[], CLOSING=CLOSING, frame=frame)]
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(COLORS[5][:2]), *spoiled(HEADER), out(0x44, 3, 1, 6), *(out(0x44, 4, n) for n in range(6)), *(out(0x44, 4, n, 0, 9, 9, 9) for n in range(6)),
         out(0x42, 2, 0, 0, 0, 0xE8, 3), out(0x40, 1, 0, 0, 0xFF), out(0x44, 1), out(0x44, 1, 5), out(0x44, 1, 7), out(0x44, 1, 6, 1), out(0x44, 1, 6, *bytes(60), 1), out(0x44), out(0x44, 5),
         out(0x44, 2, 6), out(0x44, 2, 0, 1, 9, 9, 9), out(0x44, 2, 5, 0, *[9] * 25), out(0x44, 2, 5, *bytes(60), 9), ("o", b"\0" + COLORS[0][1]), out(4, 0xF2), out(0x81, 9, 9, 9)]
# all of storing: its start, colors, the time of a picture and the end; other numbers of reports, a seventh, a 109th light, an older microphone's reports
