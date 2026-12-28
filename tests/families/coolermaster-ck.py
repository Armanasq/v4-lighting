"""What a Cooler Master CK351, CK721, CK721 LINE or MK721 keyboard should get, written from the source and not from native/coolermaster_ck.c.

 OpenRGB a4d6ce27  Controllers/CoolerMasterController/CMKeyboardController: CMKeyboardV3Controller.cpp SetLeds, _SetEffectMode, _ReadActiveProfile,
                   _WriteRegister, _SendCommand, SetMode ("Custom": brightness FF, speed 3, direction 0, which is left, no colors); CMKeyboardV3Controller.h: sizes, registers,
                   effects. CMKeyboardDevices.cpp: ck351_keymap and ck721_keymap with their edits. CoolerMasterControllerDetect.cpp 436 to 448.
tests/original_check.py compares frame() with what that code sends when it is compiled.

Chosen by this project and in no source: the number of the effect is read as the profile is, to give it back; FPS. RELEASE is unknown.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import spoiled

X = -1  # no key
CK351 = [  # in the app's grid of 6 x 22, whose first column is for macro keys. 75 is the key right of a short left Shift
    [X, 0, X, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, X, X, X, X],
    [X, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36],
    [X, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57],
    [X, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, X, 70, X, X, X, 71, 72, 73, X],
    [X, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, X, 86, X, 87, X, 88, 89, 90, 91],
    [X, 92, 93, 94, X, X, X, 95, X, X, X, 96, 97, 98, 99, 100, 101, 102, X, 103, 104, X]]
CK721 = [  # the last column has the wheel, Delete, Page Up, Page Down and the right arrow
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, X, 14],
    [15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, X, 29],
    [30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, X, 42, X, 43],
    [44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, X, 57, 56, 58],
    [59, 60, 61, X, X, X, 63, X, X, X, 66, 68, 69, 70, 64, 67]]
WIRED = dict(SIZE=64, ROOM=62, GAP=3, DESCRIPTOR=bytes.fromhex("0600ff0902a101150026ff007508954009028102954009039102c0"))
DONGLE = dict(SIZE=32, ROOM=20, GAP=20, DESCRIPTOR=bytes.fromhex("060aff0901a101150026ff007508952009028102952009039102c0"))
BIG = dict(KEYS=CK351, LEDS=105, PROFILE=0x91, ACTIVE=0x244, EACH=9, MODE=0x90, CUSTOM=6, EFFECTS=range(0x10))
SMALL = dict(KEYS=CK721, LEDS=71, PROFILE=0xC9, ACTIVE=0x324, EACH=10, MODE=0xC8, CUSTOM=4, EFFECTS=[*range(0x10), 0x13])
FORMS = {"": dict(ID="2516:016d", **WIRED, **SMALL), "ck351": dict(ID="2516:014f", **WIRED, **BIG), "dongle": dict(ID="2516:0183", **DONGLE, **SMALL),
         "mk721": dict(ID="2516:016f", **WIRED, **SMALL), "mk721-dongle": dict(ID="2516:01c3", **DONGLE, **SMALL),
         "line": dict(ID="2516:01ee", **WIRED, **SMALL), "line-dongle": dict(ID="2516:01f2", **DONGLE, **SMALL)}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE, VERSION, FPS, KEEPS, MARK = "", 3, 0, 2, True, 3


def report(*start):
    return "o", bytes([0, *start]).ljust(SIZE + 1, b"\0")


def command(what, data):
    """_SendCommand: the first report has 80 and how many there are, the others their number."""
    parts = [data[i:i + ROOM] for i in range(0, len(data), ROOM)]
    return [report(what, i or 0x80 | len(parts), *part) for i, part in enumerate(parts)]


def register(what, place, count, *data):
    return command(what, bytes([place & 255, place >> 8, count, 0, *data]))


def read(place):
    return register(2, place, 1)[0]


def write(place, *data):
    return register(1, place, len(data), *data)[0]


def answer(place, value, *more):
    return bytes([2, 0x81, place & 255, place >> 8, 1, 0, value, *more]).ljust(SIZE, b"\0")


def answers(profile, effect, profile_said=None, effect_said=None):
    mode = profile * PROFILE + MODE
    return [f"o {read(place)[1][:7].hex()} {said.hex()}" for place, said in (
        (ACTIVE, profile_said or answer(ACTIVE, profile, 0x5A)), (mode, effect_said or answer(mode, effect, 0x5A)))]


def opening(profile):
    return [read(ACTIVE), read(profile * PROFILE + MODE)]


def picture(rgb):
    """SetLeds: a place, the length and four bytes for each number of a light. A number without a key stays black."""
    row = bytearray(b"\0\0\0\xff" * LEDS)
    for place, key in enumerate(key for keys in KEYS for key in keys):
        if key != X:
            row[key * 4:key * 4 + 3] = rgb[place * 3:][:3]
    return command(0x0A, bytes([0, 0, LEDS * 4 & 255, LEDS * 4 >> 8]) + row)


def whole(profile):
    """The effect "custom", then its settings, then the colors."""
    settings = bytes([255, 255, 0x12, 0, 0, 0, 0, 0, 0, 6])[:EACH]
    return lambda rgb: [write(profile * PROFILE + MODE, CUSTOM), write(profile * PROFILE + CUSTOM * EACH, *settings)] + picture(rgb)


def frame(rgb):
    return whole(1)(rgb)


def part(light, rgb):
    """The reports when only this light changed: all colors."""
    return picture(rgb)


def closing(profile, effect):
    return [write(profile * PROFILE + MODE, effect)]


def valid(way, r):
    """Whether the source knows such a report for the lights of this keyboard."""
    r = bytes(r)
    if (way, r) in [read(ACTIVE), *(read(p * PROFILE + MODE) for p in range(4)), *(write(p * PROFILE + MODE, e) for p in range(4) for e in EFFECTS), *(whole(p)(bytes(LIGHTS * 3))[1] for p in range(4))]:
        return True
    many = len(picture(bytes(LIGHTS * 3)))
    if way != "o" or len(r) != SIZE + 1 or r[:2] != b"\0\x0a" or not (r[2] == 0x80 | many or 0 < r[2] < many):
        return False
    part = r[2] if r[2] < 0x80 else 0
    known = {key for keys in KEYS for key in keys}
    for i, byte in enumerate(r[3:], part * ROOM):
        led, color = divmod(i - 4, 4)
        fixed = 0 if i - part * ROOM >= ROOM or led >= LEDS else (0, 0, LEDS * 4 & 255, LEDS * 4 >> 8)[i] if i < 4 else 255 if color == 3 else None if led in known else 0
        if fixed is not None and byte != fixed:
            return False
    return True


def never():
    good = opening(1) + frame(bytes(range(1, 200)) * 3) + closing(1, 7)
    return [
        *[report(what, 0x81, ACTIVE & 255, ACTIVE >> 8, 1) for what in range(256) if what != 2],  # another command, and choosing another profile
        *[read(place) for place in range(0x400) if place != ACTIVE and place not in [p * PROFILE + MODE for p in range(4)]],
        *[write(place, 1) for place in range(0x400) if place not in [p * PROFILE + MODE for p in range(4)]],
        *[write(place, *whole(0)(bytes(LIGHTS * 3))[1][1][7:7 + EACH]) for place in range(0x400) if place not in [p * PROFILE + CUSTOM * EACH for p in range(4)]],
        *[write(MODE, effect) for effect in range(256) if effect not in EFFECTS], register(1, MODE, 2, CUSTOM)[0], register(2, ACTIVE, 2)[0], register(2, ACTIVE, 0)[0],
        *[report(0x0A, number) for number in range(256)], *[report(0x0A, 0x80 | len(good) - 5, 0, 0, size, 1) for size in range(0, 256, 5)],
        *[wrong for r in good for wrong in (*spoiled(r), ("o", r[1][1:]), ("o", r[1] + b"\0"), ("o", r[1][:20]), ("f", r[1]))],
        report(), report(0xFF), ("o", b""), ("f", b""), ("a", bytes(65))]


def choose(variant=""):
    """Switch this file to one of the keyboards."""
    globals().update(FORMS[variant])
    globals()["LIGHTS"] = sum(map(len, KEYS))
    globals().update(ANSWERS=answers(1, 7), OPENING=opening(1), CLOSING=closing(1, 7))
    globals().update(
        NEVER=never(), CRASHED=answers(1, CUSTOM), OTHERWISE={"answers": answers(1, 0), "frame": frame, "closing": closing(1, 0)},
        OTHERS=[(ID, RELEASE, 0), (ID, RELEASE, 1), (ID, RELEASE, 2)] + [(number, RELEASE, 3) for number in ("2516:0151", "2516:0067", "2516:003b", "1532:" + ID[5:])],
        WRONG_SIZES=[(DONGLE if SIZE == 64 else WIRED)["DESCRIPTOR"], DESCRIPTOR.replace(bytes([0x95, SIZE]), bytes([0x95, SIZE - 1])), DESCRIPTOR.replace(b"\x91\x02", b"\xb1\x02")],
        STRANGERS=[(answers(1, 7, profile_said=said), OPENING[:1]) for said in (  # no profile, not its answer, too short
            answer(ACTIVE, 4), answer(ACTIVE, 255), answer(ACTIVE + 1, 1), answer(MODE, 1), bytes([1]) + answer(ACTIVE, 1)[1:], bytes([2, 0x80]) + answer(ACTIVE, 1)[2:],
            answer(ACTIVE, 1)[:6])] + [
            (answers(1, 7, effect_said=said), OPENING) for said in (answer(PROFILE + MODE, 0x20), answer(PROFILE + MODE, 255), answer(MODE, 7), answer(PROFILE + MODE, 7)[:5])] + [
            (answers(1, 7)[:1], OPENING), (answers(1, 7)[1:], OPENING[:1])])
    globals().pop("CASES", None)
    if not variant:
        globals()["CASES"] = [{"name": f"profile {p}, effect {e}", "answers": answers(p, e), "outputs": [], "lights": LIGHTS, "opening": opening(p), "frame": whole(p), "closing": closing(p, e)}
                              for p in range(4) for e in (0, 5, 0x13, CUSTOM)]


choose()
