"""What an EVGA Z15 (ISO and ANSI) should get, written from OpenRGB (commit a4d6ce27) and not from the driver. All in EVGAUSBController/EVGAKeyboardController:
EVGAKeyboardController.cpp packet_map lines 15-58 (the number of each key), SetLedsDirect 103-125, GetChecksum 316-326; its .h: sizes of the reports 22-25, the
checksum at byte 7, the colors from byte 8; RGBController_EVGAKeyboard.cpp led_names 41-153 and full_matrix_map 17-25 (6 x 21); EVGAKeyboardControllerDetect.cpp 17-46: interface
1, page 8 usage 4B.

Each key has the place that it has in every look of this project (core/layout.py), and the media keys the end of the first row. That is the source's matrix from
column 1 on, but for Enter, the right Shift and the 0 of the number pad: they stand one column further right than there. The source changes the sleep timer
when it opens the keyboard (SetSleepTime 405-426); this project does not. evga-z20.py uses keyboard() too.
By hand, Esc 11 22 33: 06 EA 02 01 00 00 00 06, 00 00 00 00 (number 0 has no key), FF 11 22 33, then FF 00 00 00 for each number with a key, zeros up to 792.
The checksum: 108 keys x FF + 66 = 6BFA, and FA + 06 = 100.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import cells, descriptor, pad, spoiled

KEYS = {  # the names of the keys and their numbers
    "Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau": range(1, 17),
    "` 1 2 3 4 5 6 7 8 9 0 - = Bksp Ins Hm PgU KPNum KP/ KP* KP-": range(22, 43),
    "Tab Q W E R T Y U I O P [ ] \\ Del End PgD KP7 KP8 KP9 KP+": range(44, 65),
    "Caps A S D F G H J K L ; ' Enter KP4 KP5 KP6": [*range(66, 79), 79, 80, 81],
    "LShift Z X C V B N M , . / RShift ↑ KP1 KP2 KP3 KPEnt": [*range(83, 95), 96, 98, 99, 100, 101],
    "LCtrl Win LAlt Space RAlt Fn Menu RCtrl ← ↓ → KP0 KP.": [103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115]}
MEDIA = {18: 18, 19: 19, 20: 20, 118: 21}  # previous, play, next, mute: the end of the first row
SIZES = [("f", size - 1, number) for number, size in ((4, 17), (6, 792), (7, 136), (8, 1597))]
RELEASE, INTERFACE, VERSION, ANSWERS, OPENING = "0100", 1, 0, [], []
GAP, FPS, MARK, ONCE = 2, 20, 7, True  # GAP and FPS chosen by this project; never repeated
LIGHTS = 132
DESCRIPTOR = descriptor(8, 0x4B, *SIZES)


def out(size, *start):
    return "f", pad(size, start)


def keyboard(number, others, lights, seal):
    """All that the check needs. lights: {number of a light on the keyboard: its place in the picture}; seal: the checksum of the picture HAND, by hand."""
    def fill(rgb, bright=255):
        report = bytearray(out(792, 6, 0xEA, 2, 1)[1])
        for light, place in lights.items():
            report[8 + light * 4:12 + light * 4] = bytes([bright, *rgb[place * 3:place * 3 + 3]])
        return sealed(report)

    def sealed(report):
        report = bytearray(report)
        report[7] = -sum(report[8:]) % 256
        return "f", bytes(report)

    def frame(rgb):
        return [fill(rgb)]

    def valid(way, r):
        r = bytes(r)
        if way != "f" or len(r) != 792 or r[:7] != bytes([6, 0xEA, 2, 1, 0, 0, 0]) or r[7] != -sum(r[8:]) % 256:
            return False
        return all(r[at] == 255 if n in lights and at % 4 == 0 else n in lights or not r[at] for at in range(8, 792) for n in (at // 4 - 2,))

    def changed(at, byte):
        report = bytearray(good)
        report[at] = byte
        return sealed(report)

    picture = bytes(3) + b"\x11\x22\x33" + bytes(LIGHTS * 3 - 6)
    hand = [("f", bytes([6, 0xEA, 2, 1, 0, 0, 0, seal]) + b"".join(b"\xff\x11\x22\x33" if n == 1 else b"\xff\0\0\0" if n in lights else bytes(4) for n in range(196)))]
    assert frame(picture) == hand
    good = frame(bytes([9]) * LIGHTS * 3)[0][1]
    never = [*spoiled(("f", good)), ("f", good[:7] + bytes([good[7] ^ 1]) + good[8:]), ("f", good[:7] + b"\0" + good[8:]), ("f", good[:7] + bytes([-good[7] % 256]) + good[8:]),
             changed(12, 254), changed(12, 0), changed(4, 1), changed(5, 1), changed(6, 1), changed(3, 0), changed(3, 2), changed(2, 1), changed(1, 0xEB), changed(791, 1),
             fill(bytes([9]) * LIGHTS * 3, 100), out(792, 6, 0xEA, 2), out(17, 4, 0xEA, 2, 0x12), out(17, 4, 0xEA, 2, 0x33, 0, 0, 0, 1), out(17, 4, 0xEA, 2, 6, 1), out(17, 4, 0xEA, 2, 7, 1),
             out(136, 7, 0xEA, 2, 0x1B, 0, 0, 0, 0xFE, 2), out(136, 7, 0xEA, 2, 3), out(136, 7, 0xEA, 2, 3, 0, 0, 0, 0x80, 0x80), out(136, 7, 0xEA, 2, 0x0C, 0, 0, 0, 0xFF, 1),
             out(136, 7, 0xEA, 2, 0x0D, 0, 0, 0, 0, 0x80), out(1597, 8, 0xEA, 2, 1, 0xFE), out(136, 6, 0xEA, 2, 1),
             *(changed(8 + n * 4 + c, 9) for n in range(196) if n not in lights for c in (0, 1))]
    # a wrong checksum, less brightness, other commands and ends; back to the effects, save, the ways to the profile, sleep timer, effects, the question for the mode;
    # a color or brightness for a number without a light
    assert all(not valid(*report) for report in never)
    return dict(
        ID=number, frame=frame, part=lambda light, rgb: frame(rgb), valid=valid, CLOSING=frame(bytes([32]) * LIGHTS * 3), NEVER=never, PICTURES=[(picture, hand)], CHANGED=4 * 22 + 3,  # Z
        OTHERS=[*((number, RELEASE, n) for n in (0, 2, 3)), *((other, RELEASE, 1) for other in (*others, "1532:" + number[5:])),
                *((number, RELEASE, 1, {"descriptor": wrong}) for wrong in (
                    descriptor(9, 0x4B, *SIZES), descriptor(8, 0x4A, *SIZES), descriptor(8, 0x4B, SIZES[0], *SIZES[2:]), descriptor(8, 0x4B, ("f", 790, 6)), descriptor(8, 0x4B, ("f", 792, 6)),
                    descriptor(8, 0x4B, ("o", 791, 6))))])


class Other:
    """Another number of the same keyboard."""
    def __init__(self, number, known):
        self.__dict__.update(known, ID=number, RELEASE=RELEASE, INTERFACE=1, LIGHTS=LIGHTS, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[])
        self.frame = known["frame"]


PLACES = {**{number: place for names, numbers in KEYS.items() for place, number in zip(cells(names.split()), numbers, strict=True)}, **MEDIA}
Z15 = keyboard("3842:260e", ["3842:2607", "3842:2609", "3842:260d", "3842:260f", "3842:2422"], PLACES, 6)
globals().update(Z15)
MORE = [Other("3842:2608", Z15)]
