"""What an Alienware AW510K ("" here) and AW410K ("aw410k") should get, written from OpenRGB (commit a4d6ce27) and recordings, not from the driver.

 OpenRGB       Controllers/AlienwareKeyboardController. AlienwareAW510KController.cpp: SendInitialize lines 148-181 (then 2 ms), SendfeatureReport 85-118 (10 ms), SendCommit 53-83
               (20 ms), SendDirectOn 224-303 (the number of lights, then four keys in a report, numbered from 1; no rest between them). RGBController_AlienwareAW510K.cpp: the numbers
               of the keys 52-161, the order of the reports DeviceUpdateLEDs 322-373. Its last three bits are the row and the others count the columns from the right.
               The files of the AW410K send the same bytes; it has 18, 10, 08 (mute, volume down, volume up) and no logo, and always gets all lights (RGBController 322-346).
               *Detect.cpp: interface 2, page FF00 usage 1.
 Issue 1208    Alienware_AW510K_ReportDescriptor.pcapng: the three descriptors and release 0037 of a real AW510K, and the questions of the maker's program (feature reports 82-84,
               88-8A). Red_Capture_File.pcapng: the maker's program sends 05 01 51 and then 05 01 00 .. 10 0A 01 02 01 as well, and then one color for all keys (mode 1).
 This project  the picture is always sent whole; the 104 keys in the order of the AW510K for both, then the other lights in the 27th report, and there key number 0 without a color
               in the empty places (OpenRGB appends size % 4 of them, which is wrong for 107); each key where core/layout.py has it; mute and volume above the number pad, whose
               columns their numbers continue (OpenRGB's AW410K has them one column further right); the logo like the space bar; a soft white at the end; nothing at the
               opening, though OpenRGB sends SendCommit there (line 22); 2 ms between the 27 reports, and 5 frames a second. That the AW410K has the same descriptor is made up.

By hand, Esc 11 22 33, the others 0. All are 65 bytes, filled with zeros:
 out 00 0E 01 00 01 AD 80 10 A5 00 0A 00 00 00 00 00 00 00 01; feature 00 05 01 51; out 00 05 01 00 00 00 00 00 00 00 10 0A 01 02 01; feature 00 0E 6A 00 01 (106 lights, or 6B)
 out 00 0E 01 00 01, B0 81 00 A5 00 0A 11 22 33 00 00 00 00 01 00, then the same with 98, 90 and 88 and no color ... out 00 0E 01 00 1B, 18 .., 07 .., 00 .., 00 ..
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import cells, descriptor, family, pad, soft, spoiled

KEYS = {  # the numbers in the order of the source
    "Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau": "B0 98 90 88 80 70 68 60 58 50 48 40 38 30 28 20",
    "` 1 2 3 4 5 6 7 8 9 0 - = Bksp Ins Hm PgU KPNum KP/ KP* KP-": "B1 A1 99 91 89 81 79 71 69 61 59 51 49 39 31 29 21 19 11 09 01",
    "Tab Q W E R T Y U I O P [ ] \\ Del End PgD KP7 KP8 KP9": "B2 A2 9A 92 8A 82 7A 72 6A 62 5A 52 4A 42 32 2A 22 1A 12 0A",
    "Caps A S D F G H J K L ; ' Enter KP4 KP5 KP6 KP+": "B3 A3 9B 93 8B 83 7B 73 6B 63 5B 53 43 1B 13 0B 03",
    "LShift Z X C V B N M , . / RShift ↑ KP1 KP2 KP3": "B4 A4 9C 94 8C 84 7C 74 6C 64 5C 4C 2C 1C 14 0C",
    "LCtrl Win LAlt Space RAlt Fn Menu RCtrl ← ↓ → KP0 KP. KPEnt": "B5 AD A5 85 65 5D 55 4D 35 2D 25 1D 0D 05"}
NUMBERS = [number for row in KEYS.values() for number in bytes.fromhex(row)]
PLACES = cells(name for row in KEYS for name in row.split())
SPACE = 5 * 22 + 7
assert len(NUMBERS) == len(set(NUMBERS)) == len(PLACES) == len(set(PLACES)) == 104
assert all(number & 7 == place // 22 for number, place in zip(NUMBERS, PLACES) if number not in (3, 5))  # KP+ and KPEnt reach over two rows
FORMS = {"": ("04f2:1830", {0x18: 18, 7: SPACE}), "aw410k": ("04f2:1968", {0x18: 18, 0x10: 19, 8: 20})}  # number, the lights beside the 104 keys
VARIANTS = ("aw410k",)
RELEASE, INTERFACE, LIGHTS, VERSION, ANSWERS, OPENING = "0037", 2, 132, 0, [], []
GAP, FPS, MARK, ONCE = 2, 5, 9, True  # GAP and FPS chosen by this project; never repeated
BLIND = True  # OpenRGB reads nothing from it, and its page and size, FF00 usage 1 with 64 bytes, are just those of the stranger
CHANGED = SPACE
DESCRIPTOR = bytes.fromhex("0600ff0901a1010902150026ff007508954081020903150026ff007508954091020904150026ff0075089540b102c0")
KEYBOARD = bytes.fromhex("05010906a101050719e029e71500250175019508810295017508810395037501050819012903910295017505910395067508150026a4000507190029a48100c0")  # interface 1
MEDIA = bytes.fromhex(  # interface 3
    "05010980a10185011981298315002501950375018102950175058101c0050c0901a101850215002501951275010a83010a8a010a92010a940109cd09b709b609b509e209ea09e90a01ff0a02ff0a03ff0a04ff0a05ff0a06"
    "ff0a07ff81029501750e8101c005010902a1010901a1008503050919012903150025017501950381029501750581010501093009311581257f75089502810609381581257f750895018106c0c005010906a10185040507"
    "95017508810395e87501150025010507190029e78100c0")
START, EDIT, SHOW = (("o", pad(65, bytes.fromhex(report))) for report in ("00 0E010001 AD8010A5 00 0A 00000000000000 01", "00010001", "00 0501 00000000000000 10 0A 01 02 01"))
OWN = "f", pad(65, bytes.fromhex("00050151"))


def report(way, *start):
    return way, pad(65, [0, *start])


def after(way, r):
    """How many ms must follow a report."""
    return 10 if way == "f" else 20 if r[1] == 5 else 2


def key(number, r=0, g=0, b=0):
    return bytes([number, 0x81, 0, 0xA5, 0, 0x0A, r, g, b, 0, 0, 0, 0, 1, 0])


def four(n, *keys):
    return "o", bytes([0, 0x0E, 1, 0, n]) + b"".join(keys)


def effect(mode, color=(9, 9, 9), speed=0x19, colors=1, way=0, second=(0, 0, 0)):
    return report("o", 5, 1, mode, *color, *second, speed, 0x0A, 0, 1, colors, way)


def with_byte(good, at, byte):
    return good[0], good[1][:at] + bytes([byte]) + good[1][at + 1:]


def choose(variant=""):
    number, more = FORMS[variant]
    lights = [*zip(NUMBERS, PLACES), *more.items()]
    count = report("f", 0x0E, len(lights), 0, 1)
    places = [*lights, *[(0, None)] * (108 - len(lights))]
    colors = [(*four(n + 1, *(key(some) for some, _ in places[n * 4:n * 4 + 4])),
               {11 + 15 * i + c: place * 3 + c for i, (_, place) in enumerate(places[n * 4:n * 4 + 4]) if place is not None for c in range(3)}) for n in range(27)]
    frame, part, valid = family(colors, [START, OWN, SHOW, count], whole=True)
    esc = bytes(3) + b"\x11\x22\x33" + bytes(LIGHTS * 3 - 6)
    sent = frame(esc)
    assert len(sent) == 31 and sent[:4] == [START, OWN, SHOW, ("f", pad(65, bytes.fromhex("000e6b0001" if variant else "000e6a0001")))]
    assert sent[4] == ("o", bytes.fromhex("000e010001" "b08100a5000a112233000000000100" "988100a5000a000000000000000100" "908100a5000a000000000000000100" "888100a5000a000000000000000100"))
    assert sent[30] == ("o", bytes.fromhex("000e01001b" "188100a5000a000000000000000100" + ("108100a5000a000000000000000100" "088100a5000a000000000000000100" if variant else
                                           "078100a5000a000000000000000100" "008100a5000a000000000000000100") + "008100a5000a000000000000000100"))
    nine = [bytes([9]) * 3] * 4
    good, last = frame(bytes([9]) * LIGHTS * 3)[4], frame(bytes([9]) * LIGHTS * 3)[30]
    first = [key(some, *nine[0]) for some in NUMBERS[:4]]
    other = next(form[0] for name, form in FORMS.items() if name != variant)
    globals().update(
        ID=number, frame=frame, part=part, valid=valid, CLOSING=frame(soft(LIGHTS)), PICTURES=[(esc, sent)],
        OTHERS=[(number, RELEASE, 1, {"descriptor": KEYBOARD}), (number, RELEASE, 3, {"descriptor": MEDIA}), (number, RELEASE, 2, {"descriptor": KEYBOARD}), (number, RELEASE, 2, {"descriptor": MEDIA}),
                *((number, RELEASE, n) for n in (0, 1, 3)), (other, RELEASE, 1), *((some, RELEASE, 2) for some in ("04f2:1829", "04f2:1831", "04f2:1967", "04f2:1969", "413c" + number[4:], "0461" + number[4:])),
                *((number, RELEASE, 2, {"descriptor": wrong}) for wrong in (
                    descriptor(0xFF00, 1, ("i", 64, 0), ("o", 64, 0)), descriptor(0xFF00, 1, ("i", 64, 0), ("f", 64, 0)), descriptor(0xFF00, 1, ("o", 63, 0), ("f", 64, 0)),
                    descriptor(0xFF00, 2, ("i", 64, 0), ("o", 64, 0), ("f", 64, 0)), descriptor(0xFF01, 1, ("i", 64, 0), ("o", 64, 0), ("f", 64, 0))))],
        NEVER=[*(one for some in (START, OWN, SHOW, count, good, last) for one in spoiled(some)),
               EDIT, report("f", 1, 0, 1), *(report("f", 0x0E, n, 0, 1) for n in (0, 1, 4, 104, 105, 213 - len(lights), 108, 255)), report("f", 0x0E, len(lights), 1, 1),
               report("f", 0x0E, len(lights), 0, 0), report("f", 0x0E, len(lights), 0, 1, 1), report("f", 0x0E, len(lights), 0, 2),
               *(effect(mode) for mode in (0, 1, 2, 3, 7, 8, 0x0F, 0x10, 0x11, 0x13)), effect(1, speed=0), effect(1, (255, 0, 0), 0), effect(0, (0, 0, 0), 0), effect(0, (0, 0, 0), 0x10, 2), effect(3, colors=2, second=(8, 8, 8)),
               effect(8, (0, 0, 0), colors=3), *(effect(0x0F, way=way) for way in (1, 2, 3, 4)), *(effect(0x10, (0, 0, 0), colors=3, way=way) for way in (1, 2, 3, 4)),
               *(report(way, *question) for way in "fo" for question in ((0x88,), (0x82, 1), (0x89, 2), (0x89, 5), (0x8A, 2), (0x8A, 4), (0x83, 1, 1), (0x83, 5, 1), (0x84, 0, 1), (0x84, 0, 0x27), (8, 0, 1, 1, 1, 1, 0xFC, 1))),
               *(report("f", 5, *rest) for rest in ((1,), (1, 0x50), (1, 0x52), (0, 0x51), (2, 0x51), (1, 0x51, 1))), report("f"), report("o"),
               *(with_byte(START, at, byte) for at, byte in ((2, 0), (3, 1), (4, 2), (5, 0xAE), (6, 0x81), (7, 0), (8, 0), (9, 1), (10, 0), (11, 9), (18, 0), (20, 9), (64, 1))),
               *(with_byte(SHOW, at, byte) for at, byte in ((2, 0), (3, 1), (4, 9), (10, 0), (11, 0), (12, 0), (13, 1), (14, 2), (15, 1), (64, 1))),
               *(with_byte(good, at, byte) for at, byte in ((2, 0), (3, 1), (4, 0), (4, 2), (4, 27), (4, 28), (4, 255), (5, 0xA8), (5, 0), (20, 0x99), (0x40, 1))),
               *(with_byte(good, 5 + 15 * i + at, byte) for i in range(4) for at, byte in ((1, 0x80), (1, 0), (2, 1), (3, 0), (4, 1), (5, 0), (5, 0x0B), (9, 1), (10, 1), (11, 1), (12, 1), (13, 0), (13, 2), (14, 1))),
               *(with_byte(last, at, byte) for at, byte in ((4, 26), (5, 0x17), (50, 7), (50, 0xB0), (56, 9), (57, 9), (58, 9))), four(1, first[1], first[0], *first[2:]), four(1, *first[:3], key(0)),
               four(1, first[0], key(0), key(0), key(0)), ("o", pad(65, good[1][:20])), four(28, *[key(0)] * 4)])
# to edit; other numbers of lights; OpenRGB's other modes, one color for all, off; the maker's questions; every fixed byte, foreign keys, a color in an empty place


choose()
