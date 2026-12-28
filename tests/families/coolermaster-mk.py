"""What a second generation keyboard of Cooler Master should get, written from the sources and not from native/coolermaster_mk.c.

 OpenRGB a4d6ce27  Controllers/CoolerMasterController/CMKeyboardController: CMKeyboardV2Controller.cpp _GetFirmwareVersion, Initialize, SetLeds,
                   MagicCommand, SendApplyPacket; CMKeyboardAbstractController.cpp SendCommand (a 0 in front, 64 bytes, and it reads an answer to each).
                   CMKeyboardDevices.cpp: the numbers of the keys as its comments name them, with their edits. Its own window puts those of the SK620
                   on other keys, as its lines have more keys than its grid. CoolerMasterControllerDetect.cpp 426 to 444: interface 1, page FF00 usage 1.
 OpenRGB #6204     an owner of a CK552: byte 9 of 56 81 is how many reports with colors follow. OpenRGB says 1 there, and the keyboard answers all but
                   the first with FF AA, refused; with 0A it takes ten and all keys light up. The key left of a tall Enter is 87.
tests/original_check.py compares frame() with what that code sends when it is compiled, but for that byte and what is named here:

Left out on purpose, as it may do more than light: 51 00 00 00 05 or 0C, "SetActiveProfile" (both CK530, CK550 V2, MK730, SK630, SK650), and
MagicStartupPacket, "No idea what it does": 12, 12 01, 12 22, 42 .. and 43 .. (SK622, SK652, SK653). Whether they light without it is in no source.

Chosen by this project and in no source: a keyboard that is told that nine reports follow gets nine. OpenRGB sends a tenth, which has no colors.
The CK530 V2 has 88 for the dot and 81 for the slash, the other way round than its neighbors, as in the source. The SK653 has the numbers of the
SK652 there, though a table with numbers that are 9 lower bears its name and is not used.
What the answers say, but for the version and FF AA, is made up. GAP, FPS. RELEASE is unknown.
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
CK530 = [  # and other keyboards without number keys: the first 18 columns of that grid
    [X, 6, X, 21, 27, 34, 41, 55, 62, 69, 76, 83, 90, 97, 104, 111, 118, 125],
    [X, 7, 15, 22, 28, 35, 42, 49, 56, 63, 70, 77, 84, 91, 105, 112, 119, 126],
    [X, 8, 16, 23, 29, 36, 43, 50, 57, 64, 71, 78, 85, 92, 106, 113, 120, 127],
    [X, 9, 17, 24, 30, 37, 44, 51, 58, 65, 72, 79, 86, 93, 107, X, X, X],
    [X, 10, 18, 25, 31, 38, 45, 52, 59, 66, 73, 80, 87, X, 108, X, 122, X],
    [X, 11, 12, 19, X, X, X, 46, X, X, X, 74, 81, 88, 109, 116, 123, 130]]
CK530_V2 = [
    [X, 7, X, 28, 35, 42, 49, 63, 70, 77, 84, 91, 98, 105, 112, 119, 126, 133],
    [X, 8, 22, 29, 36, 43, 50, 57, 64, 71, 78, 85, 92, 99, 113, 120, 127, 134],
    [X, 9, 23, 30, 37, 44, 51, 58, 65, 72, 79, 86, 93, 100, 114, 121, 128, 135],
    [X, 10, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 108, 115, X, X, X],
    [X, 11, 18, 25, 32, 39, 46, 53, 60, 67, 74, 88, 81, X, 116, X, 130, X],
    [X, 12, 19, 26, X, X, X, 54, X, X, X, 82, 89, 96, 117, 124, 131, 138]]
CK550_V2 = [  # with the three lights of the locks behind Pause
    [X, 0, X, 18, 24, 30, 36, 48, 54, 60, 66, 72, 78, 84, 90, 96, 102, 108, 120, 126, 132, X],
    [X, 1, 13, 19, 25, 31, 37, 43, 49, 55, 61, 67, 73, 79, 91, 97, 103, 109, 115, 121, 127, 133],
    [X, 2, 14, 20, 26, 32, 38, 44, 50, 56, 62, 68, 74, 80, 92, 98, 104, 110, 116, 122, 128, 134],
    [X, 3, 15, 21, 27, 33, 39, 45, 51, 57, 63, 69, 75, 87, 93, X, X, X, 117, 123, 129, X],
    [X, 4, 10, 16, 22, 28, 34, 40, 46, 52, 58, 64, 70, X, 94, X, 106, X, 118, 124, 130, 136],
    [X, 5, 11, 17, X, X, X, 41, X, X, X, 65, 71, 77, 95, 101, 107, 113, X, 125, 131, X]]
MK730 = [  # with a light at each end of four rows, and those below the keys
    [7, X, 28, 35, 42, 49, 63, 70, 77, 84, 91, 98, 105, 112, 119, 126, 133, X, X],
    [1, 8, 22, 29, 36, 43, 50, 57, 64, 71, 78, 85, 92, 99, 113, 120, 127, 134, 141],
    [2, 9, 23, 30, 37, 44, 51, 58, 65, 72, 79, 86, 93, 100, 114, 121, 128, 135, 142],
    [3, 10, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 108, 115, X, X, X, 143],
    [4, 11, 18, 25, 32, 39, 46, 53, 60, 67, 74, 81, 88, X, 116, X, 130, X, 144],
    [12, 19, 26, X, X, X, 54, X, X, X, 82, 89, 96, 117, 124, 131, 138, X, X],
    [X, X, 20, 27, 34, 41, 55, 62, 69, X, 76, 90, 104, 111, 118, 125, X, X, X]]
SK630 = [  # its numbers and those of the SK652 are 9 higher than those of the SK650
    [X, 9, X, 33, 41, 49, 57, 73, 81, 89, 97, 105, 113, 121, 129, 137, 145, 153],
    [X, 10, 26, 34, 42, 50, 58, 66, 74, 82, 90, 98, 106, 114, 130, 138, 146, 154],
    [X, 11, 27, 35, 43, 51, 59, 67, 75, 83, 91, 99, 107, 115, 131, 139, 147, 155],
    [X, 12, 28, 36, 44, 52, 60, 68, 76, 84, 92, 100, 108, 116, 132, X, X, X],
    [X, 13, 21, 29, 37, 45, 53, 61, 69, 77, 85, 93, 101, X, 133, X, 149, X],
    [X, 14, 22, 30, X, X, X, 62, X, X, X, 94, 102, 110, 134, 142, 150, 158]]
SK650 = [
    [X, 0, X, 24, 32, 40, 48, 64, 72, 80, 88, 96, 104, 112, 120, 128, 136, 144, X, X, X, X],
    [X, 1, 17, 25, 33, 41, 49, 57, 65, 73, 81, 89, 97, 105, 121, 129, 137, 145, 153, 161, 169, 177],
    [X, 2, 18, 26, 34, 42, 50, 58, 66, 74, 82, 90, 98, 106, 122, 130, 138, 146, 154, 162, 170, 178],
    [X, 3, 19, 27, 35, 43, 51, 59, 67, 75, 83, 91, 99, 107, 123, X, X, X, 155, 163, 171, X],
    [X, 4, 20, 28, 36, 44, 52, 60, 68, 76, 84, 92, 100, X, 124, X, 140, X, 156, 164, 172, 180],
    [X, 5, 13, 21, X, X, X, 53, X, X, X, 85, 93, 101, 125, 133, 141, 149, X, 165, 173, X]]
SK652 = [
    [X, 9, X, 33, 41, 49, 57, 73, 81, 89, 97, 105, 113, 121, 129, 137, 145, 153, X, X, X, X],
    [X, 10, 26, 34, 42, 50, 58, 66, 74, 82, 90, 98, 106, 114, 130, 138, 146, 154, 162, 170, 178, 186],
    [X, 11, 27, 35, 43, 51, 59, 67, 75, 83, 91, 99, 107, 115, 131, 139, 147, 155, 163, 171, 179, 187],
    [X, 12, 28, 36, 44, 52, 60, 68, 76, 84, 92, 100, 108, 116, 132, X, X, X, 164, 172, 180, X],
    [X, 13, 21, 29, 37, 45, 53, 61, 69, 77, 85, 93, 101, X, 133, X, 149, X, 165, 173, 181, 189],
    [X, 14, 22, 30, X, X, X, 62, X, X, X, 94, 102, 110, 134, 142, 150, 158, X, 174, 182, X]]
FORMS = {name: dict(ID="2516:" + number, KEYS=keys, SAID=said, COUNT=count, MARKS=marks, DIRECT=number == "007f") for name, number, keys, said, count, marks in (
    ("", "007f", CK552, 10, 10, 4), ("mk850", "0069", MK850, 10, 10, 3), ("mk750", "0067", MK750, 10, 10, 3), ("sk620", "0159", SK620, 9, 9, 4),
    ("sk620-white", "0157", SK620, 9, 9, 4), ("sk622", "0149", SK620, 9, 9, 4), ("sk622-white", "014b", SK620, 9, 9, 4), ("ck530", "009f", CK530, 10, 10, 4),
    ("ck530-v2", "0147", CK530_V2, 10, 10, 4), ("ck550-v2", "0145", CK550_V2, 9, 9, 4), ("mk730", "008f", MK730, 10, 10, 4),
    ("sk652", "015d", SK652, 12, 10, 4), ("sk653", "01ab", SK652, 12, 10, 4),  # 12 are announced and 10 sent, as in the source
    ("sk630", "0089", SK630, None, 10, 4), ("sk650", "008d", SK650, None, 10, 4))}  # these two are not told how many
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
    told = [] if SAID is None else [report(0x56, 0x81, 0, 0, 1, 0, 0, 0, SAID, 0, 0, 0, *[0xBB] * MARKS)]
    return [report(0x41, 5), *[report(0x41, 0x80)] * DIRECT, *told,
            *(report(0x56, 0x83, i, 0, *(head + row)[i * 60:][:60]) for i in range(COUNT)), APPLY]


def part(light, rgb):
    """The reports when only this light changed: all."""
    return frame(rgb)


def valid(way, r):
    """Whether the sources know such a report for the lights of this keyboard."""
    r = bytes(r)
    dark = frame(bytes(LIGHTS * 3))
    if (way, r) in OPENING + dark[:-1 - COUNT] + [APPLY]:
        return True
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
        *[report(0x56, 0x81, 0, 0, 1, 0, 0, 0, count, 0, 0, 0, *[0xBB] * MARKS) for count in range(256) if count != SAID],
        *[report(0x56, 0x81, 0, 0, 1, 0, 0, 0, SAID or 10, 0, 0, 0, *mark) for mark in ([0x88] * 4, [0x99] * 4, [0xBB] * (7 - MARKS), [])],
        *[report(0x56, 0x83, i) for i in range(COUNT, 256)], report(0x56, 0x83), *[report(0x56, what) for what in range(256) if what not in (0x81, 0x83)],
        *[wrong for r in good for wrong in (*spoiled(r), ("o", r[1][1:]), ("o", r[1] + b"\0"), ("o", r[1][:20]), ("f", r[1]))],
        report(), report(0xFF), ("o", b""), ("f", b""), ("a", bytes(65))]


def choose(variant=""):
    """Switch this file to one of the keyboards."""
    globals().update(FORMS[variant])
    globals()["LIGHTS"] = sum(map(len, KEYS))
    globals().update(
        ANSWERS=answers(), NEVER=never(),
        OTHERS=[(ID, RELEASE, 0), (ID, RELEASE, 2)] + [(number, RELEASE, 1) for number in (  # SK631, SK651, MK770: "unsupported" there
            "2516:008b", "2516:0125", "2516:0091", "2516:0127", "2516:01d5", "2516:003b", "1532:" + ID[5:])],
        WRONG_SIZES=[DESCRIPTOR.replace(b"\x95\x40", b"\x95\x20"), DESCRIPTOR.replace(b"\x91\x02", b"\xb1\x02")],
        STRANGERS=[(answers(said), OPENING) for said in (says(""), says("X1.07.00"), says("Vx.07.00"), bytes(64), b"\xff\xaa" + bytes(62), says("V1.07.00")[8:].ljust(64, b"\0"), says("V1.07.00")[:9])]
        + [([line for line in answers() if not line.startswith("o 001220")], OPENING), (answers(x4100=b"\xff\xaa" + bytes(62)), OPENING[:1])],
        REFUSED=[(answers(**{"x" + starts: b"\xff\xaa" + bytes(62)}), len(frame(bytes(LIGHTS * 3))) - left) for starts, left in (("5681", COUNT + 1), ("568301", COUNT - 1), ("5128", 0)) if SAID or starts != "5681"])


choose()
