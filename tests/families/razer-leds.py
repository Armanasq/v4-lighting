"""What the Razer DeathAdder Chroma ("" here), Naga Epic Chroma ("naga"), Mamba 2012 with its cable ("mamba") and without ("mamba-wireless") and the Tartarus Chroma
("tartarus") should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  Controllers/RazerController/RazerController/RazerController.cpp: SetLEDs lines 207-258 (colors, then what shows them), checksum 604-625, head of a
                   report 631-653, color of a light 1070-1081, effect of a light 1083-1100, which lights 1511-1538 (colors), 1765-1792 (effect 0, their "custom"),
                   1921-1948 (effect 4, the spectrum), sent as a feature report 2095-2101. RazerController.h: the 91 bytes, numbers of the lights.
                   RazerDevices.cpp: transaction 1F at 5745 (DeathAdder), 7775 (Naga), 7851 (Tartarus), 3F at 6621 and 6657 (Mamba).
                   RazerControllerDetect.cpp 377, 392, 393, 403, 423: interface 0, of the Tartarus 2, page 1 usage 2.
 OpenRazer         driver/razercommon.h 33-41: storage 0 is NOSTORE, 1 VARSTORE; wheel 1, logo 4, backlight 5. It sends 3F to the DeathAdder and the Naga too
                   (razermouse_driver.c 5227-5240), with storage 1 and the light switched on first.
 This project      the pace, the picture again after a second for what has no battery, and only the changed colors. No source repeats a picture for these.

By hand, DeathAdder, wheel 11 22 33 and logo 0. Bytes 0, 2 and 6 on: report number 00, transaction 1F, then size, class and command, arguments. Byte 89 is the xor of bytes 3 to 88:
 05 03 01, 00 01 11 22 33: 05^03^01 = 07, ^00^01 = 06, ^11^22^33 = 06, since 11^22 = 33. The logo, 05 03 01, 00 04 00 00 00: 07^04 = 03.
 03 03 02, 00 01 00: 03^03^02 = 02, ^01 = 03. The logo 02^04 = 06. The spectrum: 03^04 = 07 and 06^04 = 02.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

WHEEL, LOGO, BACKLIGHT = 1, 4, 5
FORMS = {"": ("1532:0043", 0, 0x1F, (WHEEL, LOGO), False), "naga": ("1532:003e", 0, 0x1F, (WHEEL, BACKLIGHT), True), "mamba": ("1532:0024", 0, 0x3F, (WHEEL,), True),
         "mamba-wireless": ("1532:0025", 0, 0x3F, (WHEEL,), True), "tartarus": ("1532:0208", 2, 0x1F, (BACKLIGHT,), False)}  # number, interface, transaction, lights, battery
VARIANTS = tuple(name for name in FORMS if name)
HAND = {  # the first light 11 22 33, the others 0: transaction, then from byte 6 on, and byte 89
    "": [("1F", "05 03 01 00 01 11 22 33", 0x06), ("1F", "05 03 01 00 04", 0x03), ("1F", "03 03 02 00 01", 0x03), ("1F", "03 03 02 00 04", 0x06)],
    "naga": [("1F", "05 03 01 00 01 11 22 33", 0x06), ("1F", "05 03 01 00 05", 0x02), ("1F", "03 03 02 00 01", 0x03), ("1F", "03 03 02 00 05", 0x07)],
    "mamba": [("3F", "05 03 01 00 01 11 22 33", 0x06), ("3F", "03 03 02 00 01", 0x03)],
    "tartarus": [("1F", "05 03 01 00 05 11 22 33", 0x02), ("1F", "03 03 02 00 05", 0x07)]}
HAND["mamba-wireless"] = HAND["mamba"]
LAST = {"": [("1F", "03 03 02 00 01 04", 0x07), ("1F", "03 03 02 00 04 04", 0x02)], "naga": [("1F", "03 03 02 00 01 04", 0x07), ("1F", "03 03 02 00 05 04", 0x03)],
        "mamba": [("3F", "03 03 02 00 01 04", 0x07)], "mamba-wireless": [("3F", "03 03 02 00 01 04", 0x07)], "tartarus": [("1F", "03 03 02 00 05 04", 0x03)]}
RELEASE, ANSWERS, OPENING, VERSION = "0200", [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 11  # the first color is at byte 11
SIZE = 90  # and the report number, 0
DESCRIPTOR = descriptor(1, 2, ("f", SIZE, 0))
WRONG = [descriptor(1, 2, ("f", SIZE - 1, 0)), descriptor(1, 2, ("f", SIZE + 1, 0)), descriptor(1, 2, ("o", SIZE, 0)), descriptor(0xFF00, 2, ("f", SIZE, 0)), descriptor(1, 2, ("f", SIZE, 7))]


def by_hand(reports):
    return [("f", pad(89, b"\0\0" + bytes.fromhex(first) + bytes(3) + bytes.fromhex(rest)) + bytes([crc, 0])) for first, rest, crc in reports]


def sealed(report):
    way, r = report
    crc = 0
    for byte in r[3:89]:
        crc ^= byte
    return way, r[:89] + bytes([crc]) + r[90:]


def unsealed(transaction, *rest):
    """A report whose checksum is still 0. rest: size, class, command, arguments."""
    return "f", pad(91, bytes([0, 0, transaction, 0, 0, 0, *rest]))


def out(transaction, *rest):
    return sealed(unsealed(transaction, *rest))


def checked(colors, shows, closing):
    """frame(), part() and valid(), all with the checksum. The reports are given without it."""
    frame, part, valid = family(colors, commit=shows, also=closing)

    def known(way, r):
        r = bytes(r)
        return len(r) == 91 and (way, r) == sealed((way, r)) and valid(way, r[:89] + b"\0" + r[90:])

    return lambda rgb: [*map(sealed, frame(rgb))], lambda light, rgb: [*map(sealed, part(light, rgb))], known


def broken(report):
    """A good report with a wrong size, number, way or checksum, or something in the bytes that the source leaves 0."""
    way, r = report
    crc = r[89]
    with_transaction = crc ^ r[2]
    return [*spoiled(report), *((way, r[:89] + bytes([wrong]) + r[90:]) for wrong in {crc ^ 1, crc ^ 0xFF, with_transaction, (sum(r[3:89]) & 255) ^ (0x80 if sum(r[3:89]) & 255 == crc else 0)}),
            (way, r[:90] + b"\1"), *(sealed((way, r[:at] + bytes([value]) + r[at + 1:])) for at, value in ((1, 1), (1, 2), (2, r[2] ^ 0x20), (2, 0xFF), (2, 0), (3, 1), (4, 1), (5, 1), (6, r[6] + 1), (6, 0), (60, 1), (88, 1)))]


def commands(t):
    """What the sources know for Razer's devices beside the lights: never sent."""
    return [out(t, *rest) for rest in (
        (2, 0, 4, 3, 0), (2, 0, 4, 0, 0), (2, 0, 4, 2, 0), (2, 0, 0x84), (2, 0, 0x81), (0x16, 0, 0x82), (1, 0, 5, 1), (1, 0, 0x44, 1), (7, 4, 5, 0, 3, 0x20, 3, 0x20), (7, 4, 5, 1, 3, 0x20, 3, 0x20),
        *((3, 3, 3, store, light, 9) for store in (0, 1) for light in (0, 1, 4, 5)), *((3, 3, 0, store, light, on) for store in (0, 1) for light in (1, 4, 5, 8, 0x0C) for on in (0, 1)),
        (3, 0x0F, 4, 0, 5, 9), (6, 0x0F, 2, 0, 5, 3), (6, 0x0F, 2, 1, 5, 3), (6, 0x0F, 2, 0, 5, 0), (9, 0x0F, 2, 0, 5, 1, 0, 0, 1, 9, 9, 9), (12, 0x0F, 2, 0, 0, 8),
        (8, 0x0F, 3, 0, 0, 0, 0, 0, 9, 9, 9), (0x32, 3, 0x0C, 0, 0, 9, 9, 9))]
    # device mode (software, driver), version, serial number, polling rate, 0044, DPI; brightness, a light on or off; the extended reports: brightness, spectrum, off, static, custom, colors; linear


def choose(variant=""):
    number, interface, t, lights, battery = FORMS[variant]
    colors = [(*unsealed(t, 5, 3, 1, 0, light), rgb_at(11, 3, [i])) for i, light in enumerate(lights)]
    shows, closing = ([unsealed(t, 3, 3, 2, 0, light, effect) for light in lights] for effect in (0, 4))
    frame, part, valid = checked(colors, shows, closing)
    picture, hand = b"\x11\x22\x33" + bytes(3 * len(lights) - 3), by_hand(HAND[variant])
    assert frame(picture) == hand and [*map(sealed, closing)] == by_hand(LAST[variant])
    good = [*frame(bytes([9]) * 3 * len(lights)), *map(sealed, closing)]
    wrong_lights = [n for n in (0, 1, 2, 3, 4, 5, 7, 8, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x20, 0xFF) if n not in lights]
    others = [form[0] for form in FORMS.values() if form[1] != interface]  # good numbers, but not on this interface
    for name in ("ONCE", "AGAIN"):
        globals().pop(name, None)
    globals().update({"ONCE": True} if battery else {"AGAIN": 1000}, ID=number, INTERFACE=interface, LIGHTS=len(lights), CLOSING=[*map(sealed, closing)], frame=frame, part=part, valid=valid,
        PICTURES=[(picture, hand)],
        OTHERS=[*((number, RELEASE, n) for n in range(4) if n != interface), *((some, RELEASE, interface) for some in (
            *others[:2], "1532:003f", "1532:0026", "1532:0042", "1532:0044", "1532:0209", "1532:0206", "1b1c" + number[4:])),
            *((number, RELEASE, interface, {"descriptor": wrong}) for wrong in WRONG)],
        NEVER=[*(one for report in good for one in broken(report)), *commands(t),
               *(out(t, 5, 3, 1, 1, light, 9, 9, 9) for light in lights), *(out(t, 5, 3, 1, 0, light, 9, 9, 9) for light in wrong_lights),
               *(out(t, 5, 3, 0x81, 0, light) for light in lights), *(out(t, 3, 3, 0x82, 0, light) for light in lights), *(out(t, 5, 3, 1, 0, light, 9, 9, 9, 9) for light in lights),
               *(out(t, 3, 3, 2, 1, light, effect) for light in lights for effect in range(6)), *(out(t, 3, 3, 2, 0, light, effect) for light in wrong_lights for effect in (0, 4)),
               *(out(t, 3, 3, 2, 0, light, effect) for light in lights for effect in (1, 2, 3, 5, 6, 0xFF)), *(out(t, 3, 3, 2, 0, light, 0, 1) for light in lights),
               *(out(t, *rest) for rest in ((1, 3, 0x0A, 4), (1, 3, 0x0A, 0), (2, 3, 0x0A, 5, 0), (2, 3, 0x0A, 5, 1), (2, 3, 0x0A, 1, 1), (4, 3, 0x0A, 6, 9, 9, 9), (8, 3, 0x0A, 3, 3), (7, 3, 0x0B, 0xFF, 0, 0, 0, 9, 9, 9)))])
# stored; a light it doesn't have; asking for color and effect; a fourth color byte; other effects of a light; what devices with a matrix get


choose()
