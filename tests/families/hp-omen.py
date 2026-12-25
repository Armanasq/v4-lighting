"""What an HP Omen tower (25L to 45L, "HP TracerLED") should get, written from the sources and not from native/hp_omen.c.

 OpenRGB a4d6ce27  Controllers/HPOmen30LController (facts only). HPOmen30LController.cpp: SendZoneUpdate from line 122 on, its comment has the offsets;
                   the seven zones 19 to 74. RGBController_HPOmen30L.cpp: DeviceUpdateLEDs, one report for each zone.
 PROTOCOL.md       of ezotic/omenLights (facts only): a capture of the maker's program on a 30L. 57 bytes without a number, so 58 with the 0 in front.
                   It names only mode 1 and three zones. There byte 1 is 3B and byte 49 is 0A; OpenRGB leaves byte 1 at 0, and so does this project.
 omen-led          of leogeal (facts only): the same 58 bytes; "95 39" and "91 02" are from a recorded descriptor.

Chosen by this project and in no source: only the lights that changed, nothing at the opening and at the end, interface 0, GAP, FPS. RELEASE is unknown.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "103c:84fd", "", 0, 7, 0  # logo, light bar, front fan, CPU cooler, lower, middle and upper front fan
GAP, FPS = 1, 20
KEEPS = True  # no source shows that it forgets the colors
MARK, SAME = 4, LIGHTS  # the reports of a frame begin alike: 0 0 12 4
DESCRIPTOR = descriptor(0xFF00, 1, ("i", 57, 0), ("o", 57, 0))  # made up, but for the 57 bytes of the output report
OTHERS = [(ID, RELEASE, 1), (ID, RELEASE, 2), ("103c:84fe", RELEASE, 0), ("103c:84fc", RELEASE, 0), ("1532:84fd", RELEASE, 0),
          *[(ID, RELEASE, 0, {"descriptor": d}) for d in (descriptor(0xFF00, 1, ("i", 57, 0), ("o", 56, 0)), descriptor(0xFF00, 1, ("i", 57, 0), ("o", 64, 0)),
                                                          descriptor(0xFF00, 1, ("i", 57, 1), ("o", 57, 1)), descriptor(0xFF00, 1, ("i", 57, 0), ("f", 57, 0)))]]
ANSWERS, OPENING, CLOSING = [], [], []


def lit(zone, rgb, **other):
    """The report of one zone. Each has its own place for brightness, R, G, B. `other`: bytes that stand elsewhere, as _48=1, or another place or mode."""
    r = bytearray(58)
    r[0x02], r[0x03], r[0x04], r[0x05] = 0x12, 4, 1, 1  # version, Direct, one color, the first
    r[0x08 + 4 * (zone - 1)], r[0x09 + 4 * (zone - 1):0x0C + 4 * (zone - 1)] = 0x64, bytes(rgb)
    r[0x30], r[0x31], r[0x36], r[0x37] = 0x64, 4, zone, 1  # brightness, type, zone, while the computer is on
    for at, byte in other.items():
        r[int(at[1:])] = byte
    return "o", bytes(r)


def frame(rgb):
    """All reports for the first frame."""
    return [lit(zone, rgb[zone * 3 - 3:][:3]) for zone in range(1, LIGHTS + 1)]


def part(light, rgb):
    """The reports when only this light changed."""
    return frame(rgb)[light:light + 1]


def by_hand(zone, colors):
    """The same report as text. `colors`: byte 8 to 35."""
    return "o", bytes.fromhex("0000120401010000" + colors + "00" * 12 + "640400000000" + zone + "010000")


# Written down byte for byte and not with lit(): all dark; the logo and the last fan; nothing new; one in the middle.
DARK = bytes(LIGHTS * 3)
TWO = bytes((1, 2, 3)) + DARK[6:] + bytes((0xAB, 0xCD, 0xEF))
PICTURES = [
    (DARK, [by_hand(f"{zone:02x}", "00000000" * (zone - 1) + "64000000" + "00000000" * (7 - zone)) for zone in range(1, 8)]),
    (TWO, [by_hand("01", "64010203" + "00000000" * 6), by_hand("07", "00000000" * 6 + "64abcdef")]),
    (TWO, []),
    (TWO[:9] + bytes((255, 128, 0)) + TWO[12:], [by_hand("04", "00000000" * 3 + "64ff8000" + "00000000" * 3)])]

RGB = 9, 8, 7
GOOD = lit(3, RGB)[1]
NEVER = [
    *[lit(zone, RGB, _55=power) for zone in (1, 7) for power in (0, 2, 3, 0xFF)],  # 2: while the computer sleeps
    *[lit(3, RGB, _3=mode) for mode in (0, 1, 2, 3, 5, 6, 7, 8, 9, 0x0A, 0xFF)], *[lit(3, RGB, _3=mode, _49=0x0A) for mode in (1, 5, 6, 7, 8, 9, 0x0A)],
    *[lit(3, RGB, _49=kind) for kind in (0, 1, 2, 3, 5, 0x0A, 0xFF)], *[lit(3, RGB, _56=theme) for theme in (1, 2, 3, 4, 5, 0xFF)], *[lit(3, RGB, _57=speed) for speed in (1, 2, 3, 0xFF)],
    *[lit(zone, RGB, _54=other) for zone in (1, 3, 7) for other in (0, 1, 2, 3, 4, 5, 6, 7, 8, 0x10, 0x20, 0xFF) if other != zone],  # the zone of another place
    lit(8, RGB), lit(9, RGB), lit(10, RGB),  # with its own place, as far as there may be room
    *[lit(3, RGB, _48=bright) for bright in (0, 1, 0x19, 0x32, 0x63, 0x65, 0xFF)], *[lit(3, RGB, _16=bright) for bright in (0, 1, 0x32, 0x63, 0x65, 0xFF)],
    lit(3, RGB, _48=0, _16=0), lit(3, RGB, _48=0x32, _16=0x32),
    lit(3, RGB, _12=0x64), lit(3, RGB, _13=1), lit(3, RGB, _20=0x64, _21=1, _22=2, _23=3), lit(3, RGB, _8=0x64, _9=1), lit(3, RGB, _32=0x64), lit(3, RGB, _35=1),  # two of them
    lit(3, RGB, _36=0x64), lit(3, RGB, _36=1), lit(3, RGB, _47=1), lit(3, RGB, _50=1), lit(3, RGB, _53=1),
    lit(3, RGB, _0=1), lit(3, RGB, _0=0x12), lit(3, RGB, _1=0x3B), lit(3, RGB, _1=1), lit(3, RGB, _6=1), lit(3, RGB, _7=1),
    *[lit(3, RGB, _2=version) for version in (0, 1, 0x11, 0x13, 0x3B, 0xFF)], *[lit(3, RGB, _4=count) for count in (0, 2, 6, 0xFF)], *[lit(3, RGB, _5=number) for number in (0, 2, 0xFF)],
    # what the captured program sends: mode 1, the color from byte 8 + 3 x (zone - 1) on, type 0A or 2
    *[("o", bytes((0, one, 0x12, 1, 1, 1, 0, 0, *RGB)).ljust(48, b"\0") + bytes((0x64, kind, 0, 0, 0, 0, 1, 1, 0, 0))) for one in (0, 0x3B) for kind in (2, 0x0A)],
    ("o", GOOD[:-1]), ("o", GOOD[1:]), ("o", GOOD + b"\0"), ("o", GOOD + bytes(7)), ("o", b"\0" + GOOD), ("o", GOOD[:12]), ("o", bytes(58)), ("o", bytes(65)), ("o", b"\0"), ("o", b""),
    ("f", GOOD), ("f", bytes(58)), ("f", b""), ("a", GOOD), ("a", bytes(58)), ("a", b"\0")]


def valid(way, r):
    """Whether OpenRGB sends such a report in Direct, apart from the list above."""
    return way == "o" and len(r) == 58 and 1 <= r[0x36] <= LIGHTS and (way, r) == lit(r[0x36], r[4 * r[0x36] + 5:][:3])
