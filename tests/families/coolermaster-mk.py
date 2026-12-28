"""What a Cooler Master MK750, MK850, CK550 / CK552 or SK620 keyboard should get, written from the sources and not from native/coolermaster_mk.c.

 OpenRGB a4d6ce27  Controllers/CoolerMasterController/CMKeyboardController: CMKeyboardV2Controller.cpp _GetFirmwareVersion, Initialize, SetLeds,
                   MagicCommand, SendApplyPacket; CMKeyboardAbstractController.cpp SendCommand (a 0 in front, 64 bytes, and it reads an answer to each).
                   CMKeyboardDevices.cpp: the numbers of the keys as its comments name them, with their edits. Its own window puts those of the SK620
                   on other keys, as its lines have more keys than its grid. CoolerMasterControllerDetect.cpp 426 to 444: interface 1, page FF00 usage 1.
 OpenRGB #6204     an owner of a CK552: byte 9 of 56 81 is how many reports with colors follow. OpenRGB says 1 there, and the keyboard answers all but
                   the first with FF AA, refused; with 0A it takes ten and all keys light up. The key left of a tall Enter is 87.
tests/original_check.py compares frame() with what that code sends when it is compiled, but for that byte.

Chosen by this project and in no source: the SK620 is told that nine reports follow, and gets nine. OpenRGB sends a tenth, which has no colors. What the
answers say, but for the version and FF AA, is made up. GAP, FPS. RELEASE is unknown.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import spoiled

X = -1  # no key, or its number is unknown
CK552 = [  # this one and the MK850 in the app's grid of 6 x 22, whose first column is for macro keys
    [X, 0, X, 18, 24, 30, 36, 48, 54, 60, 66, 72, 78, 84, 90, 96, 102, 108, X, X, X, X],
    [X, 1, 13, 19, 25, 31, 37, 43, 49, 55, 61, 67, 73, 79, 91, 97, 103, 109, 115, 121, 127, 133],
    [X, 2, 14, 20, 26, 32, 38, 44, 50, 56, 62, 68, 74, 80, 92, 98, 104, 110, 116, 122, 128, 134],
    [X, 3, 15, 21, 27, 33, 39, 45, 51, 57, 63, 69, 75, 87, 93, X, X, X, 117, 123, 129, X],
    [X, 4, 10, 16, 22, 28, 34, 40, 46, 52, 58, 64, 70, X, 94, X, 106, X, 118, 124, 130, 136],
    [X, 5, 11, 17, X, X, X, 41, X, X, X, 65, 71, 77, 95, 101, 107, 113, X, 125, 131, X]]
MK850 = [  # M5 to M1 in the first column. Num Lock has no number that fits in the reports (254), the two keys of an ISO keyboard have none
    [X, 6, X, 27, 34, 41, 48, 62, 69, 76, 83, 90, 97, 104, 111, 118, 125, 132, X, X, X, X],
    [0, 7, 21, 28, 35, 42, 49, 56, 63, 70, 77, 84, 91, 98, 112, 119, 126, 133, X, 147, 154, 161],
    [1, 8, 22, 29, 36, 43, 50, 57, 64, 71, 78, 85, 92, 99, 113, 120, 127, 134, 141, 148, 155, 162],
    [2, 9, 23, 30, 37, 44, 51, 58, 65, 72, 79, 86, 93, X, 114, X, X, X, 142, 149, 156, X],
    [3, 10, X, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, X, 115, X, 129, X, 143, 150, 157, 164],
    [4, 11, 18, 25, X, X, X, 53, X, X, X, 81, 88, 95, 116, 123, 130, 137, X, 144, 158, X]]
MK750 = [  # with a light at each end of four rows, and those below the keys
    [X, 7, X, 28, 35, 42, 49, 63, 70, 77, 84, 91, 98, 105, 112, 119, 136, 133, 140, 147, 154, 161, X],
    [1, 8, 22, 29, 36, 43, 50, 57, 64, 71, 78, 85, 92, 99, 113, 120, 127, 134, 0, 148, 155, 162, 170],
    [2, 9, 23, 30, 37, 44, 51, 58, 65, 72, 79, 86, 93, 100, 114, 121, 128, 135, 142, 149, 156, 163, 171],
    [3, 10, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 108, 115, X, X, X, 143, 150, 157, X, 172],
    [4, 11, 18, 25, 32, 39, 46, 53, 60, 67, 74, 81, 88, X, 116, X, 130, X, 144, 151, 158, 165, 173],
    [X, 12, 19, 26, X, X, X, 54, X, X, X, 82, 89, 96, 117, 124, 131, 138, X, 152, 159, X, X],
    [X, X, 27, 34, 41, 55, 62, 69, 76, 83, 90, 104, 111, 118, 125, 132, 146, 153, 160, X, X, X, X]]
SK620 = [  # with lights all around
    [7, 14, 21, 28, 35, 42, 49, 56, 63, 70, 77, 84, 91, 98, 105, X, X],
    [0, 8, 15, 22, 29, 36, 43, 50, 57, 64, 71, 78, 85, 92, 106, X, 112],
    [1, 9, 23, 30, 37, 44, 51, 58, 65, 72, 79, 86, 93, 100, X, X, 113],
    [2, 10, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108, X, 114],
    [3, 11, 18, 25, 32, 39, 46, 53, 60, 67, 74, 81, 88, 95, 102, 109, 115],
    [4, 12, 19, 26, X, X, X, 54, X, X, X, 82, 89, 96, 103, 110, 116],
    [6, 20, 27, 34, 41, 48, 55, 62, 69, 76, 83, 90, 97, 104, 111, 118, X]]
FORMS = {"": dict(ID="2516:007f", KEYS=CK552, DIRECT=True, COUNT=10, MARKS=4), "mk850": dict(ID="2516:0069", KEYS=MK850, DIRECT=False, COUNT=10, MARKS=3),
         "mk750": dict(ID="2516:0067", KEYS=MK750, DIRECT=False, COUNT=10, MARKS=3), "sk620": dict(ID="2516:0159", KEYS=SK620, DIRECT=False, COUNT=9, MARKS=4),
         "sk620-white": dict(ID="2516:0157", KEYS=SK620, DIRECT=False, COUNT=9, MARKS=4)}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE, VERSION, GAP, FPS, KEEPS = "", 1, 0, 1, 2, True
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff007508954009028102954009039102c0")


def report(*start):
    return "o", bytes([0, *start]).ljust(65, b"\0")


FIRMWARE, QUESTION, APPLY = report(0x41, 0), report(0x12, 0x20), report(0x51, 0x28, 0, 0, 0xFF)
OPENING, CLOSING = [FIRMWARE, QUESTION], [FIRMWARE]


def says(text):
    """The version is UTF-16 from byte 8 on."""
    return (bytes([0x12, 0x20, 0, 0, 0, 0, 0, 0]) + text.encode("utf-16-le")).ljust(64, b"\0")


def answers(version=says("V1.07.00"), **other):
    """Each report is answered, by its first bytes. `other` are answers in place of these."""
    return [f"o 001220 {version.hex()}", *(f"o 00{starts} {(other.get('x' + starts) or bytes.fromhex(starts).ljust(64, bytes(1))).hex()}"
                                          for starts in ("4100", "4105", "4180", "5681", *(f"5683{i:02x}" for i in range(10)), "5128"))]


def frame(rgb):
    """The computer's control, how many reports follow, 193 places for lights (C1) in them, 40 bytes of color in the first and 60 in the others."""
    row = bytearray(40 + 60 * 9)
    for place, key in enumerate(key for keys in KEYS for key in keys):
        if key != X:
            row[key * 3:key * 3 + 3] = rgb[place * 3:][:3]
    head = bytes([1, 0, 0, 0, 0x80, 1, 0, 0xC1, 0, 0, 0, 0, 255, 255, 255, 255, 0, 0, 0, 0])
    return [report(0x41, 5), *[report(0x41, 0x80)] * DIRECT, report(0x56, 0x81, 0, 0, 1, 0, 0, 0, COUNT, 0, 0, 0, *[0xBB] * MARKS),
            *(report(0x56, 0x83, i, 0, *(head + row)[i * 60:][:60]) for i in range(COUNT)), APPLY]


def part(light, rgb):
    """The reports when only this light changed: all."""
    return frame(rgb)


def valid(way, r):
    """Whether the sources know such a report for the lights of this keyboard."""
    r = bytes(r)
    dark = frame(bytes(LIGHTS * 3))
    if (way, r) in OPENING + dark[:3] + [APPLY]:
        return (way, r) != report(0x41, 0x80) or DIRECT
    if way != "o" or len(r) != 65 or r[:3] != b"\0\x56\x83" or r[3] >= COUNT or r[4]:
        return False
    if not r[3] and r[5:25] != dark[-COUNT - 1][1][5:25]:
        return False
    known = {key for keys in KEYS for key in keys}
    return all(not byte or (r[3] * 60 - 20 + i) // 3 in known for i, byte in enumerate(r[5:]) if r[3] or i >= 20)


def never():
    good = OPENING + frame(bytes(range(1, 200)) * 3)
    return [
        report(0x50, 0x55), report(0x50),  # save
        *[report(0x51, 0, 0, 0, profile) for profile in range(256)],  # another profile, and with it other keys
        *[report(0x51, 0x28, 0, 0, effect) for effect in range(255)], *[report(0x41, what) for what in range(256) if what not in (0, 5, 0x80)], *[report(0x41, 0x80)] * (not DIRECT),
        report(0x12), report(0x12, 1), report(0x12, 0x22), report(0x42, 0, 0, 0, 1, 0, 0, 1, 1), report(0x43, 0, 0, 0, 1), report(0x52), report(0x52, 0x28),
        *[report(0x56, 0x81, 0, 0, 1, 0, 0, 0, count, 0, 0, 0, *[0xBB] * MARKS) for count in range(256) if count != COUNT],
        *[report(0x56, 0x81, 0, 0, 1, 0, 0, 0, COUNT, 0, 0, 0, *mark) for mark in ([0x88] * 4, [0x99] * 4, [0xBB] * (7 - MARKS), [])],
        *[report(0x56, 0x83, i) for i in range(COUNT, 256)], report(0x56, 0x83), *[report(0x56, what) for what in range(256) if what not in (0x81, 0x83)],
        *[wrong for r in good for wrong in (*spoiled(r), ("o", r[1][1:]), ("o", r[1] + b"\0"), ("o", r[1][:20]), ("f", r[1]))],
        report(), report(0xFF), ("o", b""), ("f", b""), ("a", bytes(65))]


def choose(variant=""):
    """Switch this file to one of the keyboards."""
    globals().update(FORMS[variant])
    globals()["LIGHTS"] = sum(map(len, KEYS))
    globals().update(
        ANSWERS=answers(), NEVER=never(),
        OTHERS=[(ID, RELEASE, 0), (ID, RELEASE, 2)] + [(number, RELEASE, 1) for number in (  # those that want another profile first, or unexplained messages
            "2516:0089", "2516:008d", "2516:009f", "2516:0147", "2516:0145", "2516:008f", "2516:0149", "2516:014b", "2516:015d", "2516:01ab", "2516:003b", "1532:" + ID[5:])],
        WRONG_SIZES=[DESCRIPTOR.replace(b"\x95\x40", b"\x95\x20"), DESCRIPTOR.replace(b"\x91\x02", b"\xb1\x02")],
        STRANGERS=[(answers(said), OPENING) for said in (says(""), says("X1.07.00"), says("Vx.07.00"), bytes(64), b"\xff\xaa" + bytes(62), says("V1.07.00")[8:].ljust(64, b"\0"), says("V1.07.00")[:9])]
        + [([line for line in answers() if not line.startswith("o 001220")], OPENING), (answers(x4100=b"\xff\xaa" + bytes(62)), OPENING[:1])],
        REFUSED=[(answers(**{"x5681": b"\xff\xaa" + bytes(62)}), 2 + DIRECT), (answers(**{"x568301": b"\xff\xaa" + bytes(62)}), 4 + DIRECT), (answers(**{"x5128": b"\xff\xaa" + bytes(62)}), 3 + DIRECT + COUNT)])


choose()
