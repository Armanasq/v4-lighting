"""What an NZXT Smart Device V2 (2006) should get, written from the sources and not from native/nzxt_hue2.c.

OpenRGB a4d6ce27: NZXTHue2Controller.cpp (its "legacy" protocol), NZXTHue2Devices.cpp, RGBController_NZXTHue2.cpp. liquidctl 292dc561: smart_device.py.

Two variants with 3 channels: "x3" is a Kraken X53, X63 or X73 (2007, and 2014 with an RGB fan), whose channels are the header, the ring and the logo;
"2012" is an RGB Controller (2012, 2021). Questions, colors and what shows them are the same (NZXTHue2Devices.cpp; liquidctl: kraken3.py and
Nzxt2023RgbController). Closing is SendEffect2023() of NZXTHue2Controller.cpp. The sources differ, and OpenRGB's bytes stand here:
 - OpenRGB uses that message for the Kraken, but for 2012 and 2021 the older 28 03; that these take 2A 04 is from liquidctl (_write_colors), byte for byte the same.
 - For the Kraken liquidctl has 1 color (black) at 38 and 28, 08 or 01 at 3A by channel, OpenRGB 0 colors and always 08.
 - liquidctl shows colors with 08 at 7, OpenRGB with 28, and liquidctl fills up to 40 lights in two reports.
Not in the sources: a channel without lights gets nothing.
"""
from types import SimpleNamespace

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
        if not count:
            found.append([])
            continue
        colors = grb[first * 3:][:count * 3]
        found.append([report(0x22, 0x10 | at // 20, 1 << channel, 0, *colors[at * 3:][:60]) for at in range(0, count, 20)] + [shows(1 << channel)])
        first += count
    return found


def frame(rgb):
    """All reports for a whole frame."""
    return sum(channels(rgb), [])


def part(light, rgb):
    """The reports when only this light changed."""
    return channels(rgb)[next(i for i in range(len(LEDS)) if light < sum(LEDS[:i + 1]))]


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
    if r[2] not in [1 << channel for channel, count in enumerate(LEDS) if count]:
        return False
    if r[0] == 0x22:  # behind the last LED of a channel there can be anything
        return r[1] in (0x10, 0x11) and not r[3] or r == shows(r[2])[1]
    if len(LEDS) == 3 and r[0] != 0x22:
        return r == wave(r[2])[1]
    few, most = COLORS.get(r[4], (1, 0))  # how many colors each effect takes
    return r[0] == 0x28 and r[1] == 3 and r[3] == 0x28 and r[5] <= 4 and r[6] == 1 and r[7] <= 1 and few <= r[8] <= most and not any(r[9 + r[8] * 3 + (r[8] > 0):]) and not r[9]


def wave(bits):
    """SendEffect2023 with "Spectrum" (2) at normal speed (FA 00), direction 0, no colors: 08 at 3A, 3 at 3B."""
    return report(0x2A, 4, bits, bits, 2, 0xFA, 0, *bytes(0x3A - 7), 8, 3)


# By hand from SendEffect2023, SendDirect and SendApply.
assert wave(4)[1].hex() == "2a04040402fa00" + "00" * 51 + "0803" + "00" * 4
assert shows(4)[1].hex() == "22a00400010000280000800032000001" + "00" * 48

VARIANTS = "x3", "2012"
DEFAULT = {name: globals()[name] for name in ("ID", "LEDS", "LIGHTS", "OTHERS", "DESCRIPTOR", "ANSWERS", "CLOSING", "NEVER")}
FORMS = {  # the accessories on each channel, and their LEDs
    "x3": dict(ID="1e71:2007", ON=[(4, 0x13), (0x10,), (0x11,)], LEDS=[28, 8, 1], CHANGED=36, SAME_KIND="1e71:2014"),  # a strip and an F120 fan on the header
    "2012": dict(ID="1e71:2012", ON=[(0x17, 0x1D), (), (0x15, 0x16)], LEDS=[32, 0, 40], SAME_KIND="1e71:2021"),  # F120 Core and F360 Core; nothing; two Duo fans
}


def choose(variant=""):
    for name in ("CHANGED", "MORE"):
        globals().pop(name, None)
    globals().update(DEFAULT)
    if not variant:
        return
    globals().update(FORMS[variant])
    lit = [1 << channel for channel, count in enumerate(LEDS) if count]
    found = b"".join(bytes(ids).ljust(6, b"\0") for ids in ON)
    globals().update(
        LIGHTS=sum(LEDS), CLOSING=[wave(bits) for bits in lit], NEVER=[r for r in NEVER if not (r[1][:1] == b"\x22" and r[1][2:3] == b"\4")] + never(lit),
        ANSWERS=[ANSWERS[0], "o 2003 " + (b"\x21\3".ljust(14, b"\0") + b"\3" + found).ljust(64, b"\0").hex()],
        # the first two belong to other coolers of NZXT with a display, then Kraken 2024 Elite and Plus, which OpenRGB drives in other ways
        OTHERS=[(ID, "", 1), (ID, "", 2)] + [(number, "", 0) for number in ("1e71:3008", "1e71:300e", "1e71:3012", "1e71:3014", "1e71:1715", "0b05:" + ID[5:])],
        # the same, with 2A, 70 and 72 to the device and 75, the state, from it
        DESCRIPTOR=DESCRIPTOR[:-1] + b"".join(bytes([0x85, number, 9, 1, 0x81 if number == 0x75 else 0x91, 2]) for number in (0x2A, 0x70, 0x72, 0x75)) + b"\xc0")
    globals().update(MORE=[SimpleNamespace(ID=SAME_KIND, RELEASE="", INTERFACE=0, DESCRIPTOR=DESCRIPTOR, ANSWERS=ANSWERS, OPENING=OPENING, LIGHTS=LIGHTS, frame=frame, CLOSING=CLOSING)])


def never(lit):
    bits, dark = lit[-1], [n for n in range(256) if n not in lit]
    return [
        *(report(0x72, fan, 0, 0, *[duty] * 40) for fan in (1, 2) for duty in (20, 50, 100)), report(0x72, 1, 1, 0, *[50] * 40), report(0x72, 1), report(0x72),  # the pump
        report(0x70, 2, 1, 0xB8, 1), report(0x70, 2, 1, 0xB8, 3), report(0x70, 1), report(0x70), report(0x74, 1), report(0x75, 2), report(0x30, 1), report(0x36, 3), report(0x38, 1, 0, 0),
        *(report(0x28, 3, one, 0x28, 2, 2, 1) for one in lit),  # the older effect
        *(wave(one) for one in dark), *(shows(one) for one in dark), *(report(0x22, 0x10, one, 0, 9) for one in dark), *(report(0x22, 0x11, one, 0, 9) for one in dark),
        *(report(0x2A, 4, bits, bits, mode, 0xFA, 0, *bytes(0x3A - 7), 8, 3) for mode in range(0x12) if mode != 2),
        *(report(0x2A, 4, bits, bits, 2, low, high, *bytes(0x3A - 7), 8, 3) for low, high in ((0, 0), (0x5E, 1), (0x2C, 1), (0x96, 0), (0x50, 0), (0x32, 0))),
        report(0x2A, 4, bits, 0, 2, 0xFA, 0, *bytes(0x3A - 7), 8, 3), report(0x2A, 4, bits, bits, 2, 0xFA, 0, *bytes(0x37 - 7), 2, 0, 0, 8, 3), report(0x2A, 4, bits, bits, 2, 0xFA),
        report(0x2A, 4, bits, bits, 2, 0xFA, 0, *bytes(0x37 - 7), 0, 1, 0, 8, 3), report(0x2A, 4, bits, bits, 2, 0xFA, 0, 9, *bytes(0x39 - 7), 8, 3), report(0x2A, 4), report(0x2A, 3, bits, bits),
        report(0x2A, 4, bits, bits, 2, 0xFA, 0, *bytes(0x3A - 7), 0x28, 3), ("f", wave(bits)[1]), ("a", wave(bits)[1]), ("o", wave(bits)[1][:60]), ("o", wave(bits)[1] + b"\0")]
