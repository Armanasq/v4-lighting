"""What a Razer Orbweaver Chroma (4 rows of 5 keys) should get, written from the sources and not from the driver. Checksum, sizes and what else is sent: razer-leds.py.

 OpenRGB a4d6ce27  Controllers/RazerController/RazerController/RazerController.cpp: SetLEDs lines 207-258 (rows, then what shows them), a row 814-832, where the keys are 1540-1570:
                   rows and columns count from 1, and in the last row column 2 is no key, so it goes to column 6; shows it 944-952 and 1797-1800, spectrum 985-992 and
                   1953-1956 (without a storage byte). RazerDevices.cpp 7815: transaction 3F, 4 x 5. RazerControllerDetect.cpp 422: interface 2, page 1 usage 2.
 OpenRazer         driver/razercommon.h 33: 0 is NOSTORE; razerchromacommon.c 390-396 calls that byte "variable storage" too. razerkbd_driver.c 4728-4729: rows with 3F.
 This project      the pace, the picture again after a second, only the changed rows, and 0 for column 2 of the last row: OpenRGB sends there what its memory held (1562-1565).

By hand, the first key 11 22 33, the others 0. Byte 89 is the xor of bytes 3 to 88:
 row 1: 13 03 0B, FF 01 01 05 11 22 33: 13^03^0B = 1B, ^FF = E4, ^01^01^05 = E1, ^11^22^33 = E1. Rows 2 and 3: E1^01^02 = E2 and E1^01^03 = E3.
 row 4: 16 03 0B, FF 04 01 06: 16^03^0B = 1E, ^FF = E1, ^04^01^06 = E2. 13 is 4 + 5 x 3 bytes and 16 is 4 + 6 x 3.
 shows it: 02 03 0A, 05 00: 02^03^0A = 0B, ^05 = 0E. The spectrum: 01 03 0A, 04: 01^03^0A = 08, ^04 = 0C.
"""
import runpy
from pathlib import Path

globals().update({name: value for name, value in runpy.run_path(str(Path(__file__).with_name("razer-leds.py"))).items() if name in (
    "RELEASE", "ANSWERS", "OPENING", "VERSION", "GAP", "FPS", "MARK", "DESCRIPTOR", "WRONG", "by_hand", "sealed", "unsealed", "out", "checked", "broken", "commands", "rgb_at")})
ID, INTERFACE, LIGHTS, AGAIN, T = "1532:0207", 2, 20, 1000, 0x3F
KEYS = [[row * 5 + column for column in range(5)] for row in range(4)]
KEYS[3].insert(1, None)  # no key there
COLORS = [(*unsealed(T, 4 + len(keys) * 3, 3, 0x0B, 0xFF, row, 1, len(keys)), rgb_at(13, 3, keys)) for row, keys in enumerate(KEYS, 1)]
frame, part, valid = checked(COLORS, [unsealed(T, 2, 3, 0x0A, 5, 0)], [unsealed(T, 1, 3, 0x0A, 4)])
CLOSING = by_hand([("3F", "01 03 0A 04", 0x0C)])
assert CLOSING == [out(T, 1, 3, 0x0A, 4)]
HAND = [("3F", "13 03 0B FF 01 01 05 11 22 33", 0xE1), ("3F", "13 03 0B FF 02 01 05", 0xE2), ("3F", "13 03 0B FF 03 01 05", 0xE3), ("3F", "16 03 0B FF 04 01 06", 0xE2), ("3F", "02 03 0A 05 00", 0x0E)]
LAST = [("3F", "13 03 0B FF 01 01 05", 0xE1), *HAND[1:3], ("3F", "16 03 0B FF 04 01 06 11 22 33 00 00 00 44 55 66 00 00 00 00 00 00 77 88 99", 0xE2 ^ 0x77 ^ 0x66), HAND[4]]
FIRST = b"\x11\x22\x33" + bytes(57)
ENDS = bytes(45) + bytes.fromhex("112233 445566 000000 000000 778899")  # keys 16, 17 and 20: columns 1, 3 and 6. 44^55^66 = 77 and 77^88^99 = 66
assert frame(FIRST) == by_hand(HAND) and frame(ENDS) == by_hand(LAST)
PICTURES = [(FIRST, by_hand(HAND)), (ENDS, [by_hand(LAST)[i] for i in (0, 3, 4)])]  # the second changes rows 1 and 4
OTHERS = [*((ID, RELEASE, n) for n in (0, 1, 3)), *((some, RELEASE, 2) for some in (
    "1532:0113", "1532:0201", "1532:0203", "1532:0204", "1532:0206", "1532:0209", "1532:020f", "1532:022b", "1532:0244", "1b1c:0207")), *((ID, RELEASE, 2, {"descriptor": wrong}) for wrong in WRONG)]
GOOD = [*frame(bytes([9]) * 60), *CLOSING]
WHITE = [9] * 15
NEVER = [*(one for report in GOOD for one in broken(report)), *commands(T),
         *(out(T, 0x13, 3, 0x0B, *start, *WHITE) for start in ((0xFF, 0, 1, 5), (0xFF, 4, 1, 5), (0xFF, 5, 1, 5), (0xFF, 6, 1, 5), (0xFF, 1, 0, 4), (0xFF, 1, 1, 4), (0xFF, 1, 1, 6), (0xFF, 1, 2, 6), (0, 1, 1, 5), (1, 1, 1, 5))),
         out(T, 0x16, 3, 0x0B, 0xFF, 4, 1, 6, *[9] * 18), out(T, 0x16, 3, 0x0B, 0xFF, 1, 1, 6, *[9] * 18), out(T, 0x16, 3, 0x0B, 0xFF, 4, 0, 5, *[9] * 3, 0, 0, 0, *[9] * 12),
         out(T, 0x13, 3, 0x0B, 0xFF, 1, 1, 5, *WHITE, 9), out(T, 0x46, 3, 0x0B, 0xFF, 1, 1, 5, *WHITE), out(T, 0x46, 3, 0x0B, 0xFF, 1, 0, 0x15, *[9] * 66),
         *(out(T, *rest) for rest in ((2, 3, 0x0A, 5, 1), (2, 3, 0x0A, 5, 2), (2, 3, 0x0A, 1, 1), (2, 3, 0x0A, 1, 2), (1, 3, 0x0A, 0), (1, 3, 0x0A, 5), (1, 3, 0x0A, 4, 1), (4, 3, 0x0A, 6, 9, 9, 9), (5, 3, 0x0A, 2, 1, 9, 9, 9),
                                      (8, 3, 0x0A, 3, 1, 9, 9, 9), (8, 3, 0x0A, 3, 2, 9, 9, 9, 9, 9, 9), (8, 3, 0x0A, 3, 3), (3, 3, 0x0A, 5, 0, 1), (2, 3, 0x8A, 5, 0),
                                      (5, 3, 1, 0, 5, 9, 9, 9), (5, 3, 1, 1, 5, 9, 9, 9), (3, 3, 2, 0, 5, 0), (3, 3, 2, 0, 5, 4), (3, 3, 2, 1, 5, 4)))]
# wrong rows, columns and frame numbers; a color where no key is; OpenRazer's sizes; stored, wave, off, static, reactive, breathing; the reports of devices with single lights
