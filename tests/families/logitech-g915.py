"""What a G915 TKL on a Logitech receiver should get, written from Logitech's documents and two programs and not from the driver.

Logitech x8081 v0: tables 4 to 7 (which zones there are), 8 (setIndividualRgbZones: zone, red, green, blue), 23 (frameEnd,
persistence 0). Logitech x8071 v4, tables 18 and 19 (manageSwControl), with the bytes of Solaar's rgb_power.py: SW_ACTIVE and
SW_RELEASE. OpenRGB RGBController_LogitechG915.cpp: the 95 keys, their zone numbers (DeviceUpdateLEDs), FF after a shorter
list (terminate_buffer). The feature numbers and the name: Solaar's dump of a 408E.
"""
from v4.core.layout import USAGES

ID, RELEASE, INTERFACE, LIGHTS = "046d:c547", "0402", 2, 132
OTHERS = [("046d:c547", "0402", 0), ("046d:c547", "0402", 1), ("046d:c52b", "0402", 2), ("1532:c547", "0402", 2)]  # c52b: Unifying receiver
# hidpp_descriptor[] of Linux' hid-logitech-dj.c: short, long and DJ reports.
DESCRIPTOR = bytes.fromhex("0600ff0901a101851075089506150026ff000901810009019100c0" "0600ff0902a101851175089513150026ff000902810009029100c0"
                           "0600ff0904a10185207508950e150026ff0009418100094191008521951f150026ff000942810009429100c0")
GAP, FPS, MARK, VERSION = 1, 20, 5, 0
# Zone -> light in the grid of 6 x 22. OpenRGB: keys are HID usage - 3, modifiers usage - 78 (hex), logo D2, media keys and brightness as listed.
PLACE = {usage - (0x78 if usage >= 0xE0 else 3): at for usage, at in USAGES.items() if usage <= 0x52 or usage in (0x64, 0x65) or usage >= 0xE0}
# No place of their own: ISO Enter, ISO Shift, logo, brightness, previous, play, next, mute. This project's choice.
PLACE |= {0x2F: (3, 14), 0x61: (4, 3), 0xD2: (0, 1), 0x99: (0, 7), 0x9E: (0, 11), 0x9B: (0, 12), 0x9D: (0, 13), 0x9C: (0, 14)}
LIGHT = {zone: row * 22 + column for zone, (row, column) in sorted(PLACE.items())}
THERE = {*LIGHT, 0, 100, 200, 255}  # 100 and 200: known to nobody. 0 and 255 are no zones, but x8081 lets devices report them


def say(feature, function, *data):
    """A long report to device 1 on the receiver, software id D."""
    return "o", bytes([0x11, 1, feature, function << 4 | 0xD, *data]).ljust(20, b"\0")


def answer(question, *data):
    """The same first four bytes, then the data."""
    return f"o {question[1].hex()} {(question[1][:4] + bytes(data)).ljust(20, bytes(1)).hex()}"


NAME, RGB, KEYS = 3, 10, 11
ASKED = [(say(0, 0, 0, 5), (NAME,)), (say(NAME, 1, 0), b"G915 TKL LIGHTSP"), (say(0, 0, 0x80, 0x71), (RGB,)), (say(0, 0, 0x80, 0x81), (KEYS, 0, 2)),
         *((say(KEYS, 0, 0, page), (0, page, *(sum((page * 112 + byte * 8 + bit in THERE) << bit for bit in range(8)) for byte in range(14)))) for page in range(3))]
OPENING = [question for question, _ in ASKED]
TAKE, GIVE, END = say(RGB, 5, 1, 3, 4), say(RGB, 5, 1, 0, 0), say(KEYS, 7)
CLOSING = [GIVE]
ANSWERS = [*(answer(question, *said) for question, said in ASKED), answer(TAKE, 1, 3, 4), answer(GIVE, 1), answer(END), "o 11010b1d 11010b1d" + "00" * 16]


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
    *(say(0, 0, *feature) for feature in ((0, 0xC2), (0, 0xD0), (0x81, 0), (0x81, 1), (0x18, 2), (0x18, 0x14), (0x45, 0x22), (0x80, 0x70), (0, 0))), say(0, 1),
    say(NAME, 0), say(NAME, 1, 16), say(NAME, 2),
    say(8, 1, 1), say(15, 1, 0x53), say(15, 3), say(20, 2, 0, 50), say(21, 1, 2), say(21, 1, 1), say(23, 1, 1), say(24, 0), say(25, 0),  # host, keys off, profiles, DFU, reset
    *(say(feature, function, 1) for feature in (1, 2, 4, 5, 6, 7, 8, 9, *range(12, 37), 255) for function in (0, 1, 2, 3, 5, 7)),
    *(r for report in (FOUR, TAKE, GIVE, END, OPENING[0]) for r in changed(report, 1, 0, 2, 6, 255)),  # another device, or the receiver itself
    *(r for report in (FOUR, TAKE, END) for low in (0, 1, 8, 14, 15) for r in changed(report, 3, report[1][3] & 0xF0 | low)),  # software id
    *(("o", report[1][:size]) for report in (FOUR, END) for size in (0, 1, 7, 19)), ("o", FOUR[1] + b"\0"), ("o", FOUR[1] + bytes(44)),
    *(("o", b"\x12" + FOUR[1][1:] + bytes(more)) for more in (0, 44)), *(("o", b"\x10" + r[1][1:7]) for r in (FOUR, TAKE, GIVE, END, OPENING[1])),
    # HID++ 1.0: registers of the receiver, among them pairing (B2) and the pairing table (B5). DJ reports 20 and 21.
    *(("o", bytes([0x10, 0xFF, sub, *more, 0])) for sub in (0x80, 0x81, 0x82, 0x83) for more in ((0, 0, 1), (2, 2, 0), (0xB2, 1, 0), (0xB2, 3, 1), (0xB5, 3, 0))),
    *(("o", bytes([0x11, 0xFF, sub, 0xB5, 3]).ljust(20, b"\0")) for sub in (0x80, 0x81, 0x82, 0x83)),
    ("o", bytes([0x20, 0xFF, 0x80, 0x3F]).ljust(15, b"\0")), ("o", bytes([0x21, 1]).ljust(32, b"\0")), ("f", FOUR[1]), ("a", FOUR[1])]


def valid(way, r):
    """Whether such a report may go out to this keyboard: a question of the opening, who owns the lights, the end of a frame,
    or 1 to 4 of its known zones, ascending, with nothing but FF behind a shorter list."""
    if (way, r) in OPENING + [TAKE, GIVE, END]:
        return True
    if way != "o" or len(r) != 20 or r[:4] != b"\x11\x01\x0b\x1d":
        return False
    count = next((i for i in range(4) if r[4 + 4 * i] == 255), 4)
    some = list(r[4:4 + 4 * count:4])
    return count > 0 and all(zone in LIGHT for zone in some) and some == sorted(set(some)) and not any(r[5 + 4 * count:])
