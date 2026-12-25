"""What the files in tests/families share: the grid of 6 x 22 lights, reports with colors in known places, and what a plug stands.

A color report is (way, bytes with every color 0, {offset in the report: index in the frame's R,G,B bytes}).
"""
from fractions import Fraction

from v4.core.layout import NAMES, USAGES

GRID = 132
PLACES = {**NAMES, "Prev": (1, 18), "Play": (1, 19), "Next": (1, 20), "Mute": (1, 21),
          **{f"Strip{n}": (1, 1 + (n - 1) * 20 // 17) for n in range(1, 19)}}
SPACE, SHIFT = NAMES["Space"], NAMES["RShift"]
BY_USAGE = {**USAGES, 0x64: NAMES["LShift"], 0x32: NAMES["Enter"], 0x87: SHIFT, 0x88: SPACE, 0x89: NAMES["Bksp"], 0x8A: SPACE, 0x8B: SPACE,
            0xF0: (5, 13), 0xFB: (0, 17)}


def limited(rgb, feeds):
    """The colors that the plugs stand. feeds: (first light, lights, mA) of each. A light takes 1 mA, and 20 more for each color at 255; the tightest
    plug dims the whole frame, rounded down."""
    may, total = min((((mA - count) * 255 // 20, total) for first, count, mA in feeds for total in [sum(rgb[first * 3:(first + count) * 3])] if total),
                     key=lambda one: Fraction(*one), default=(1, 1))
    return bytes(v * may // total for v in rgb) if total > may else rgb


def cells(keys):
    """The grid light of each key, given by its name or its HID usage. "--" is a place that stays dark: None."""
    found = [None if key == "--" else PLACES[key] if isinstance(key, str) else BY_USAGE[key] for key in keys]
    return [place and place[0] * 22 + place[1] for place in found]


def pad(length, start):
    return bytes(start) + bytes(length - len(start))


def rgb_at(first, step, lights):
    """Places of the colors: R, G, B of lights[i] at first + i * step."""
    return {first + i * step + c: light * 3 + c for i, light in enumerate(lights) if light is not None for c in range(3)}


def packets(lights):
    """HyperX: feature reports of up to 16 x (81 R G B). A place that stays dark has its 81 too."""
    groups = [lights[first:first + 16] for first in range(0, len(lights), 16)]
    return [("f", pad(65, b"\0" + b"\x81\0\0\0" * len(some)), rgb_at(2, 4, some)) for some in groups]


def family(colors, first=(), commit=(), also=(), whole=False):
    """frame(), part() and valid() for these color reports. `also` are the other reports that the device may get."""
    fixed = [*first, *commit, *also]

    def fill(report, rgb):
        way, base, places = report
        return way, bytes(rgb[places[i]] if i in places else byte for i, byte in enumerate(base))

    def frame(rgb):
        return [*first, *(fill(report, rgb) for report in colors), *commit]

    def part(light, rgb):
        if whole:
            return frame(rgb)
        sent = [fill(report, rgb) for report in colors if any(i // 3 == light for i in report[2].values())]
        return [*sent, *commit] if sent else []

    def fits(way, r, report):
        if way != report[0] or len(r) != len(report[1]):
            return False
        seen = {i: r[at] for at, i in report[2].items()}  # a color that is in the report twice must be the same twice
        return fill((way, report[1], report[2]), seen)[1] == r

    def valid(way, r):
        return (way, bytes(r)) in fixed or any(fits(way, bytes(r), report) for report in colors)

    return frame, part, valid


def soft(lights):
    """The colors of a soft white frame."""
    return bytes([32]) * lights * 3


def spoiled(report):
    """A good report one byte too long, one too short, under another report number, and sent or asked for in the wrong way."""
    way, r = report
    return [(way, r + b"\0"), (way, r[:-1]), (way, bytes([r[0] ^ 1]) + r[1:]), ("f" if way == "o" else "o", r), ("a", r)]


def descriptor(page, usage, *reports):
    """A made up report descriptor: one collection with ("i", "o" or "f", bytes without the number, report number or 0)."""
    found = bytes([0x06, *page.to_bytes(2, "little"), 0x0A, *usage.to_bytes(2, "little"), 0xA1, 1, 0x15, 0, 0x26, 255, 0, 0x75, 8])
    for way, count, number in reports:
        found += (bytes([0x85, number]) if number else b"") + bytes([0x09, 1, 0x96, *count.to_bytes(2, "little"), {"i": 0x81, "o": 0x91, "f": 0xB1}[way], 2])
    return found + b"\xc0"
