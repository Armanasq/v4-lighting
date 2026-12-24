"""What an NZXT Smart Device V2 (2006) should get, written from the sources and not from native/nzxt_hue2.c.

OpenRGB a4d6ce27: NZXTHue2Controller.cpp (its "legacy" protocol), NZXTHue2Devices.cpp, RGBController_NZXTHue2.cpp. liquidctl 292dc561: smart_device.py.
"""
ID, RELEASE, INTERFACE = "1e71:2006", "", 0
LEDS = [36, 8]  # of the accessories below
LIGHTS = sum(LEDS)
OTHERS = [("1e71:2006", "", 1), ("1e71:2006", "", 2), ("1e71:1714", "", 0), ("0b05:2006", "", 0)]
# Made up, apart from the report numbers and the 64 bytes of each: to the device 10, 20, 22, 28, 60, 62, from it 11, 21, 67.
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff007508953f") + b"".join(
    bytes([0x85, number, 9, 1, 0x91 if number in (0x10, 0x20, 0x22, 0x28, 0x60, 0x62) else 0x81, 2])
    for number in (0x10, 0x11, 0x20, 0x21, 0x22, 0x28, 0x60, 0x62, 0x67)) + b"\xc0"


def report(*start):
    return "o", bytes(start).ljust(64, b"\0")


# Made up, as liquidctl's simulated ones are empty: version 1.13.2 at 11, 12, 13; two channels at 0E and six accessories for each
# from 0F: three strips of 10 LEDs (04) and one of 6 (06), and one fan Aer 2 with 8 (0B).
ANSWERS = [
    "o 1001 " + (bytes([0x11, 1]) + bytes(15) + bytes([1, 13, 2])).ljust(64, b"\0").hex(),
    "o 2003 " + (bytes([0x21, 3]) + bytes(12) + bytes([2, 4, 4, 4, 6, 0, 0, 0x0B])).ljust(64, b"\0").hex()]
OPENING = [report(0x10, 1), report(0x20, 3)]
# "Spectrum" (2), called Rainbow Wave there: normal speed (2), moving, direction 0, no colors.
CLOSING = [report(0x28, 3, 1 << channel, 0x28, 2, 2, 1, 0, 0) for channel in range(2)]
VERSION = 0x010D
GAP, FPS = 1, 20  # chosen by this project


def shows(bits):
    return report(0x22, 0xA0, bits, 0, 1, 0, 0, 0x28, 0, 0, 0x80, 0, 0x32, 0, 0, 1)


def channels(rgb):
    """The reports of each channel: 20 lights in a report as green, red, blue, the second report only if there are more; then show."""
    grb = bytes(rgb[at + i] for at in range(0, len(rgb), 3) for i in (1, 0, 2))
    found, first = [], 0
    for channel, count in enumerate(LEDS):
        colors = grb[first * 3:][:count * 3]
        found.append([report(0x22, 0x10 | at // 20, 1 << channel, 0, *colors[at * 3:][:60]) for at in range(0, count, 20)] + [shows(1 << channel)])
        first += count
    return found


def frame(rgb):
    """All reports for a whole frame."""
    return sum(channels(rgb), [])


def part(light, rgb):
    """The reports when only this light changed."""
    return channels(rgb)[light >= LEDS[0]]


NEVER = [
    report(0x62, 1, 1, 50), report(0x62, 1, 2, 0, 50), report(0x62, 1, 4, 0, 0, 50), report(0x62, 1, 7, 100, 100, 100), report(0x62),  # fans
    report(0x60, 2, 1, 0xE8, 1, 1, 0xE8, 1), report(0x60, 2), report(0x60, 3), report(0x60),  # what it reports of the fans
    report(0x22, 0x10, 4, 0), report(0x22, 0x10, 0, 0), report(0x22, 0x10, 0x80, 0), report(0x22, 0x10, 3, 0), report(0x22, 0x11, 3, 0),  # channels
    shows(4), shows(3), shows(0), report(0x28, 3, 4, 0x28, 2, 2, 1), report(0x28, 3, 3, 0x28, 2, 2, 1), report(0x28, 3, 0, 0x28, 2, 2, 1),
    report(0x22, 0x12, 1, 0), report(0x22, 0x10, 1, 1), report(0x22, 0xA0, 1), report(0x22, 0xA1, 1, 0, 1, 0, 0, 0x28, 0, 0, 0x80, 0, 0x32, 0, 0, 1),
    report(0x28, 3, 1, 0x28, 0x0A, 2, 1), report(0x28, 3, 1, 0x28, 0x0E, 2, 1), report(0x28, 3, 1, 0x28, 0x11, 2, 1), report(0x28, 3, 1, 0x28, 0xFF, 2, 1),
    report(0x28, 3, 1, 0x28, 2, 5, 1), report(0x28, 3, 1, 0x28, 2, 2, 1, 2), report(0x28, 3, 1, 0x28, 1, 2, 1, 0, 9), report(0x28, 4, 1, 0x28, 2, 2, 1),
    report(0x22, 0x20, 1, 0, 4, 0x39, 0, 1), report(0x22, 3, 1, 8),  # liquidctl's "wings"
    report(0x2A, 4, 1, 1, 2, 0xFA), report(0x26, 0x14, 1, 1), report(0x26, 6, 1, 0, 1), report(0x26, 4, 1),  # for newer products
    report(0x10, 2), report(0x20, 1), report(0x20, 3, 1), report(0x10, 1, 1), report(0x11, 1), report(0x21, 3), report(0x67, 2), report(0),
    ("o", OPENING[0][1][:63]), ("o", OPENING[0][1] + b"\0"), ("o", OPENING[0][1].ljust(512, b"\0")), ("o", b"\0" + OPENING[0][1]), ("o", b""),
    ("f", OPENING[0][1]), ("a", OPENING[0][1])]
COLORS = {0: (1, 1), 1: (1, 8), 2: (0, 0), 3: (1, 1), 4: (1, 8), 5: (1, 2), 6: (1, 8), 7: (1, 8), 8: (1, 8), 9: (1, 1), 11: (0, 0), 12: (0, 0), 13: (0, 0)}


def valid(way, r):
    """Whether OpenRGB knows such a report for this product, apart from the driver's own list."""
    if way != "o" or len(r) != 64:
        return False
    if (r[0], r[1]) in ((0x10, 1), (0x20, 3)):
        return not any(r[2:])
    if r[2] not in (1, 2):
        return False
    if r[0] == 0x22:  # behind the last LED of a channel there can be anything
        return r[1] in (0x10, 0x11) and not r[3] or r == shows(r[2])[1]
    few, most = COLORS.get(r[4], (1, 0))  # how many colors each effect takes
    return r[0] == 0x28 and r[1] == 3 and r[3] == 0x28 and r[5] <= 4 and r[6] == 1 and r[7] <= 1 and few <= r[8] <= most and not any(r[9 + r[8] * 3 + (r[8] > 0):]) and not r[9]
