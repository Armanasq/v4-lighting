"""What a Creative Sound BlasterX G6 should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  Controllers/CreativeController/CreativeSoundBlasterXG6Controller/CreativeSoundBlasterXG6Controller.cpp SetLedColor lines 34-100: light on, mode, color; blue, green
                   and red at bytes 0A, 0B, 0C (92-94) behind the brightness FF. Its Detect.cpp 23, 46: 041e:3256, interface 4, neither page nor usage.
 soundblaster-x-g6-cli f0faf3a  doc/usb-spec.md "Lighting" 511-524: the same three reports for red, yellow (ff 00 ff ff) and white, so blue is first; and 5A 3A 02 06 00 for off.
                   payloads/raw/g6-lighting.pcapng, the maker's program: SET_REPORT 0200 (output, no number) to interface 4, release 2014, 64 bytes, all three for red, three times.
 Not in a source   the REPORT DESCRIPTOR. It is made up here: page FF00 usage 1 with an output report of 64 bytes without a number, as the recording has it.
 This project      one time and not three; a soft
                   white at the end instead of off; the pace (the maker's program waits about 0.7 ms). OpenRGB writes 64 bytes with the 0 in front, so 63: the recording has 64.

By hand, red FF 00 00. The recording: 5A 3A 02 06 01; 5A 3A 06 04 00 03 01 00 01; 5A 3A 09 0A 00 03 01 01 FF 00 00 FF, each filled with zeros to 64. For hidraw a 0 in front: 65.
11 22 33 is then 5A 3A 09 0A 00 03 01 01 FF 33 22 11. The byte behind 5A 3A counts the bytes that follow, 2, 6 and 9, so nothing is missing behind red.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "041e:3256", "2014", 4, 1
DESCRIPTOR = descriptor(0xFF00, 1, ("o", 64, 0))
OTHERS = [*((ID, RELEASE, n) for n in (0, 1, 2, 3, 5)), *((number, RELEASE, 4) for number in ("041e:3255", "041e:3257", "041e:3247", "041e:324d", "1532:3256")),
          *((ID, RELEASE, 4, {"descriptor": descriptor(0xFF00, 1, wrong)}) for wrong in (("o", 63, 0), ("o", 65, 0), ("o", 64, 1), ("f", 64, 0), ("i", 64, 0)))]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 10
ONCE = True  # never repeated
KEEPS = "unknown"  # no source shows that it is not stored
BLIND = True  # neither source reads anything from its interface 4 or tells its page, and 64 bytes is the size of the stranger too


def out(*start):
    return "o", pad(65, [0, *start])


def color(r, g, b, bright=0xFF, head=(0x5A, 0x3A, 9, 0x0A, 0, 3, 1, 1)):
    return out(*head, bright, b, g, r)


ON, MODE = out(0x5A, 0x3A, 2, 6, 1), out(0x5A, 0x3A, 6, 4, 0, 3, 1, 0, 1)
COLORS = [(*color(0, 0, 0), {10: 2, 11: 1, 12: 0})]
frame, part, valid = family(COLORS, first=[ON, MODE], whole=True)
CLOSING = frame(soft(LIGHTS))
RED = [("o", bytes.fromhex("00" + line).ljust(65, b"\0")) for line in ("5a3a020601", "5a3a06040003010001", "5a3a090a00030101ff0000ff")]
MIXED = [("o", bytes.fromhex("005a3a090a00030101ff332211") + bytes(52))]
assert frame(b"\xff\0\0") == RED and part(0, b"\x11\x22\x33") == RED[:2] + MIXED
PICTURES = [(b"\xff\0\0", RED), (b"\x11\x22\x33", RED[:2] + MIXED), (b"\xff\xff\0", RED[:2] + [("o", bytes.fromhex("005a3a090a00030101ff00ffff") + bytes(52))])]  # the third is the document's yellow
NEVER = [*(one for report in (ON, MODE, color(9, 9, 9)) for one in spoiled(report)), *(("o", report[1:]) for _, report in (ON, MODE, color(9, 9, 9))), *(("o", report[1:] + b"\0") for _, report in (ON, MODE, color(9, 9, 9))),
         out(), out(0x5A), out(0x5A, 0x3A), *(out(0x5A, 0x3A, 2, 6, value) for value in (0, 2, 3, 0xFF)), out(0x5A, 0x3A, 2, 6, 1, 1), out(0x5A, 0x3A, 2, 5, 1), out(0x5A, 0x3A, 2, 7, 1), out(0x5A, 0x3A, 3, 6, 1),
         *(out(0x5A, 0x3A, 6, 4, *rest) for rest in ((1, 3, 1, 0, 1), (0, 2, 1, 0, 1), (0, 4, 1, 0, 1), (0, 3, 0, 0, 1), (0, 3, 2, 0, 1), (0, 3, 1, 1, 1), (0, 3, 1, 0, 0), (0, 3, 1, 0, 2), (0, 3, 1, 0, 1, 1))),
         *(color(9, 9, 9, bright) for bright in (0, 1, 0x7F, 0xFE)),
         *(color(9, 9, 9, head=head) for head in ((0x5B, 0x3A, 9, 0x0A, 0, 3, 1, 1), (0x5A, 0x3B, 9, 0x0A, 0, 3, 1, 1), (0x5A, 0x3A, 8, 0x0A, 0, 3, 1, 1), (0x5A, 0x3A, 0x0D, 0x0A, 0, 3, 1, 2), (0x5A, 0x3A, 9, 0x0B, 0, 3, 1, 1),
                                                 (0x5A, 0x3A, 9, 0x0A, 1, 3, 1, 1), (0x5A, 0x3A, 9, 0x0A, 0, 2, 1, 1), (0x5A, 0x3A, 9, 0x0A, 0, 3, 0, 1), (0x5A, 0x3A, 9, 0x0A, 0, 3, 1, 0), (0x5A, 0x3A, 9, 0x0A, 0, 3, 1, 2))),
         out(0x5A, 0x3A, 9, 0x0A, 0, 3, 1, 1, 0xFF, 9, 9, 9, 9), ("o", color(9, 9, 9)[1][:64] + b"\1"), ("o", color(9, 9, 9)[1][:64]),
         out(0x5A, 0x12, 7, 1, 0x95, 0, 0, 0, 0x80, 0x3F), out(0x5A, 0x12, 7, 1, 0x96, 0x18), out(0x5A, 0x11, 3, 1, 0x95, 0), out(0x5A, 0x11, 3, 1, 0x96, 0x17), out(0x5A, 0x26, 5, 7, 1, 0, 1),
         out(0x5A, 0x2C, 5, 0, 4), out(0x5A, 0x2C, 1, 1), out(0x5A, 0x39, 1, 1), out(0x5A, 0x39, 3, 0, 5, 1), out(0x5A, 0x3C, 4, 0, 0, 2), out(0x5A, 0x3C, 2, 1), out(0x5A, 0x6C, 1, 1), out(0x5A, 0x6C, 3, 0, 1)]
# light off; other modes, zones, counts and brightness; the sound: switches, sliders, reading back, output, filter, decoder, mixer
