"""What a G915 TKL on a Logitech receiver should get, written from Logitech's documents and two programs and not from the driver.

Logitech x8081 v0: tables 4 to 7 (which zones there are), 8 (setIndividualRgbZones: zone, red, green, blue), 23 (frameEnd,
persistence 0). Logitech x8071 v4, tables 18 and 19 (manageSwControl), with the bytes of Solaar's rgb_power.py: SW_ACTIVE and
SW_RELEASE. OpenRGB RGBController_LogitechG915.cpp: the 95 keys, their zone numbers (DeviceUpdateLEDs), FF after a shorter
list (terminate_buffer). The feature numbers and the name: Solaar's dump of a 408E.
Logitech's draft of HID++ 2.0: every feature is looked up at the root (0), which tells its number and type, and then at the
feature set (1), which must tell the same. A type with 40 (hidden) or 20 (internal) is none of ours. iroot.rst: the root tells the version too.
"""
from v4.core.layout import USAGES

ID, RELEASE, INTERFACE, LIGHTS = "046d:c547", "0402", 2, 132
OTHERS = [("046d:c547", "0402", 0), ("046d:c547", "0402", 1), ("046d:c52b", "0402", 2), ("1532:c547", "0402", 2)]  # c52b: Unifying receiver
# hidpp_descriptor[] of Linux' hid-logitech-dj.c: short, long and DJ reports.
DESCRIPTOR = bytes.fromhex("0600ff0901a101851075089506150026ff000901810009019100c0" "0600ff0902a101851175089513150026ff000902810009029100c0"
                           "0600ff0904a10185207508950e150026ff0009418100094191008521951f150026ff000942810009429100c0")
# On radio 10 ms between reports, and between frames 20 ms for each report of the first: 24 for 95 zones and the end, so 500 ms.
GAP, FPS, MARK, VERSION = 10, 2, 5, 0
# Zone -> light in the grid of 6 x 22. OpenRGB: keys are HID usage - 3, modifiers usage - 78 (hex), logo D2, media keys and brightness as listed.
PLACE = {usage - (0x78 if usage >= 0xE0 else 3): at for usage, at in USAGES.items() if usage <= 0x52 or usage in (0x64, 0x65) or usage >= 0xE0}
# No place of their own: ISO Enter, ISO Shift, logo, brightness, previous, play, next, mute. This project's choice.
PLACE |= {0x2F: (3, 14), 0x61: (4, 3), 0xD2: (0, 1), 0x99: (0, 7), 0x9E: (0, 11), 0x9B: (0, 12), 0x9D: (0, 13), 0x9C: (0, 14)}
LIGHT = {zone: row * 22 + column for zone, (row, column) in sorted(PLACE.items())}
THERE = {*LIGHT, 0, 100, 200, 255}  # 100 and 200: known to nobody. 0 and 255 are no zones, but x8081 lets devices report them


def say(feature, function, *data):
    """A long report to device 1 on the receiver, software id 5."""
    return "o", bytes([0x11, 1, feature, function << 4 | 5, *data]).ljust(20, b"\0")


def answer(question, *data):
    """The same first four bytes, then the data."""
    return f"o {question[1].hex()} {(question[1][:4] + bytes(data)).ljust(20, bytes(1)).hex()}"


def feature(id, number, version=0, kind=0):
    """The two questions for a feature, and the two answers: number, type, version; and id, type."""
    first, second = say(0, 0, *id.to_bytes(2, "big")), say(1, 1, number)
    return [first, second], [answer(first, number, kind, version), answer(second, *id.to_bytes(2, "big"), kind)]


NAME, RGB, KEYS = 3, 10, 11
SET, CALLED, LIT, EACH = feature(1, 1), feature(5, NAME), feature(0x8071, RGB), feature(0x8081, KEYS, 2)
TITLE = say(NAME, 1, 0)
PAGES = [(say(KEYS, 0, 0, page), (0, page, *(sum((page * 112 + byte * 8 + bit in THERE) << bit for bit in range(8)) for byte in range(14)))) for page in range(3)]
OPENING = [*SET[0], *CALLED[0], TITLE, *LIT[0], *EACH[0], *(question for question, _ in PAGES)]
TAKE, GIVE, END = say(RGB, 5, 1, 3, 4), say(RGB, 5, 1, 0, 0), say(KEYS, 7)
CLOSING = [GIVE]
ANSWERS = [*SET[1], *CALLED[1], answer(TITLE, *b"G915 TKL LIGHTSP"), *LIT[1], *EACH[1], *(answer(question, *said) for question, said in PAGES),
           answer(TAKE, 1, 3, 4), answer(GIVE, 1), answer(END), "o 11010b15 11010b15" + "00" * 16]
# Answers that make it another device: the feature set isn't number 1, or names another feature or type; 8071 and 8081 swapped by the root;
# one of them not there or hidden; another name. With these nothing more is asked, and nothing of the feature itself.
STRANGERS = [([answer(SET[0][0], 2), *ANSWERS], OPENING[:1]), ([answer(SET[0][1], 0, 3), *ANSWERS], OPENING[:2]),
             ([answer(TITLE, *b"G915 X LIGHTSPEE"), *ANSWERS], OPENING[:5]), ([answer(LIT[0][0]), *ANSWERS], OPENING[:6]),
             ([answer(LIT[0][0], KEYS), answer(EACH[0][0], RGB, 0, 2), *ANSWERS], [*OPENING[:6], say(1, 1, KEYS)]),
             ([answer(EACH[0][1], 0x80, 0x80), *ANSWERS], OPENING[:9]), ([answer(EACH[0][1], 0x80, 0x81, 0x40), *ANSWERS], OPENING[:9]),
             ([*feature(0x8071, RGB, 0, 0x60)[1], *ANSWERS], OPENING[:7]), ([*feature(0x8081, KEYS, 2, 0x20)[1], *ANSWERS], OPENING[:9])]


def zones(some, rgb):
    """Up to 4 zones in a report, each with its color; FF ends a shorter list."""
    lists = [some[i:i + 4] for i in range(0, len(some), 4)]
    return [say(KEYS, 1, *(v for zone in four for v in (zone, *rgb[LIGHT[zone] * 3:][:3])), *[255] * (len(four) < 4)) for four in lists]


def frame(rgb):
    """All reports for a whole frame of 6 x 22 x RGB."""
    return [TAKE, *zones(list(LIGHT), rgb), END]


def part(light, rgb):
    """The reports when only this light changed. Light 88 is where a larger keyboard has G4: nothing on a TKL."""
    reports = zones([zone for zone, its in LIGHT.items() if its == light], rgb)
    return reports and [*reports, END]


def changed(report, at, *values):
    return [("o", report[1][:at] + bytes([value]) + report[1][at + 1:]) for value in values]


FOUR, ONE = zones([1, 2, 3, 4], bytes(396))[0], zones([1], bytes(396))[0]
NEVER = [
    *changed(END, 4, 1, 2, 255), *(r for at in range(5, 20) for r in changed(END, at, 1)),   # stored, or a frame for later
    *(r for at in (4, 8, 12, 16) for r in changed(FOUR, at, 0, 80, 96, 99, 100, 180, 184, 200, 254)),  # zones it doesn't have or nobody knows
    *changed(FOUR, 4, 255), *changed(ONE, 8, 0, 100), *(r for at in range(9, 20) for r in changed(ONE, at, 1)),
    *changed(TAKE, 4, 0, 2), *changed(TAKE, 5, 0, 1, 2, 7), *changed(TAKE, 6, 0, 1, 2, 5, 6, 7), *changed(TAKE, 7, 1), *changed(GIVE, 6, 4),
    # 8071: effects in RAM (1), in EEPROM (2) or both, for all or one; patterns, stored settings, other functions, power
    *(say(RGB, 1, cluster, effect, 9, 9, 9, 2, 0, 0, 0, 0, 0, 0, stored) for cluster in (0, 1, 255) for effect in (0, 1, 2, 4) for stored in (0, 1, 2, 3)),
    *(say(RGB, function, *data) for function in (0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 15) for data in ((), (1, 0, 1), (1, 3), (255, 255))),
    *(say(KEYS, function, 1, 2, 9, 9, 9) for function in (0, 2, 3, 4, 5, 6, 8, 9, 15)), say(KEYS, 0, 0, 3), say(KEYS, 0, 1, 0), say(KEYS, 0, 0, 0, 1),
    *(say(0, 0, *feature) for feature in ((0, 3), (0, 7), (0, 0xC2), (0, 0xD0), (0x81, 0), (0x81, 1), (0x18, 2), (0x18, 0x14), (0x45, 0x22), (0x80, 0x70), (0, 0))), say(0, 1),
    *(say(1, function, 1) for function in range(16) if function != 1), say(1, 1), say(1, 1, 0, 4), say(1, 1, 4, 1), say(1, 1, 4, 0, 1),  # feature set
    say(NAME, 0), say(NAME, 1, 16), say(NAME, 2),
    say(8, 1, 1), say(15, 1, 0x53), say(15, 3), say(20, 2, 0, 50), say(21, 1, 2), say(21, 1, 1), say(23, 1, 1), say(24, 0), say(25, 0),  # host, keys off, profiles, DFU, reset
    *(say(feature, function, 1) for feature in (2, 4, 5, 6, 7, 8, 9, *range(12, 37), 255) for function in (0, 1, 2, 3, 5, 7)),
    *(r for report in (FOUR, TAKE, GIVE, END, *OPENING[:2]) for r in changed(report, 1, 0, 2, 6, 255)),  # another device, or the receiver itself
    *(r for report in (FOUR, TAKE, END, OPENING[1]) for low in (0, 1, 7, 8, 10, 11, 13, 15) for r in changed(report, 3, report[1][3] & 0xF0 | low)),  # software id
    *(("o", report[1][:size]) for report in (FOUR, END) for size in (0, 1, 7, 19)), ("o", FOUR[1] + b"\0"), ("o", FOUR[1] + bytes(44)),
    *(("o", b"\x12" + FOUR[1][1:] + bytes(more)) for more in (0, 44)), *(("o", b"\x10" + r[1][1:7]) for r in (FOUR, TAKE, GIVE, END, OPENING[1])),
    # HID++ 1.0: registers of the receiver, among them pairing (B2) and the pairing table (B5). DJ reports 20 and 21.
    *(("o", bytes([0x10, 0xFF, sub, *more, 0])) for sub in (0x80, 0x81, 0x82, 0x83) for more in ((0, 0, 1), (2, 2, 0), (0xB2, 1, 0), (0xB2, 3, 1), (0xB5, 3, 0))),
    *(("o", bytes([0x11, 0xFF, sub, 0xB5, 3]).ljust(20, b"\0")) for sub in (0x80, 0x81, 0x82, 0x83)),
    ("o", bytes([0x20, 0xFF, 0x80, 0x3F]).ljust(15, b"\0")), ("o", bytes([0x21, 1]).ljust(32, b"\0")), ("f", FOUR[1]), ("a", FOUR[1])]


def valid(way, r):
    """Whether such a report may go out to this keyboard: a question of the opening, one for a feature by its number, who
    owns the lights, the end of a frame, or 1 to 4 of its known zones, ascending, with nothing but FF behind a shorter list."""
    if (way, r) in OPENING + [TAKE, GIVE, END] or way == "o" and len(r) == 20 and r[:4] == b"\x11\x01\x01\x15" and r[4] and not any(r[5:]):
        return True
    if way != "o" or len(r) != 20 or r[:4] != b"\x11\x01\x0b\x15":
        return False
    count = next((i for i in range(4) if r[4 + 4 * i] == 255), 4)
    some = list(r[4:4 + 4 * count:4])
    return count > 0 and all(zone in LIGHT for zone in some) and some == sorted(set(some)) and not any(r[5 + 4 * count:])
