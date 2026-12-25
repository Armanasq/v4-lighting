"""What a SteelSeries Apex M750 should get, written from OpenRGB (commit a4d6ce27) and recordings of the maker's program, not from the driver.

 OpenRGB       SteelSeriesController/SteelSeriesApexMController/SteelSeriesApexMController.cpp: feature reports of 513 bytes with the report number 0 (line 14); the keys from the lowest
               row up, 22 in each (17-36); EnableLEDControl 50-81, three reports once at the start, without rests. Its buffer is not cleared, so the third is the first
               with the FF of the second still in byte 7. SetLEDsDirect 87-128: 01 8E 01 03 06 16, then R G B of 6 x 22 places from byte 9, and FF 32 00 where no key is.
               SteelSeriesControllerDetect.cpp 558: interface 2.
 Issue 641     m750-desc.pcapng: release 0120 and the four real descriptors; interface 2 has one feature report of 512 bytes without a number.
               m750-aurora.pcapng, m750-exit.pcapng: live colors, 72 and 78 times the same head, the same 28 places with FF 32 00 and zeros after the colors, 52 to 55 ms apart.
               m750-rows.pcapng: the owner colored key after key. Escape is place 110, the first of the last row. 74 pictures confirm the keys of the upper four rows one by one.
               The two lowest rows are only in OpenRGB. These pictures have another head, 00 FF in place of 01 8E, and 00 03 01 04 00 2D 01 after each: the
               probably the keyboard's own profile, with which the maker's program also leaves (m750-exit from 19.2 s). OpenRGB's first three reports are in none of these recordings.
 This project  54 ms after each report, and so at most 19 pictures a second, as the maker's program; a picture that stands still is sent once. Nothing at the opening. A soft white at the end,
               since OpenRGB has no way back. Right Win and Fn are the grid's (5,12) and (5,13), as for the other keyboards.

By hand, Esc 11 22 33, the others 0; each 513 bytes, filled with zeros:
 00 00 00 00 01 00 85 | 00 00 00 00 03 01 00 FF | 00 00 00 00 01 00 85 FF
 00 00 00 01 8E 01 03 06 16, then 00 00 00 (left Ctrl, Win, Alt), FF 32 00 (no key), 00 00 00 (Space at 21), 4 times FF 32 00 ... 11 22 33 at 339 (9 + 110 x 3) ... FF 32 00 up to 404
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import cells, descriptor, family, pad, rgb_at, soft, spoiled

KEYS = cells("""
    LCtrl Win LAlt -- Space -- -- -- -- RAlt Fn Menu RCtrl -- -- ← ↓ → -- KP0 -- KP.
    LShift Z X C V B N M , . / -- RShift -- -- -- ↑ -- KP1 KP2 KP3 KPEnt
    Caps A S D F G H J K L ; ' -- Enter -- -- -- -- KP4 KP5 KP6 --
    Tab Q W E R T Y U I O P [ ] -- \\ Del End PgD KP7 KP8 KP9 KP+
    ` 1 2 3 4 5 6 7 8 9 0 - = -- Bksp Ins Hm PgU KPNum KP/ KP* KP-
    Esc F1 F2 F3 F4 -- F5 F6 F7 F8 -- F9 F10 F11 F12 Prt Scr Pau -- -- -- --""".split())
HOLES = [i for i, place in enumerate(KEYS) if place is None]
assert len(KEYS) == 132 and len(set(KEYS)) == 105  # 104 keys and None
assert HOLES == [3, 5, 6, 7, 8, 13, 14, 18, 20, 33, 35, 36, 37, 39, 56, 58, 59, 60, 61, 65, 79, 101, 115, 120, 128, 129, 130, 131]  # as in the recordings

ID, RELEASE, INTERFACE, LIGHTS, VERSION, ANSWERS, OPENING = "1038:0616", "0120", 2, 132, 0, [], []
GAP, FPS, MARK, ONCE = 54, 19, 9, True  # the recording has 19 pictures a second
CHANGED = 5 * 22 + 7  # Space
DESCRIPTOR = bytes.fromhex("06c0ff0901a101150026ff00750809f0960002b102c0")
REAL = {0: "05010906a101050719e029e715002501750195088102810119002aff00150026ff007508950681000508190129031500250175019503910295059101c0",
        1: "05010906a10105071904299315002501750195908102c0",
        3: "05010902a10185010901a100050919012905150025017501950581027501950381030600ff0940750895021581257f8102050109381581257f7508950181060930093116008026ff7f751095028106c0c0050c0901a10185"
           "0219002a3c021500263c02950175108100c0"}
REAL = {interface: bytes.fromhex(found) for interface, found in REAL.items()}


def report(text, way="f"):
    return way, pad(513, bytes.fromhex(text))


FIRST = [report("00000000 010085"), report("00000000 030100FF"), report("00000000 010085FF")]
BASE = pad(513, bytes.fromhex("000000018E01030616") + b"".join(b"\xff\x32\0" if place is None else bytes(3) for place in KEYS))
frame, part, valid = family([("f", BASE, rgb_at(9, 3, KEYS))], FIRST)
CLOSING = frame(soft(LIGHTS))
ESC = bytes(3) + b"\x11\x22\x33" + bytes(LIGHTS * 3 - 6)
sent = frame(ESC)
assert sent[:3] == FIRST and len(sent) == 4 and all(len(r) == 513 for _, r in sent)
picture = sent[3][1]
assert picture[:30] == bytes.fromhex("000000018e01030616" "000000000000000000" "ff3200" "000000" "ff3200ff3200") and picture[339:342] == b"\x11\x22\x33"
assert picture[393:] == b"\xff\x32\0" * 4 + bytes(108) and picture.count(b"\xff\x32\0") == 28
PICTURES = [(ESC, sent[3:])]


def with_bytes(good, at, *some):
    return good[0], good[1][:at] + bytes(some) + good[1][at + len(some):]


GOOD = frame(bytes([9]) * LIGHTS * 3)[3]
OTHERS = [*((ID, RELEASE, n, {"descriptor": found}) for n, found in REAL.items()), *((ID, RELEASE, 2, {"descriptor": found}) for found in REAL.values()),
          *((ID, RELEASE, n) for n in (0, 1, 3)), *((number, RELEASE, 2) for number in ("1038:0615", "1038:0617", "1038:0610", "1039:0616")),
          *((ID, RELEASE, 2, {"descriptor": wrong}) for wrong in (
              descriptor(0xFFC0, 1, ("o", 512, 0)), descriptor(0xFFC0, 1, ("f", 511, 0)), descriptor(0xFFC0, 1, ("f", 512, 1)), descriptor(0xFFC0, 2, ("f", 512, 0)),
              descriptor(0xFFC1, 1, ("f", 512, 0)), descriptor(0xFFC0, 1, ("f", 64, 0))))]
NEVER = [*(one for some in (*FIRST, GOOD) for one in spoiled(some)), report(""), report("", "o"),
         with_bytes(GOOD, 3, 0, 0xFF), *(report(own) for own in (  # what the maker's program sends there, probably for the keyboard's own profile (m750-rows, m750-exit)
             "00000000FF01030616", "00000000 030104002D01", "00000000 0301020100FF", "00000000 01000401", "00000000 04010001000601", "00000000 050105010000CDFF",
             "00000000 030104010A", "00000000 0501010100FF32", "00000000 040100000001", "00000000 02010601FF")),
         *(report(near) for near in ("00000000 01008501", "00000000 010085FE", "00000000 010084", "00000000 010086", "00000000 010185", "00000000 020085", "00000001 010085", "00000000 03010000",
                                     "00000000 030100FE", "00000000 030101FF", "00000000 030000FF", "00000000 020100FF", "00000000 030100FF01", "00000000 010085FF01")),
         *(with_bytes(GOOD, at, byte) for at, byte in ((1, 1), (2, 1), (3, 0), (3, 2), (4, 0x8D), (4, 0x8F), (4, 0xFF), (5, 0), (5, 2), (6, 0), (6, 1), (6, 4), (7, 5), (7, 7), (8, 0x15), (8, 0x17), (405, 1), (512, 1))),
         *(with_bytes(GOOD, 9 + 3 * i, *color) for i in HOLES for color in ((0, 0, 0), (9, 9, 9), (0xFF, 0x32, 1)))]  # a color where no key is
