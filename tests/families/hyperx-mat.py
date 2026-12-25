"""What a HyperX Pulsefire Mat (HP; 20 lights), Fury Ultra ("fury", 20) or Pulsefire Mat RGB XL ("xl", 2) should get, written from OpenRGB (commit a4d6ce27)
and not from the driver: HyperXMousematController/HyperXMousematController.cpp SendDirect lines 56-124; HyperXMousematControllerDetect.cpp 20-55: 15 + 5
lights or 2, the Pulsefire Mat interface 1, page FF90 usage FF00; the Fury Ultra interface 0 and any page; the XL on Linux interface 0, page C usage 1;
RGBController_HyperXMousemat.cpp: sent again when 50 ms have passed 138-151.

The source always reads 32 colors, and there are 20 or 2 (RGBController: SetupColors): here the others are black.
By hand, first light 11 22 33: 00 04 F2, six zeros, 02; 00 81 11 22 33 and 15 times 81 00 00 00; 00 and 16 times 81 00 00 00; all 65 bytes.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

FORMS = {"": ("03f0:0f8d", 1, (0xFF90, 0xFF00), 20), "fury": ("0951:1705", 0, (0xFF01, 1), 20), "xl": ("0951:1741", 0, (0x0C, 1), 2)}  # FF01 is made up
VARIANTS = ("fury", "xl")
RELEASE, ANSWERS, OPENING, VERSION = "0100", [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 3
HEADER = ("f", pad(65, [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 2]))
DARK = b"\0" + b"\x81\0\0\0" * 16
HAND = [("f", bytes.fromhex("0004f2000000000000 02") + bytes(55)), ("f", bytes.fromhex("0081112233" + "81000000" * 15)), ("f", bytes.fromhex("00" + "81000000" * 16))]


def choose(variant=""):
    number, interface, page, lights = FORMS[variant]
    colors = [("f", DARK, rgb_at(2, 4, range(first, min(first + 16, lights)))) for first in (0, 16)]
    frame, part, valid = family(colors, [HEADER], whole=True)
    lit = pad(lights * 3, [0x11, 0x22, 0x33])
    assert frame(lit) == HAND
    beyond = 2 + 4 * (lights % 16)  # red of the first place without a light, in the last report that has lights
    globals().update(
        ID=number, INTERFACE=interface, LIGHTS=lights, DESCRIPTOR=descriptor(*page, ("i", 64, 0), ("f", 64, 0)), frame=frame, part=part, valid=valid,
        CLOSING=frame(soft(lights)), PICTURES=[(lit, HAND)],  # no way back in the source: a soft white stays
        OTHERS=[*((number, RELEASE, n) for n in (0, 1, 2, 3) if n != interface), *((some, RELEASE, interface) for some in (
            "03f0:0f8c", "03f0:0f8e", "03f0:1705", "03f0:1741", "0951:0f8d", "0951:1704", "0951:1706", "0951:1740", "0951:1742", "1532:" + number[5:])),
            *((number, RELEASE, interface, {"descriptor": wrong}) for wrong in (
                descriptor(*page, ("f", 63, 0)), descriptor(*page, ("f", 65, 0)), descriptor(*page, ("o", 64, 0)), descriptor(*page, ("f", 64, 1)),
                *[descriptor(0xFF91, page[1], ("f", 64, 0)), descriptor(page[0], 2, ("f", 64, 0))] * (variant != "fury")))],
        NEVER=[*spoiled(("f", DARK)), *spoiled(HEADER), *(("f", pad(65, start)) for start in (
            [0, 4, 0xF2], [0, 4, 0xF2, 0, 0, 0, 0, 0, 2], [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 1], [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 3], [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 9], [0, 4, 0xF3, 0, 0, 0, 0, 0, 0, 2],
            [0, 4, 0xF2, 1, 0, 0, 0, 0, 0, 2], [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 2, 1], [0, 4], [0, 0x81, 9, 9, 9], [0, 0x80, 9, 9, 9], [])), ("f", DARK[:61] + bytes(4)), ("f", DARK[:5] + b"\x82" + DARK[6:]),
            ("f", pad(264, [7, 0x16, 1, 0xA0])), ("o", pad(65, [0, 0xDE, 0xFF]))])
    if lights == 2:  # with 20 lights the first color report has 16, so any color may stand here
        NEVER.append(("f", DARK[:beyond] + b"\x09" + DARK[beyond + 1:]))


# no mark, the marks of a mouse and a keyboard, marks between the colors that are missing or wrong, other devices' storing and colors, a light too many


choose()
KEEPS = "unknown"  # no source shows that it is not stored
