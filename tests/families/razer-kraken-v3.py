"""What a Razer Kraken V3 (HyperSense and X too), Kraken Kitty V2 Pro ("kitty", 4 lights) or Kitty Black Edition V2 (MORE of "kitty") should get, written from OpenRGB (commit a4d6ce27) and not
from the driver: RazerController/RazerKrakenV3Controller/RazerKrakenV3Controller.cpp SetModeDirect lines 93-106, SetDirect 108-129, SetModeWave 145-158;
its .h: report 40, 2 + 13 bytes; RazerControllerDetect.cpp 436, 438-441: interface 3, page C usage 1; RazerDevices.cpp 8476-8641: one light, the
Kitty V2 Pro left ear, right ear, left logo, right logo. The Black Edition V2 (1532:0560, 8418-8473) the other way round: left headset, right headset, then two
in the cat ears (left or right is not said), so its bytes 3-5 are the left headset. The report is the same. The order of the zones is the order of the colors:
RGBController_RazerKrakenV3.cpp 85-136, 145.
Of 1532:0560 the sources disagree: OpenRazer (razerkraken_driver.c 337, 367-399, 773) gives it one color with report 4, as razer-kraken.py has it, and so does what is left
in OpenRGB's RazerKrakenController.cpp 46 and 321. Here it is what OpenRGB's detector chooses.

Left out by this project: SetBrightness (40 02 00 00 FF), which the source sends after each change of the mode (RGBController_RazerKrakenV3.cpp DeviceUpdateMode).
By hand, first light 11 22 33: 40 01 00 0F 08 and ten zeros, then 40 03 00 11 22 33 and nine zeros. Wave: 40 01 00 0F 03 and ten zeros.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

FORMS = {"": ("1532:0549", 1), "kitty": ("1532:0554", 4)}
VARIANTS = ("kitty",)
RELEASE, INTERFACE = "0100", 3
SIZES = ("o", 14, 0x40), ("o", 36, 4), ("i", 32, 5)  # 40 as the source sends it
DESCRIPTOR = descriptor(0x0C, 1, *SIZES)
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 2
ONCE = True  # never repeated


def out(*start):
    return "o", pad(15, start)


DIRECT, CLOSING = [out(0x40, 1, 0, 0x0F, 8)], [out(0x40, 1, 0, 0x0F, 3)]
HAND = [("o", bytes.fromhex("4001000f08") + bytes(10)), ("o", bytes.fromhex("400300112233") + bytes(9))]


def choose(variant=""):
    number, lights = FORMS[variant]
    colors = [(*out(0x40, 3), rgb_at(3, 3, range(lights)))]
    frame, part, valid = family(colors, DIRECT, also=CLOSING)
    first = pad(lights * 3, [0x11, 0x22, 0x33])
    assert frame(first) == HAND
    globals().update(
        ID=number, LIGHTS=lights, COLORS=colors, frame=frame, part=part, valid=valid, PICTURES=[(first, HAND[1:])],
        OTHERS=[*((number, RELEASE, n) for n in (0, 1, 2, 4)), *((some, RELEASE, 3) for some in (
            "1532:0532", "1532:0536", "1532:0538", "1532:0548", "1532:054a", "1532:0553", "1532:0555", "1b1c:0549")), ("1532:0560", RELEASE, 2),
            *((number, RELEASE, 3, {"descriptor": wrong}) for wrong in (
                descriptor(0xFF00, 1, *SIZES), descriptor(0x0C, 2, *SIZES), descriptor(0x0C, 1, ("o", 12, 0x40)), descriptor(0x0C, 1, ("o", 63, 0x40)), descriptor(0x0C, 1, ("f", 14, 0x40)),
                descriptor(0x0C, 1, *SIZES[1:])))],
        NEVER=[*spoiled(colors[0][:2]), *spoiled(DIRECT[0]), *spoiled(CLOSING[0]), *(out(0x40, 1, 0, 0x0F, mode) for mode in (0, 1, 2, 4, 9, 0xFF)), out(0x40, 1, 0, 0, 8),
               out(0x40, 1, 1, 0x0F, 8), out(0x40, 1, 0, 0x0F, 8, 1), out(0x40, 1, 1, 0, 1, 1, 9, 9, 9), out(0x40, 1, 1, 0, 2, 2, 9, 9, 9, 9, 9, 9), out(0x40, 2, 0, 0, 0xFF), out(0x40, 2),
               out(0x40, 2, 0, 0, 0), out(0x40, 3, 1, 9, 9, 9), *[out(0x40, 3, 0, 9, 9, 9, 1)] * (lights == 1), *[out(0x40, 3, 1, *[9] * 12)] * (lights == 4),
               out(0x40, 4, 0, 9, 9, 9), out(0x40), ("o", pad(37, [4, 0x20, 2, 0, 0x30])), ("o", pad(37, [4, 0x20, 0x16, 0x7F])), ("o", pad(37, [4, 0x40, 3, 0x11, 0x89, 9, 9, 9]))],
        MORE=[SimpleNamespace(ID=some, RELEASE=RELEASE, INTERFACE=3, LIGHTS=lights, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)
              for some in (("1532:0533", "1532:0537") if not variant else ("1532:0560",))])
# other modes and zones, breathing with one and two colors, brightness, lights too many, version, serial number and an older Kraken's color


choose()
