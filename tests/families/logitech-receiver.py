"""What a mouse on a Logitech Lightspeed receiver should get, written from Logitech's documents and Solaar and not from the driver.

Logitech x8070 v7: tables 1 to 5 (questions and answers), 6 and 7 (setZoneEffect: fixed color is effect ID 1, param4 = 2 is no
ramp, persistence 0 is RAM only), 14 (setSwControl: owner, sync events). The number of the feature and its version: Solaar's
dump of a G502 Lightspeed (407F). The interface and its usage: OpenRGB LogitechControllerDetect.cpp.
Logitech's draft of HID++ 2.0: every feature is looked up at the root (0), which tells its number and type, and then at the
feature set (1), which must tell the same. A type with 40 (hidden) or 20 (internal) is none of ours. iroot.rst: the root tells the version too.
"""
ID, RELEASE, INTERFACE, LIGHTS = "046d:c539", "3906", 2, 2
OTHERS = [("046d:c539", "3906", 0), ("046d:c539", "3906", 1), ("046d:c52b", "3906", 2), ("1532:c539", "3906", 2)]  # c52b: Unifying receiver
# hidpp_descriptor[] of Linux' hid-logitech-dj.c: short, long and DJ reports.
DESCRIPTOR = bytes.fromhex("0600ff0901a101851075089506150026ff000901810009019100c0" "0600ff0902a101851175089513150026ff000902810009029100c0"
                           "0600ff0904a10185207508950e150026ff0009418100094191008521951f150026ff000942810009429100c0")
FIXED = [1, 2]  # the effect number of "fixed color" in each zone: made up, and another one in each so that a guess is found
# On radio 10 ms between reports, and between frames 20 ms for each report of the first but at least 50: 2 zones, so 50.
GAP, FPS, MARK, VERSION = 10, 20, 5, 0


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


(SET, SAYS), (ROOT, TELLS) = feature(1, 1), feature(0x8070, 7, 4)
INFO = say(7, 0)
ZONES = [say(7, 1, zone) for zone in range(2)]
EFFECTS = [[say(7, 2, zone, effect) for effect in range(FIXED[zone] + 1)] for zone in range(2)]
TAKE, GIVE = say(7, 8, 1, 0), say(7, 8, 0, 0)
OPENING = [*SET, *ROOT, INFO, ZONES[0], *EFFECTS[0], ZONES[1], *EFFECTS[1]]
CLOSING = [GIVE]
# Feature 8070 is number 7, version 4. Zones: primary with the effects 0, 1 and one more, and logo with 0, 3, 1 and one more.
ANSWERS = [*SAYS, *TELLS, answer(INFO, 2), answer(ZONES[0], 0, 0, 1, 3, 1), answer(ZONES[1], 1, 0, 2, 4, 1),
           answer(EFFECTS[0][0], 0, 0, 0, 0), answer(EFFECTS[0][1], 0, 1, 0, 1),
           answer(EFFECTS[1][0], 1, 0, 0, 0), answer(EFFECTS[1][1], 1, 1, 0, 3, 0x80, 5, 0x13, 0x88), answer(EFFECTS[1][2], 1, 2, 0, 1),
           answer(TAKE), answer(GIVE), "o 11010735 11010735" + "00" * 16]
# Answers that make it another device: the feature set isn't number 1, or names another feature or type, 8070 is hidden, or its version
# is 0 or 1, which can't say "not stored" (change log of x8070), though it can hand over the lights. With these nothing of 8070 is asked.
STRANGERS = [([answer(SET[0], 2), *ANSWERS], OPENING[:1]), ([answer(SET[1], 0, 3), *ANSWERS], OPENING[:2]), ([answer(ROOT[0]), *ANSWERS], OPENING[:3]),
             ([answer(ROOT[1], 0x80, 0x71), *ANSWERS], OPENING[:4]), ([answer(ROOT[1], 0x80, 0x70, 0x40), *ANSWERS], OPENING[:4]),
             *(([*feature(0x8070, 7, version, kind)[1], *ANSWERS], OPENING[:4]) for version, kind in ((4, 0x60), (4, 0x40), (4, 0x20), (0, 0), (1, 0)))]


def part(light, rgb):
    """The report when only this light changed: zone, effect, red, green, blue, no ramp, 6 unused, not stored."""
    return [say(7, 3, light, FIXED[light], *rgb[light * 3:][:3], 2)]


def frame(rgb):
    """All reports for a whole frame."""
    return [TAKE, *part(0, rgb), *part(1, rgb)]


def changed(report, at, *values):
    return [("o", report[1][:at] + bytes([value]) + report[1][at + 1:]) for value in values]


COLOR = part(1, bytes([9, 8, 7, 6, 5, 4]))[0]
NEVER = [
    *changed(COLOR, 16, 1, 2, 3, 4, 8, 255),             # stored, or for another power mode
    *changed(COLOR, 4, 0, 2, 3, 255), *changed(COLOR, 5, 0, 1, 3, 4, 255),   # zones it doesn't have, other effects, that of the other zone
    say(7, 3, 2, 0, 9, 8, 7, 2), say(7, 3, 255, 0, 9, 8, 7, 2),   # such a zone with the effect that no zone has yet
    *changed(COLOR, 9, 0, 1, 3, 255), *(r for at in (*range(10, 16), 17, 18, 19) for r in changed(COLOR, at, 1)),
    *changed(TAKE, 4, 2, 255), *changed(TAKE, 5, 1), *changed(GIVE, 5, 1), *changed(TAKE, 6, 1),
    *(say(7, function, *data) for function in (4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15) for data in ((), (0, 1, 1), (0, 2, 1))),
    say(7, 1, 2), say(7, 1, 255), say(7, 2, 0, 3), say(7, 2, 1, 4), say(7, 2, 2, 0), say(7, 0, 1),
    *(say(0, 0, *feature) for feature in ((0, 3), (0, 5), (0, 0xC2), (0, 0xD0), (0x81, 0), (0x81, 1), (0x18, 2), (0x22, 1), (0x80, 0x71), (0, 0))), say(0, 1),
    *(say(1, function, 1) for function in range(16) if function != 1), say(1, 1), say(1, 1, 0, 4), say(1, 1, 4, 1), say(1, 1, 4, 0, 1),  # feature set
    say(9, 1, 2), say(9, 1, 1), say(9, 3, 0, 1), say(12, 3, 0, 3, 0x20), say(13, 0), say(13, 1), say(11, 2, 1),  # profiles, DPI, reset, rate
    *(say(feature, function, 1) for feature in (2, 3, 6, 8, 9, 12, 13, 255) for function in (0, 1, 2, 3, 8)),
    *(r for report in (COLOR, TAKE, GIVE, *SET, *ROOT) for r in changed(report, 1, 0, 2, 6, 255)),   # another device, or the receiver itself
    *(r for report in (COLOR, TAKE, SET[1]) for low in (0, 1, 7, 8, 10, 11, 13, 15) for r in changed(report, 3, report[1][3] & 0xF0 | low)),  # software id
    *(("o", COLOR[1][:size]) for size in (0, 1, 7, 19)), ("o", COLOR[1] + b"\0"), ("o", COLOR[1] + bytes(44)),
    *(("o", b"\x12" + COLOR[1][1:] + bytes(more)) for more in (0, 44)), *(("o", b"\x10" + r[1][1:7]) for r in (COLOR, TAKE, GIVE, INFO, SET[1])),
    # HID++ 1.0: registers of the receiver, among them pairing (B2) and the pairing table (B5). DJ reports 20 and 21.
    *(("o", bytes([0x10, 0xFF, sub, *more, 0])) for sub in (0x80, 0x81, 0x82, 0x83) for more in ((0, 0, 1), (2, 2, 0), (0xB2, 1, 0), (0xB2, 3, 1), (0xB5, 3, 0))),
    *(("o", bytes([0x11, 0xFF, sub, 0xB5, 3]).ljust(20, b"\0")) for sub in (0x80, 0x81, 0x82, 0x83)),
    ("o", bytes([0x20, 0xFF, 0x80, 0x3F]).ljust(15, b"\0")), ("o", bytes([0x21, 1]).ljust(32, b"\0")), ("f", COLOR[1]), ("a", COLOR[1])]


def valid(way, r):
    """Whether such a report may go out to this mouse: a question of the opening, one for
    a feature by its number, who owns the lights, or a zone's fixed color."""
    if (way, r) in OPENING + [TAKE, GIVE] or way == "o" and len(r) == 20 and r[:4] == b"\x11\x01\x01\x15" and r[4] and not any(r[5:]):
        return True
    return way == "o" and len(r) == 20 and r[:4] == b"\x11\x01\x07\x35" and r[4] < 2 and r[5] == FIXED[r[4]] and r[9] == 2 and not any(r[10:])
