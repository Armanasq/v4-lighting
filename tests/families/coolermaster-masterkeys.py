"""What a Cooler Master MasterKeys Pro L or Pro S should get, written from the sources and not from native/coolermaster_masterkeys.c.

 libcmmk 7d33287d  src/libcmmk.c: cmmk_set_control_mode, cmmk_set_leds, transpose_reverse (a matrix to the numbers of the keys). src/mappings: ansi/pro_l.h,
                   ansi/pro_s.h, iso/pro_l.h; iso/pro_s.h is empty ("TODO!"). PROTOCOL.md: 41, c0 02; the answer to 41 repeats the question.
 OpenRGB a4d6ce27  CMKeyboardV1Controller.cpp: SetLEDControl, SetLeds. CMKeyboardAbstractController.cpp SendCommand: a 0 in front and 64 bytes.
                   CMKeyboardDevices.cpp lines 18 to 48: the same numbers of keys, for the Pro S with the two of the ISO model (89 and 100).

libcmmk hands over the 64 bytes without the 0; on the cable both are the same.
Chosen by this project and in neither source: GAP, FPS, whole frames only, manual control only with the first frame. RELEASE is unknown.
"""
X = -1  # no key
PRO_L = [
    [11, 22, 30, 25, 27, X, 7, 51, 57, 62, X, 86, 87, 83, 85, 79, 72, 0, 101, 109, 117, 119],
    [14, 15, 23, 31, 39, 38, 46, 47, 55, 63, 71, 70, 54, X, 81, 3, 1, 2, 100, 108, 116, 118],
    [9, 8, 16, 24, 32, 33, 41, 40, 48, 56, 64, 65, 49, X, 82, 94, 92, 88, 96, 104, 112, 110],
    [17, 10, 18, 26, 34, 35, 43, 42, 50, 58, 66, 67, 68, X, 84, X, X, X, 97, 105, 113, X],      # 68: ISO, left of Enter
    [73, 19, 12, 20, 28, 36, 37, 45, 44, 52, 60, 69, X, X, 74, X, 80, X, 98, 106, 114, 111],    # 19: ISO, right of the left Shift
    [6, 90, 75, X, X, X, 91, X, X, X, 77, 78, 61, X, 4, 95, 93, 5, 107, X, 115, X]]
PRO_S = [
    [96, 97, 98, 99, 104, X, 105, 106, 112, 113, X, 114, 67, 68, 69, 102, 103, 107],
    [0, 1, 8, 9, 16, 17, 24, 25, 32, 33, 40, 41, 48, X, 49, 56, 57, 64],
    [2, 3, 10, 11, 18, 19, 26, 27, 34, 35, 42, 43, 50, X, 51, 58, 59, 66],
    [4, 5, 12, 13, 20, 21, 28, 29, 36, 37, 44, 45, 89, X, 52, X, X, X],                         # 89 and 100: ISO, as above
    [6, 100, 7, 14, 15, 22, 23, 30, 31, 38, 39, 46, X, X, 47, X, 61, X],
    [91, 90, 92, X, X, X, 93, X, X, X, 94, 60, 95, X, 54, 63, 62, 70]]
FORMS = {"": dict(ID="2516:003b", KEYS=PRO_L), "s": dict(ID="2516:003c", KEYS=PRO_S)}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE, VERSION, GAP, FPS = "", 1, 0, 1, 20
# Made up, apart from page FF00 usage 1 of the plan: 64 bytes in and out, no report number.
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff007508954009028102954009039102c0")


def report(*start):
    return "o", bytes([0, *start]).ljust(65, b"\0")


# 41 repeats the question (PROTOCOL.md). What comes after colors is in no source; made up like that too.
ANSWERS = [f"o 0041{mode:02x} {bytes([0x41, mode]).ljust(64, bytes(1)).hex()}" for mode in (2, 0)] + [
    f"o 00c002{at:02x} {bytes([0xC0, 2, at]).ljust(64, bytes(1)).hex()}" for at in range(0, 16, 2)]
ANSWERS.append(f"o 000102 {bytes([5, 0, 0, 0, *b'1.02.00', 0]).ljust(64, bytes([255])).hex()}")  # PROTOCOL.md "05 00: Firmware Version"
OPENING, CLOSING = [report(1, 2)], [report(0x41, 0)]  # the version, as libcmmk's cmmk_get_firmware_version; firmware control


def colors(rgb):
    """The colors of 128 key numbers, 16 in a report. A number without a key stays black."""
    row = bytearray(128 * 3)
    for place, key in enumerate(key for keys in KEYS for key in keys):
        if key != X:
            row[key * 3:key * 3 + 3] = rgb[place * 3:][:3]
    return [report(0xC0, 2, i * 2, 0, *row[i * 48:][:48]) for i in range(8)]


def frame(rgb):
    """All reports for the first frame: manual control, then the colors."""
    return [report(0x41, 2)] + colors(rgb)


def part(light, rgb):
    """The reports when only this light changed: all colors."""
    return colors(rgb)


def choose(variant=""):
    """Switch this file to one of the keyboards."""
    globals().update(FORMS[variant])
    globals()["LIGHTS"] = sum(map(len, KEYS))
    globals()["OTHERS"] = [(ID, RELEASE, 0), (ID, RELEASE, 2)] + [(number, RELEASE, 1) for number in (
        "2516:0047", "2516:003a", "2516:003d", "2516:0067", "2516:0089", "2516:008d", "1532:" + ID[5:])]  # 0047 is the white Pro L
    # A color on a number without a key: the first and the last such number, and all.
    known = {key for keys in KEYS for key in keys}
    free = [key for key in range(128) if key not in known]
    globals()["NEVER"] = COMMANDS + [report(0xC0, 2, key // 16 * 2, 0, *bytes(key % 16 * 3), 1, 1, 1) for key in free] + [
        report(0xC0, 2, i * 2, 0, *[255] * 48) for i in range(8) if any(key // 16 == i for key in free)]


COMMANDS = [
    report(0x50, 0x55), report(0x50),  # save the profile in the keyboard
    report(0x51, 0, 0, 0, 1), report(0x51), report(0x51, 1), report(0x51, 0x28, 0, 0, 0), report(0x51, 0x28, 0, 0, 0x0A), report(0x51, 0x28, 0, 0, 0xFE), report(0x51, 0x29),
    report(0x51, 0x2C, 0, 0, 0, 0, 0, 255, 255, 255, 1, 1, 1), report(0x51, 0xA0, 1, 0, 0, 7), report(0x51, 0xA8), report(0x51, 0xA8, 2, 0, 1, 1, 1),  # profile and effects
    report(0x41, 1), report(0x41, 3), report(0x41, 4), report(0x41, 0xFF), report(0x41, 2, 1), report(0x41, 0, 1), report(0x41, 0, *bytes(61), 1),  # other control
    report(0x01, 3), report(0x40, 0x20), report(0x40), report(0x52), report(0x52, 0x28), report(0x52, 0x29), report(0x52, 0x2C), report(0x52, 0xA8),  # not needed
    report(0xC0, 0), report(0xC0, 0, 0, 0, 1, 1, 1), report(0xC0, 1, 1, 0, 11, 1, 1, 1), report(0xC0, 0xF0, 0, 0, 1), report(0xC0, 3),
    *[report(0xC0, 2, at) for at in (1, 3, 15, 16, 17, 18, 32, 255)], report(0xC0, 2, 0, 1), report(0xC0, 2, 0, 0, *bytes(48), 1), report(0xC0, 2, 0, 0, *bytes(59), 1),
    report(0), report(2), report(0xFF),
    ("o", report(0x41, 2)[1][:64]), ("o", report(0x41, 2)[1][1:]), ("o", report(0x41, 2)[1] + b"\0"), ("o", b"\1" + report(0x41, 2)[1][1:]), ("o", b"\0\x41\2"), ("o", b""),
    ("f", report(0x41, 2)[1]), ("f", bytes(65)), ("a", bytes(65)), ("a", bytes(9))]


def valid(way, r):
    """Whether the sources know such a report for the lights of this keyboard, apart from the lists above."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1] == 1:
        return (way, bytes(r)) == OPENING[0]
    if r[1] == 0x41:
        return r[2] in (0, 2) and not any(r[3:])
    if r[1] != 0xC0 or r[2] != 2 or r[3] % 2 or r[3] > 14 or r[4] or any(r[53:]):
        return False
    return all(any(r[3] * 8 + i in keys for keys in KEYS) for i in range(16) if any(r[5 + i * 3:][:3]))


choose()
