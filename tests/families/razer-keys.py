"""What the Razer Blade laptops with 6 x 16 lights ("" here), 17 ("17") and 19 columns ("19"), the BlackWidow Essential ("essential") and the Cynosa Chroma Pro
("cynosa") should get, written from the sources and not from the driver. razer_check.py (part "keys") compares it for all 15 with what OpenRazer's C code sends.

 OpenRazer 3.12.1  driver/razerkbd_driver.c: interface 1 and 600 us 406-410, version 2301, rows 4660 (Cynosa) and 4749-4776, showing them 3974 and 4061-4088, spectrum 2709
                   and 2810-2847; driver/razerchromacommon.c 246 and 390-480 (standard), 605-608 and 700-775 (extended); razercommon.h 33: 0 is NOSTORE.
 This project      the pace, the picture again after a second, only the changed rows, and the question for the version before anything else.

By hand, the first light 11 22 33, the others 0. Byte 89 is the xor of bytes 3 to 88:
 row 0 of 16: 46 03 0B, FF 00 00 0F 11 22 33: 46^03^0B = 4E, ^FF = B1, ^0F = BE, ^11^22^33 = BE, since 11^22 = 33. Row 1: BE^01 = BF. Shows them: 02 03 0A, 05 00: 0E.
 Back: 01 03 0A, 04: 0C. The version: 02 00 81: 83.
"""
import runpy
from pathlib import Path

globals().update({name: value for name, value in runpy.run_path(str(Path(__file__).with_name("razer-leds.py"))).items() if name in (
    "ANSWERS", "by_hand", "sealed", "unsealed", "out", "checked", "broken", "commands", "rgb_at", "descriptor")})
from families_common import pad  # noqa: E402  the file above has made its folder known

KEYED = True  # its interface also reports keys, see native/hid_keys.h
RELEASE, INTERFACE, GAP, FPS, AGAIN = "0200", 1, 1, 25, 1000
KEYBOARD = bytes.fromhex("05010906a101050719e029e71500250175019508810295067508150025650507190029658100c0")
DESCRIPTOR = KEYBOARD + descriptor(1, 2, ("f", 90, 0))  # made up
ASKS = out(0xFF, 2, 0, 0x81)
assert ASKS == by_hand([("FF", "02 00 81", 0x83)])[0]
ANSWER = pad(91, bytes([0, 2, 0xFF, 0, 0, 0, 2, 0, 0x81, 1, 4]))  # done, version 1.4
ANSWERS, VERSION = [f"f {ASKS[1].hex()} {ANSWER.hex()}"], 0x0104
OPENING = [ASKS, ("a", bytes(91))]
STRANGERS = [([f"f {ASKS[1].hex()} {bytes(answer).hex()}"], OPENING * 5) for answer in (  # not supported, failed, no answer to this question, too short
    ANSWER[:1] + b"\5" + ANSWER[2:], ANSWER[:1] + b"\3" + ANSWER[2:], ANSWER[:8] + b"\x82" + ANSWER[9:], ANSWER[:7] + b"\3" + ANSWER[8:], ANSWER[:90], bytes(91))]
FORMS = {"": ("1532:024b", 16), "17": ("1532:02c6", 17), "19": ("1532:02c7", 19), "essential": ("1532:0237", 22), "cynosa": ("1532:022c", 22)}
VARIANTS = tuple(FORMS)[1:]
ALL = {**{f"1532:{n}": "" for n in ("024b", "026e", "028b", "029e", "029f", "02a0", "02b6", "02b8", "02c5")}, "1532:02c6": "17", "1532:02e0": "17", "1532:02c7": "19", "1532:02e1": "19",
       "1532:0237": "essential", "1532:022c": "cynosa"}


def choose(variant=""):
    number, columns = FORMS[variant]
    lights = [range(row * columns, (row + 1) * columns) for row in range(6)]
    if variant == "cynosa":
        t, last = 0x3F, columns - 1
        colors = [(*unsealed(t, 0x47, 0x0F, 3, 0, 0, row, 0, last), rgb_at(14, 3, some)) for row, some in enumerate(lights)]
        show, back = unsealed(t, 0x0C, 0x0F, 2, 0, 0, 8), unsealed(t, 6, 0x0F, 2, 0, 5, 3)
        wrong = [(0x46, 3, 0x0B, 0xFF, 0, 0, last), (2, 3, 0x0A, 5, 0), (1, 3, 0x0A, 4), (0x47, 0x0F, 3, 0, 0, 6, 0, last), (0x47, 0x0F, 3, 1, 0, 0, 0, last), (0x0C, 0x0F, 2, 1, 0, 8), (0x0C, 0x0F, 2, 1, 5, 8), (6, 0x0F, 2, 1, 5, 3)]
    else:
        t, last = 0xFF, columns - 1
        colors = [(*unsealed(t, 0x46, 3, 0x0B, 0xFF, row, 0, last), rgb_at(13, 3, some)) for row, some in enumerate(lights)]
        show, back = unsealed(t, 2, 3, 0x0A, 5, 0), unsealed(t, 1, 3, 0x0A, 4)
        wrong = [(0x47, 0x0F, 3, 0, 0, 0, 0, last), (0x0C, 0x0F, 2, 0, 0, 8), (0x46, 3, 0x0B, 0xFF, 6, 0, last), (0x46, 3, 0x0B, 0xFF, 0, 1, last), (0x46, 3, 0x0B, 0xFF, 0, 0, last + 1), (0x46, 3, 0x0B, 0, 0, 0, last),
                 (2, 3, 0x0A, 5, 1), (1, 3, 0x0A, 0), (8, 3, 0x0A, 3, 3), (1, 3, 0x0A, 5)]
    frame, part, known = checked(colors, [show], [back, unsealed(0xFF, 2, 0, 0x81)])
    closing = [sealed(back)]
    rows = frame(bytes([9]) * 18 * columns)[:6]
    good = [*frame(bytes([9]) * 18 * columns), *closing]
    for name in ("PICTURES",):
        globals().pop(name, None)
    if not variant:
        assert closing == by_hand([("FF", "01 03 0A 04", 0x0C)])
        picture = b"\x11\x22\x33" + bytes(18 * columns - 3)
        hand = by_hand([("FF", "46 03 0B FF 00 00 0F 11 22 33", 0xBE), *(("FF", f"46 03 0B FF {row:02x} 00 0F", 0xBE ^ row) for row in range(1, 6)), ("FF", "02 03 0A 05 00", 0x0E)])
        globals()["PICTURES"] = [(picture, hand)]
    others = ("1532:024a", "1532:0238", "1532:0f27", "1532:0287", "1b1c" + number[4:])
    globals().update(ID=number, MARK=12 if variant == "cynosa" else 11, LIGHTS=6 * columns, frame=frame, part=part, CLOSING=closing,
                     valid=lambda way, r: way == "a" and len(r) == 91 and not r[0] or known(way, r),
                     OTHERS=[*((number, RELEASE, n) for n in (0, 2, 3)), *((some, RELEASE, 1) for some in others)],
                     NEVER=[*(one for report in good for one in broken(report) if one != report and (one[0] != "a" or one[1][0]) and (
                         report not in rows or one != sealed((one[0], report[1][:60] + b"\1" + report[1][61:])))),  # but another color
                            *(one for one in commands(t) if one != ASKS and one not in good), *(out(t, *one) for one in wrong),  # ASKS is only a question, and two of them are what shows the Cynosa's picture and ends it
                            ("a", b"\1" + bytes(90)), ("a", bytes(90)), ("a", bytes(92))])
    # a wrong checksum, size, number or way; modes, brightness, other effects, what is stored; the other kind of frame; rows and columns that it has not; other questions


choose()
