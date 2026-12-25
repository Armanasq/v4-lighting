"""What a Razer Kraken 7.1 V2, Ultimate ("" here, address 172D) or 7.1 Chroma ("chroma", address 1008) should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  RazerController/RazerKrakenController/RazerKrakenController.cpp: addresses lines 43-63, razer_set_mode_custom 301-328,
                   razer_set_mode_spectrum_cycle 345-358, send 398-401. RazerKrakenController.h: bits of the effect, 5 + 32 bytes. RazerControllerDetect.cpp
                   432, 433, 437: interface 3, page C usage 1. RazerDevices.cpp 8280-8375: one light each.
 OpenRazer         driver/razerkraken_driver.h: 40 writes to RAM, 20 reads from the EEPROM, 1189 is the custom color and 1741 or 15DE the static one.
                   razerkraken_driver.c 354-386: the same two reports for "custom", without the wait of 15 ms for each byte that the other effects get.

By hand, light 11 22 33, V2: 04 40 03 11 89 11 22 33, then 04 40 01 17 2D 01, each up to 37 bytes with zeros. Spectrum: 04 40 01 17 2D 05.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

FORMS = {"": ("1532:0510", 0x17, 0x2D, 0x17, 0x41), "chroma": ("1532:0504", 0x10, 0x08, 0x15, 0xDE)}  # number, address of the effect, of the static color
VARIANTS = ("chroma",)
RELEASE, INTERFACE, LIGHTS = "0100", 3, 1
SIZES = ("o", 36, 4), ("i", 32, 5)  # the answer is as long as razer_raw_event expects it
DESCRIPTOR = descriptor(0x0C, 1, *SIZES)
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 3
ONCE = True  # never repeated
LIGHT = bytes([0x11, 0x22, 0x33])


def out(*start):
    return "o", pad(37, start)


def choose(variant=""):
    number, *effect = FORMS[variant]
    effect, static = effect[:2], effect[2:]
    colors, shows, closing = [(*out(4, 0x40, 3, 0x11, 0x89), rgb_at(5, 3, [0]))], [out(4, 0x40, 1, *effect, 1)], [out(4, 0x40, 1, *effect, 5)]
    frame, part, valid = family(colors, commit=shows, also=closing)
    hand = [("o", pad(37, bytes.fromhex("0440031189112233"))), ("o", pad(37, bytes.fromhex("04400117 2d01" if not variant else "04400110 0801")))]
    assert frame(LIGHT) == hand
    other = next(form[1:3] for name, form in FORMS.items() if name != variant)
    globals().update(
        ID=number, COLORS=colors, CLOSING=closing, frame=frame, part=part, valid=valid, PICTURES=[(LIGHT, hand)],
        OTHERS=[*((number, RELEASE, n) for n in (0, 1, 2, 4)), *((some, RELEASE, 3) for some in (
            "1532:0501", "1532:0505", "1532:0506", "1532:050f", "1532:0511", "1532:0520", "1532:0528", "1532:0560", "1b1c:0510")),
            *((number, RELEASE, 3, {"descriptor": wrong}) for wrong in (
                descriptor(0xFF00, 1, *SIZES), descriptor(0x0C, 2, *SIZES), descriptor(0x0C, 1, ("o", 35, 4)), descriptor(0x0C, 1, ("o", 63, 4)), descriptor(0x0C, 1, ("f", 36, 4))))],
        NEVER=[*spoiled(colors[0][:2]), *spoiled(shows[0]), *spoiled(closing[0]), *(out(4, 0x40, 1, *effect, bits) for bits in (0, 2, 3, 4, 8, 0x0B, 0x19, 0x29, 0x3F, 0xFF)),
               out(4, 0x40, 1, *effect, 1, 1), out(4, 0x40, 1, *other, 1), out(4, 0x40, 1, *other, 5), out(4, 0x40, 3, *static, 9, 9, 9), out(4, 0x40, 3, 0x17, 0x45, 9, 9, 9),
               out(4, 0x40, 4, 0x11, 0x89, 9, 9, 9, 9), out(4, 0x40, 3, 0x11, 0x89, 9, 9, 9, 9), out(4, 0x40, 3, 0x11, 0x8A, 9, 9, 9), out(4, 0x40, 1, 0x11, 0x8C, 0),
               out(4, 0x20, 2, 0, 0x30), out(4, 0x20, 0x16, 0x7F, 0), out(4, 0, 1, *effect), out(4, 0, 4, 0x11, 0x89), out(4, 0x20, 3, 0x11, 0x89, 9, 9, 9)],
        MORE=[SimpleNamespace(ID="1532:0527", RELEASE=RELEASE, INTERFACE=3, LIGHTS=1, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[], CLOSING=closing, frame=frame)] * (not variant))
# off, breathing and the like, the effect address of the sister, the static and breathing colors, a color with intensity, version, serial number and reading


choose()
