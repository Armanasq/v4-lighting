"""What a Razer Leviathan V2 X ("" here, 14 lights) and V2 ("v2", 2 rows of 9) should get, written from recordings of the maker's program and OpenRGB (commit a4d6ce27), not
from the driver.

 Issue 3450    levx-desc.pcapng, levx-red.pcapng: V2 X, release 0000, interface 0 and its real descriptor: feature report 7 with 90 bytes. 07 00 1F 00 00 00, size, class, command,
               arguments from byte 9 on; the xor in byte 89 of 91. 235 pictures 2F 0F 03, 00 00 00 00 0D, 14 colors; before the first ones 06 0F 02, 00 00 08 00 01, a black picture and
               06 0F 02, 00 00 08 00 00. The effect is not sent again after that.
 Issue 4002    lev.pcapng: V2, release 1043, interface 2: feature report 8, 64 bytes in all; the xor in byte 62. 395 pictures of two reports, 20 0F 03, 00 00 row 00 08, 9 colors. It has no
               descriptor and no effect 8, but the maker's stored spectrum, 06 0F 02, 01 00 03 00 04.
 The xor       of the V2 X begins at byte 2 and so has the 1F in it, that of the V2 at byte 3. It holds for all 293 and 802 reports, the devices' answers too.
 OpenRGB       RazerController/RazerController/RazerController.cpp: report number 7 for both (50-55), 91 bytes, the xor from byte 3 on (604-625): so both differ from the recordings, the V2 in
               number and size, the V2 X in the xor. SetLEDs 207-258: the rows, then what shows them; a row 795-814; shows it 933-942, with size 0C, recorded is 06; spectrum
               974-983 with 00 00 03. RazerDevices.cpp 6541-6602: 1F, 2 x 9 and 1 x 14. RazerControllerDetect.cpp 474-475: interfaces 2 and 0, page 0C usage 1.
 OpenRazer     driver/razercommon.h 33-34: 0 is NOSTORE and 1 VARSTORE, the first argument of 0F 02.
 This project  the effect after each picture as OpenRGB does, in the recorded size; only the changed row; the spectrum at the end; a picture that
               stands still again after a second, as for the other Razer devices (the maker's program: after 5 seconds; OpenRGB: never). The descriptor of the V2 is made up.

By hand, first light 11 22 33, the others 0:
 V2 X: 2F^0F^03 = 23, ^0D = 2E, ^11^22^33 = 2E, since 11^22 = 33; ^1F = 31. Effect: 06^0F^02^08 = 03, ^1F = 1C. Spectrum: 06^0F^02^03 = 08, ^1F = 17.
 V2:   20^0F^03 = 2C, ^08 = 24, ^11^22^33 = 24; row 1: 25. Effect: 03. Spectrum: 08.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

FORMS = {"": ("1532:054a", "0000", 0, 7, 91, 2, 1, 14), "v2": ("1532:0532", "1043", 2, 8, 64, 3, 2, 9)}  # number, release, interface, report, bytes, where the xor begins, rows, columns
VARIANTS = ("v2",)
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS, MARK, AGAIN = 13.9, 20, 14, 1000  # GAP: the least between two reports in the recording of the V2. FPS and AGAIN are chosen by this project
REAL = bytes.fromhex("050c0901a10185011500250109e909ea09e209cd09b509b609b309b7750195088142850326ff0009007508955b9102850526ff0009007508950f8102850726ff0009007508955ab101c0")
RECORDED = {  # with their xor, from size on; the rest is 0
    "": [("2F0F03 000000000D" + "02FC52" * 14, 0x31), ("060F02 0000080000", 0x1C), ("2F0F03 000000000D" + "030000" * 14, 0x31)],
    "v2": [("200F03 0000000008" + "0000FF" * 9, 0xDB), ("200F03 0000010008" + "0000FF" * 9, 0xDA), ("200F03 0000010008" + "0300F5" * 9, 0xD3)]}


def choose(variant=""):
    number, release, interface, first, length, begin, rows, columns = FORMS[variant]
    lights = rows * columns

    def sealed(report, begin=begin):
        way, r = report
        crc = 0
        for byte in r[begin:length - 2]:
            crc ^= byte
        return way, r[:length - 2] + bytes([crc]) + r[length - 1:]

    def bare(*rest, transaction=0x1F):
        return "f", pad(length, [first, 0, transaction, 0, 0, 0, *rest])

    def out(*rest, transaction=0x1F):
        return sealed(bare(*rest, transaction=transaction))

    def by_hand(rest, crc):
        return "f", pad(length - 2, bytes([first, 0, 0x1F, 0, 0, 0]) + bytes.fromhex(rest)) + bytes([crc, 0])

    size, last = 5 + 3 * columns, columns - 1
    colors = [(*bare(size, 0x0F, 3, 0, 0, row, 0, last), rgb_at(14, 3, range(row * columns, (row + 1) * columns))) for row in range(rows)]
    show, spectrum = bare(6, 0x0F, 2, 0, 0, 8), bare(6, 0x0F, 2, 0, 0, 3)
    raw_frame, raw_part, raw_valid = family(colors, commit=[show], also=[spectrum])

    def valid(way, r):
        r = bytes(r)
        return len(r) == length and (way, r) == sealed((way, r)) and raw_valid(way, r[:length - 2] + b"\0" + r[length - 1:])

    def frame(rgb):
        return [*map(sealed, raw_frame(rgb))]

    def part(light, rgb):
        return [*map(sealed, raw_part(light, rgb))]

    lit = pad(3 * lights, b"\x11\x22\x33")
    hand = [by_hand("200F03 0000000008 112233", 0x24), by_hand("200F03 0000010008", 0x25), by_hand("060F02 000008", 3)] if variant else [
        by_hand("2F0F03 000000000D 112233", 0x31), by_hand("060F02 000008", 0x1C)]
    closing = [by_hand("060F02 000003", 8 if variant else 0x17)]
    assert frame(lit) == hand and [sealed(spectrum)] == closing
    recorded = [by_hand(*one) for one in RECORDED[variant]]
    assert all(valid(*one) for one in recorded) and frame((b"\0\0\xff" if variant else b"\x02\xfc\x52") * lights)[:2] == recorded[:2]
    good = [*frame(bytes([9]) * 3 * lights), *closing]
    kinds = ("f", length - 1, first), ("i", 8, 1)
    wrong = [descriptor(0x0C, 1, *some) for some in ([("f", length - 2, first)], [("f", length, first)], [("o", length - 1, first)], [("f", length - 1, first ^ 15)], [("f", length - 1, 0)], [kinds[1]])]
    other = next(form for name, form in FORMS.items() if name != variant)
    nine = [9] * 3 * columns

    def broken(report):
        way, r = report
        crc = r[length - 2]
        return [*spoiled(report), *((way, r[:length - 2] + bytes([bad]) + r[length - 1:]) for bad in {crc ^ 1, crc ^ 0xFF, crc ^ 0x1F, 0} - {crc}),  # ^1F: the other one's xor
                (way, r[:length - 1] + b"\1"), *(sealed((way, r[:at] + bytes([byte]) + r[at + 1:])) for at, byte in (
                    (1, 1), (1, 2), (2, 0x3F), (2, 0xFF), (2, 0), (3, 1), (4, 1), (5, 1), (6, r[6] + 1), (6, 0), (9, 1), (10, 1), (10, 5), (length - 3, 1)))]

    globals().update(
        ID=number, RELEASE=release, INTERFACE=interface, LIGHTS=lights, DESCRIPTOR=descriptor(0x0C, 1, *kinds) if variant else REAL, CLOSING=closing, frame=frame, part=part, valid=valid,
        PICTURES=[(lit, hand)],
        OTHERS=[*((number, release, n) for n in range(4) if n != interface), (other[0], other[1], interface), *((some, release, interface) for some in (
            "1532:0531", "1532:0533", "1532:0549", "1532:054b", "1532:0548", "1b1c" + number[4:])), *((number, release, interface, {"descriptor": some}) for some in (
                *wrong, descriptor(0xFF00, 1, *kinds), descriptor(0x0C, 2, *kinds)))],
        NEVER=[*(one for some in good for one in broken(some)),
               # stored, other effects, the maker's black start (00 01), OpenRGB's size 0C, the maker's stored spectrum, off, static, wave, a question
               *(out(6, 0x0F, 2, 1, 0, effect) for effect in range(9)), *(out(6, 0x0F, 2, 0, 0, effect) for effect in (0, 1, 2, 4, 5, 6, 7, 9, 0xFF)), out(6, 0x0F, 2, 0, 0, 8, 0, 1),
               out(0x0C, 0x0F, 2, 0, 0, 8), out(6, 0x0F, 2, 1, 0, 3, 0, 4), out(9, 0x0F, 2, 0, 0, 1, 0, 0, 1, 9, 9, 9), out(6, 0x0F, 2, 0, 0, 4, 1), out(6, 0x0F, 0x82, 0, 0, 8),
               # rows, columns and sizes it doesn't have; one color too many
               *(out(size, 0x0F, 3, *start, *nine) for start in ((0, 0, rows, 0, last), (0, 0, 0xFF, 0, last), (0, 0, 0, 1, last), (0, 0, 0, 0, last - 1), (0, 0, 0, 0, last + 1), (1, 0, 0, 0, last))),
               out(size + 3, 0x0F, 3, 0, 0, 0, 0, last + 1, *nine, 9, 9, 9), out(size, 0x0F, 3, 0, 0, 0, 0, last, *nine, 9), out(size, 0x0F, 0x83, 0, 0, 0, 0, last, *nine),
               # what the recordings and OpenRGB have besides: brightness, 07 03, device mode, 00 04, version, serial number, 00 86, 00 87, 08 82, 08 84, 0F 80, 0F 82, older devices' colors and effects
               *(out(*rest) for rest in ((3, 0x0F, 4, 1, 0, 0xFF), (3, 0x0F, 4, 1, 0, 0), (3, 0x0F, 4, 0, 0, 0xFF), (3, 0x0F, 4, 0, 0, 0), (3, 0x0F, 0x84, 1, 0), (2, 7, 3), (2, 0, 4, 3, 0), (2, 0, 4),
                                         (2, 0, 0x84), (2, 0, 0x81), (0x16, 0, 0x82), (2, 0, 0x86), (4, 0, 0x87), (2, 8, 0x82, 1), (0x0B, 8, 0x84, 1), (0x32, 0x0F, 0x80), (0x0C, 0x0F, 0x82, 1, 5),
                                         (3, 3, 3, 1, 5, 9), (5, 3, 1, 0, 5, 9, 9, 9), (2, 3, 0x0A, 5, 0), (1, 3, 0x0A, 4)))])


choose()
