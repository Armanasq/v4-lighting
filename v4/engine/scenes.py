"""Ready-made scenes: looks with an idea behind them, in which every kind of device has a role of its own. samples.py has them with the others.

A scene is layers from bottom to top, like any look. What makes it develop is a trick: "sync" shows one color everywhere, so a long palette of grays
that multiplies is a hand on the dimmer for all layers below it, and a long palette of colors is a sky that changes. curve() and shade() write them.
Nothing here is simulated but what says so: the water is a wave equation (engine.c), glowing metal and daylight are Planck's law, all else is drawn.

Layers for a kind of device show nowhere if there is none, and those for named keys only on a keyboard with that layout, so each scene has something
for every light at the bottom.
"""
from math import exp

from ..core.color import gradient
from ..core.layout import KEYS, key_name
from ..core.palettes import PALETTES, glowing, lch

KEYBOARDS, MATS, MICE, STRIPS = ([{"group": name}] for name in ("keyboards", "mousepads", "mice", "strips"))
LAYOUT = [{"group": name} for name in ("main", "function", "navigation", "numpad", "side")]  # only keyboards whose keys have names: covers there what the others show
BLACK, WHITE, MOST = 0, 0xFFFFFF, 60  # MOST: so many moments of a minute, which is a second each. The engine takes 64 colors


def layer(pattern, colors=None, **more):
    return {"pattern": pattern, **({"colors": list(colors)} if colors else {}), **more}


def scaled(color, share):
    return sum(round((color >> n & 255) * share) << n for n in (16, 8, 0))


def curve(points, end=60, count=MOST):
    """`count` levels, 0 to 1, along straight lines between (time, level)."""
    levels = []
    for n in range(count):
        now = n * end / count
        (a, low), (b, high) = next(((p, q) for p, q in zip(points, points[1:]) if p[0] <= now <= q[0]))
        levels.append(low + (high - low) * (now - a) / ((b - a) or 1))
    return levels


def shade(points, end=60, count=MOST, **more):
    """A layer that dims all below it, over so many seconds: (time, level)."""
    return layer("sync", [round(255 * level) * 0x10101 for level in curve(points, end, count)], seconds=end, blend="multiply", **more)


def sky(points, end=60, count=MOST, **more):
    """A layer of one color that changes: (time, color)."""
    parts = [curve([(at, (color >> n & 255) / 255) for at, color in points], end, count) for n in (16, 8, 0)]
    return layer("sync", [round(r * 255) << 16 | round(g * 255) << 8 | round(b * 255) for r, g, b in zip(*parts)], seconds=end, **more)


def between(points, now):
    """The color on the straight way between (time, color)."""
    (a, low), (b, high) = next((p, q) for p, q in zip(points, points[1:]) if p[0] <= now <= q[0])
    return int.from_bytes(bytes(gradient([low, high], (now - a) / (b - a))), "big")


def dots(count, marks, ground=BLACK):
    """A palette of `count` places, dark but for {place: color}."""
    return [marks.get(n, ground) for n in range(count)]


def keys(names):
    return [{"keys": names.split()}]


def column(number, count):
    """The keys in one of `count` equal strips of the keyboard, from left to right."""
    return " ".join(key_name(label, c) for label, _, c, x, wide, *_ in KEYS if int((x + wide / 2) / 23.75 * count) == number)


def eclipse():
    """The shadow runs over the desk as it runs over the land. 60 places are 60 s and 2000 mm, so 1 is 33 mm. Where the front
    keyboard lies by default it is all dark from 9 s to 25 s, and the light comes back from the left."""
    day, dusk, night = 0x3C8CE6, 0x2A4678, 0x04040E
    shadow = [day] * 4 + [0x3478C8, 0x3064A8, 0x2C5490, dusk, 0x1E2C5A, 0x10142D] + [night] * 24 + [0x10142D, 0x1E2C5A, dusk, 0x2C5490, 0x3064A8, 0x3478C8] + [day] * 20
    ring = "R T Y U 5 6 7 8 F J G V B N"
    return [
        layer("stars", [0xFFFFFF, 0xC8D8FF], density=.45, seconds=6, background=BLACK),
        layer("wave", [WHITE if color == night else BLACK for color in shadow], seconds=60, scale=2000, blend="multiply"),
        layer("wave", shadow, seconds=60, scale=2000, blend="add"),
        layer("wave", [0xFF5A14 if color == night else 0xC8643C if color in (0x10142D, 0x1E2C5A) else color for color in shadow], seconds=60, scale=2000, lights=STRIPS),
        sky([(0, BLACK), (8, BLACK), (10, 0xDCE6FF), (17, 0xAABEFF), (24, 0xDCE6FF), (26, BLACK), (60, BLACK)], blend="add", lights=keys(ring)),
        sky([(0, BLACK), (23.5, BLACK), (24.5, WHITE), (26, 0xFFF0C8), (28, BLACK), (60, BLACK)], blend="add", lights=keys("R 5 4 E")),
        layer("glow", [0xFFB450], seconds=2.5, scale=15, blend="lighten")]


def lighthouse():
    return [
        layer("wave", [0x000A1E, 0x001E3C, 0x003250, 0x001428, 0x002846], seconds=11, scale=330, direction=70),
        layer("radar", [0xFFF0C8, 0xFFC878], seconds=10, softness=.35, density=0, origin_x=.95, origin_y=.04, blend="screen"),
        layer("map", background=0x02060C, lights=MICE), layer("sync", dots(16, {0: 0xFF1E0A, 1: 0xFF1E0A, 2: 0xFF1E0A}, 0x280400), seconds=4, lights=MICE, blend="add"),
        layer("glow", [0xFFA03C, 0xFFC878], seconds=7, scale=9, blend="lighten")]


LEVEL = [(0, .1), (15, 1.), (30, .05), (45, .72), (60, .1)]  # two tides a day, and the second is lower


def tide():
    def beach(height):
        """What one height of the beach shows through the day: deep water, foam, wet sand that dries."""
        found, dry = [], 9.
        for level in curve([(0, .1), (4, .28), (11, .92), (15, 1.), (19, .9), (26, .2), (30, .05), (34, .16), (41, .64), (45, .72), (49, .66), (56, .2), (60, .1)]):
            deep = level - height
            dry = 0 if deep > 0 else dry + 1
            found.append(0xE6FFFF if abs(deep) < .06 else lch(.62 - .32 * min(1, deep * 1.6), .13, 215) if deep > 0 else lch(min(.8, .46 + .045 * dry), .075, 74))
        return found
    rows = [[] for _ in range(6)]
    for label, row, c, *_ in KEYS:
        rows[row].append(key_name(label, c))
    return [
        layer("wave", [*[0x0A5A82] * 3, 0x1E8CAA, 0xC8F0F0, 0x8C7850, *[0xB49664] * 3, 0xDCF5F5, 0x1E8CAA, 0x0A5A82], seconds=60, scale=2000, direction=270),
        *(layer("sync", beach((5.4 - row) / 6), seconds=60, lights=keys(" ".join(names))) for row, names in enumerate(rows)),
        layer("spiral", dots(24, {0: 0xFFFAE6, 1: 0xB4C8F0, 23: 0xB4C8F0}, 0x04081E), seconds=60, scale=2000, lights=STRIPS),
        sky([(0, 0xFFB450), (6, 0xFF8C28), (12, 0xFFB450), (18, 0xFF8C28), (24, 0xFFB450), (30, 0x8C460A), (45, 0xFFB450), (60, 0xFFB450)], lights=MICE),
        layer("water", [0x3CAAC8, 0xFFFFFF], thickness=80, speed=220, decay=1.6, room=0, blend="add", opacity=.6, lights=KEYBOARDS)]


def glass():
    window = PALETTES["Cathedral"][1]
    return [
        layer("fixed", window),
        layer("wave", [0x2C2C2C, 0x383838, 0x606060, 0xE0E0E0, 0xFFFFFF, 0xC0C0C0, 0x585858, 0x343434], seconds=48, scale=1300, direction=20, blend="multiply"),
        layer("wave", [scaled(color, share) for color in window for share in (.75, .75, .25)], seconds=60, scale=1900, direction=20, lights=STRIPS),
        layer("sync", [scaled(color, .5) for color in window], seconds=50, lights=MATS),
        layer("drift", [0xFF9628, 0xFFB450, 0xE67814, 0xFFC864], seconds=.9, lights=MICE),
        layer("glow", [0xFFF5DC], seconds=2.2, scale=11, blend="screen")]


def windows():
    lamp, screen = 0xFFB45A, 0x5A96FF
    return [
        layer("cycle", [lamp] * 13 + [BLACK] * 12 + [0xFFDCA0] * 8 + [BLACK] * 9 + [screen] * 6 + [BLACK] * 12, seconds=60),
        layer("cycle", [WHITE] * 14 + [0x101010] * 16, seconds=47, seed=3, blend="multiply"),
        layer("spiral", dots(40, {0: 0xFFF5DC, 1: 0xFFF5DC, 9: 0xFFF5DC, 21: 0xFFF5DC, 22: 0xFFF5DC, 30: 0xFFF5DC}, 0x0A0602), seconds=22, scale=2000, lights=STRIPS),
        layer("spiral", dots(40, {4: 0xFF1E0A, 5: 0xFF1E0A, 17: 0xFF1E0A, 33: 0xFF1E0A}), seconds=29, scale=2000, reverse=1, blend="add", lights=STRIPS),
        layer("sync", [0x78460F], lights=MATS),
        layer("sync", [0x00D26E] * 24 + [0xFFA000] * 5 + [0xFF1E0A] * 26 + [0xFF6400] * 2, seconds=28.5, lights=MICE),
        layer("glow", [0xFFE6B4], seconds=9, scale=7, blend="lighten")]


def fireflies():
    burst = [n % 2 == 0 and n < 12 for n in range(48)]
    return [
        layer("fireflies", [0xE6FF3C, 0xC8FF28, 0xFFF05A], seconds=60, density=1, scale=30, background=BLACK),
        layer("sync", [WHITE if on else BLACK for on in burst], seconds=12, blend="multiply"),
        layer("wave", [0x00140F, 0x001E1E, 0x000C14, 0x001912], seconds=40, scale=900, direction=30, blend="add"),
        layer("wave", [0x0A2832, 0x1E4B50, 0x0A1E32, 0x143C46], seconds=30, scale=1400, direction=10, lights=STRIPS),
        layer("sync", dots(48, {23: 0xC8FF50, 24: 0xE6FF78, 25: 0x64821E}, 0x000A05), seconds=12, lights=MICE),
        layer("glow", [0xF0FF50], seconds=1.6, scale=9, blend="lighten")]


def bells():
    rows, order = [], [1, 2, 3, 4, 5]
    for n in range(10):  # plain hunt: every second change leaves the last bell in its place, the others the first
        rows.append(order)
        at = n % 2
        order = [*order[:at], order[at + 1], order[at], order[at + 3], order[at + 2], *order[at + 4:]]
    blows = [bell for n, row in enumerate(rows) for bell in (*row, *([0] if n % 2 else []))]  # a rest after each second row
    metal = [0xFFE6A0, 0xFFC350, 0xFF9B1E, 0xE66E0A, 0xB43C05]

    def rung(bell):
        found = [BLACK] * len(blows)
        for at in (n for n, one in enumerate(blows) if one == bell):
            for later, share in enumerate((1., .42, .16)):
                found[(at + later) % len(blows)] = max(found[(at + later) % len(blows)], scaled(metal[bell - 1], share))
        return found
    seconds = .32 * len(blows)
    return [
        layer("radial", [0xC86E1E, 0x5A280A, 0x1E0F14, 0x0A0A1E, 0x05050F, 0x05050F, 0x0A0A1E, 0x1E0F14], seconds=.32 * 11, scale=900, origin_x=.33, origin_y=.75),
        layer("map", background=0x05050F, lights=LAYOUT),
        *(layer("sync", rung(bell), seconds=seconds, blend="add", lights=keys(column(bell - 1, 5))) for bell in range(1, 6)),
        layer("sync", rung(5), seconds=seconds, lights=MICE), layer("sync", rung(1), seconds=seconds, opacity=.5, lights=MATS),
        layer("ripple", [0xFFC350, 0xE66E0A], scale=90, blend="add", opacity=.5)]


def train():
    return [
        layer("wave", dots(36, {0: 0xFFF0C8, 1: 0x8C6E3C, 11: 0xFFB45A, 13: 0xFFB45A, 26: 0xFFF0C8}), seconds=3.2, scale=1700, direction=180),
        layer("gradient", [BLACK, BLACK, 0x606060, WHITE], direction=90, blend="multiply"),
        layer("wave", dots(48, {3: 0xFFC878, 4: 0x3C2814, 9: 0xFFDCA0, 17: 0xFFAA50, 18: 0xFFC878, 30: 0xC8DCFF, 41: 0xFFC878}), seconds=14, scale=1500, direction=180, opacity=.55, blend="add"),
        layer("wave", [0x05061A, 0x0A1034, 0x14163C, 0x080C28, 0x0C0A22], seconds=45, scale=1000, direction=180, blend="add"),
        layer("sync", [0x5A3210, 0x5A3210, 0x5A3210, 0x5A3210, 0x5A3210, 0x5A3210, 0xA06428, 0x5A3210, 0xA06428, 0x5A3210], seconds=1.9, lights=STRIPS + MATS),
        layer("sync", [0xFF8C28], lights=MICE),
        layer("rain", [0x8CB4DC, 0x5078A0], seconds=5, scale=18, density=.25, blend="add", opacity=.5, lights=KEYBOARDS),
        layer("glow", [0xC8DCFF], seconds=1.8, scale=12, blend="lighten")]


def kintsugi():
    crack = "` 2 W 3 E D F C V T 6 Y H N M , F6 F7 U K L 0 P [ ' Enter ↑ Del KP7 KP5 KP6 KP2 KP1 KPNum KP* LAlt"
    gold = [0xC87800, 0xDC8C00, 0xC87800, 0xE69B14, 0xC87800, 0xFFDC78, 0xFFF5D2, 0xFFC83C]
    bowl = layer("plasma", [0x0A2822, 0x123C32, 0x1E5046, 0x0F342E], seconds=60, scale=700)
    return [
        bowl,
        layer("gradient", dots(24, {5: 0xDC8C00, 15: 0xFFC83C}), direction=62, spread=1, blend="lighten", lights=KEYBOARDS),
        layer("gradient", dots(24, {11: 0xE69B14}), direction=115, spread=1, blend="lighten", lights=KEYBOARDS),
        {**bowl, "lights": LAYOUT},
        layer("wave", gold, seconds=9, scale=620, direction=25, lights=keys(crack)),
        layer("spiral", [0x5A3200] * 14 + [0xDC8C00, 0xFFF0BE, 0xDC8C00] + [0x5A3200] * 7, seconds=18, scale=2000, lights=STRIPS),
        layer("sync", [0x14463C, 0x1E5A4E], seconds=20, lights=MATS), layer("sync", gold, seconds=9, lights=MICE),
        layer("cross", [0xFFC83C, 0xFFE696], seconds=3, scale=70, blend="lighten")]


def approach():
    middle, left, right = "Space B H Y 6", "LAlt X D R 5", "RAlt . K I 8"
    return [
        layer("stars", [0xFFB464, 0xFFDCAA, 0xFF8C3C], seconds=25, density=.3, background=0x02030A),
        layer("gradient", [WHITE, 0x808080, BLACK, BLACK], direction=90, blend="multiply"),
        layer("spiral", [0x0028FF, 0x0028FF, BLACK, BLACK, BLACK, BLACK] * 4, seconds=60, scale=2000, lights=STRIPS), layer("sync", [0x00143C], lights=MATS),
        layer("map", background=BLACK, keys={left: 0xFFF0D2, right: 0xFFF0D2, "F9 F10": 0xFFFFFF, "F11 F12": 0xFF1400, "F4 F5 F6": 0xFF1400, "Z C V N M ,": 0x00DC50}, lights=[]),
        layer("wave", dots(10, {0: WHITE, 1: 0x788CB4}), seconds=1.2, scale=200, direction=270, lights=keys(middle)),
        layer("wave", dots(40, {0: 0xFFFFFF, 1: 0xFFFFFF, 2: 0x646E82}), seconds=20, scale=1900, direction=270, blend="add", opacity=.8),
        layer("sync", dots(12, {0: 0xFF1400, 6: WHITE}), seconds=2.4, lights=MICE),
        layer("glow", [0x3C6EFF], seconds=2.5, scale=10, blend="lighten")]


def orrery():
    planets = [(3.85, 0xC8B4A0), (9.83, 0xFFDC96), (15.97, 0x3C8CFF), (30, 0xFF4614)]  # their years stand to each other as .241, .615, 1 and 1.88
    return [
        layer("spiral", [0x060618, 0x0E0A2A, 0x140E34, 0x080820, 0x0A0A1E], seconds=60, scale=900, reverse=1),
        layer("stars", [0xC8D2FF, 0xFFF0D2], density=.2, seconds=9, blend="add", lights=KEYBOARDS),
        *(layer("spiral", dots(24, {0: color, 1: scaled(color, .25)}), seconds=year, scale=2000, reverse=1, blend="add", lights=STRIPS) for year, color in planets),
        layer("breathe", [0xFFB428], seconds=16, background=0x8C4600, lights=MATS), layer("sync", [0xFFE696, 0xFFC850], seconds=16, lights=MICE),
        layer("shockwave", [0xFFFFFF, 0x8CA0FF, 0x28146E], scale=500, speed=260, thickness=14, sharpness=1, decay=.8, blend="lighten", opacity=.35)]


def breath():
    lungs = [(0, .06), (4, 1.), (8, 1.), (12, .06), (16, .06)]
    return [
        layer("radial", [0x0A6E78, 0x148C8C, 0x0A5A78], seconds=32, scale=900),
        shade(lungs, 16, 64),
        layer("map", background=0x00080C, lights=STRIPS), layer("radar", [0xB4FFF0, 0x28A0A0], seconds=16, softness=.55, density=0, lights=STRIPS, blend="add"),
        layer("glow", [0xB4FFF0], seconds=1.5, scale=9, blend="lighten")]


def morse():
    text, message = {"C": "-.-.", "Q": "--.-", "V": "...-", "4": "....-"}, ""
    for word in ("CQ", "V4"):
        message += "000".join("0".join("111" if sign == "-" else "1" for sign in text[letter]) for letter in word) + "0" * 7
    sent = lambda color, ground=BLACK: [color if on == "1" else ground for on in message]  # noqa: E731
    return [
        layer("radial", sent(0x64E6FF, 0x00080F), seconds=20, scale=2000, origin_x=.74, origin_y=.79),
        layer("sync", sent(0xFFB43C, 0x1E0F00), seconds=20, lights=MICE), layer("sync", [0x321900], lights=MATS),
        layer("scanner", [0xFF9614], seconds=24, scale=40, softness=.1, blend="add", spread=1, lights=[{"group": "function"}]),
        layer("sparks", [0xFFFFFF, 0x78C8FF, 0x3C5AFF], seconds=.8, scale=70, blend="add")]


def reef():
    return [
        layer("pond", [0x0A8C96, 0x50DCD2, 0xF0FFE6], thickness=60, speed=110, density=1, crests=2, decay=1.6, strength=1.5, intensity=1.5, sharpness=.35, background=0x003240),
        layer("wave", [0x0A4678, 0x28A0B4, 0x083C64, 0x64DCE6], seconds=13, scale=900, direction=35, lights=STRIPS), layer("sync", [0x6E5A32, 0x8C7846], seconds=14, lights=MATS),
        layer("sync", [0x3C0A3C], lights=MICE),
        layer("comets", [0xFF5A3C, 0xFFB41E, 0xFF78A0], seconds=11, scale=30, density=.5, direction=8, when="idle", after=5, lights=KEYBOARDS),
        layer("fireflies", [0xFF6E50, 0xC850DC, 0xFFC83C], seconds=50, scale=24, density=.35, when="idle", after=12, lights=KEYBOARDS),
        layer("breathe", [0xFF5078, 0xC83CDC], seconds=6, background=0x500A3C, when="idle", after=8, lights=MICE),
        layer("shockwave", [0xFFFFFF, 0x78E6E6, 0x0A6478], scale=90, thickness=40, speed=300, decay=.6, blend="lighten")]


def forge():
    iron = [glowing(kelvin, light) for kelvin, light in ((800, .3), (950, .46), (1150, .6), (1500, .76), (2100, .95))]
    cooling = [glowing(max(780, 700 + 1300 * .93 ** n), max(.26, .95 * .955 ** n)) for n in range(40)]
    return [
        layer("plasma", [0x120302, 0x2A0600, 0x4A0C00, 0x1E0400], seconds=16, scale=220),
        layer("heat", [BLACK, *iron], seconds=9, scale=20, blend="lighten", lights=KEYBOARDS),
        layer("breathe", [0xC83200], seconds=5.5, background=0x3C0800, lights=STRIPS),
        layer("sync", iron[:4], seconds=40, lights=STRIPS, signal={"name": "cpu_temperature", "as": "color", "low": 45, "high": 95}, opacity=.75),
        layer("sync", [0x1E0800, 0x2C0C00], seconds=9, lights=MATS), layer("sync", cooling, seconds=30, lights=MICE),
        layer("sparks", [0xFFF5DC, 0xFFC83C, 0xFF7814], seconds=.9, scale=150, blend="add")]


def front():
    day = [(0, 0x2882E6), (8, 0x2882E6), (17, 0x465A78), (25, 0x0C121E), (39, 0x0A0F19), (43, 0x4A3C50)]
    return [
        layer("lightning", [BLACK, 0x0A0A14], seconds=3.4, density=1, scale=150),
        shade([(0, 0), (25, 0), (28, 1), (38, 1), (41, 0), (60, 0)]),
        layer("rain", [0x78B4FF, 0xB4DCFF, 0x3C78DC], seconds=1.7, density=.95, scale=26, blend="add"),
        layer("gradient", [0xFF1E1E, 0xFF8C1E, 0xFFE61E, 0x28DC46, 0x1E96FF, 0x783CFF], direction=0, lights=STRIPS),
        shade([(0, 0), (17, 0), (24, 1), (40, 1), (47, 0), (60, 0)], lights=KEYBOARDS + MATS + MICE),
        shade([(0, 0), (42, 0), (46, 1), (54, 1), (59, 0), (60, 0)], lights=STRIPS),
        sky([*day, (50, 0xDC7828), (55, 0x6496C8), (60, 0x2882E6)], blend="add", lights=KEYBOARDS + MATS + MICE),
        sky([*day[:-1], (43, 0x14141E), (54, 0x14141E), (60, 0x2882E6)], lights=STRIPS, blend="lighten"),
        layer("wave", [WHITE, WHITE, 0x909090, 0x505050, 0x787878, 0xD0D0D0], seconds=19, scale=1200, direction=12, blend="multiply", lights=KEYBOARDS + MATS + MICE),
        layer("water", [0x3C78C8, 0xC8E6FF], thickness=70, speed=200, decay=1.2, room=0, blend="add", opacity=.5, lights=KEYBOARDS)]


def pendulums():
    many = 12
    return [
        layer("scanner", [lch(.78, .17, 20 + 300 * n / 6) for n in range(6)], seconds=60 / 22, scale=60, softness=.5, spread=1, background=0x05050C),
        layer("map", background=0x05050C, lights=LAYOUT),
        *(layer("scanner", [lch(.78, .17, 20 + 300 * n / many)], seconds=60 / (22 + n), direction=90, scale=44, softness=0, spread=1, background=BLACK, blend="add",
                lights=keys(column(n, many))) for n in range(many)),
        layer("spiral", [lch(.6, .17, 20 + 300 * n / 12) for n in range(12)], seconds=60, scale=2000, lights=STRIPS + MATS + MICE),
        layer("glow", [WHITE], seconds=1, scale=9, blend="lighten")]


def moire():
    return [
        layer("wave", [0x000000, 0xFFFFFF], seconds=9, scale=104, direction=8),
        layer("wave", [0x181818, 0xFFFFFF], seconds=11, scale=122, direction=352, blend="multiply"),
        layer("gradient", [0xE6D2FF, 0x8C78DC, 0x3CA0A0, 0xF0E6C8], direction=20, blend="multiply"),
        layer("wave", [0x3C2878, 0x8C78DC, 0x1E6464, 0xDCD2B4], seconds=40, scale=1300, lights=STRIPS + MATS + MICE),
        layer("water", [0x8C78DC, 0xFFFFFF], thickness=90, decay=1.5, room=0, blend="screen", opacity=.6)]


def snow():
    return [
        layer("rain", [0xDCE6FF, 0xFFFFFF, 0xA0B4DC], seconds=8, scale=12, density=.8, background=0x0A143C),
        layer("wave", [0xA0B4E6, 0xD2DCFF, 0xB4C8F5, 0xE6EBFF], seconds=55, scale=900, direction=15, lights=LAYOUT),
        layer("glow", [0x0F1E50, 0x0A1440], seconds=10, scale=17, background=WHITE, blend="multiply", lights=LAYOUT),
        layer("glow", [0xE6EBFF], seconds=6, scale=14, blend="lighten", lights=KEYBOARDS),
        layer("sync", [0x7887B4], lights=MATS), layer("drift", [0xFF9628, 0xFFB450, 0xE67814], seconds=1.4, lights=MICE)]


def watercolor():
    pigments = [0x2D6EDC, 0xE64678, 0xFAB91E, 0x32A582, 0x8250C8]
    return [
        layer("wave", [0xF0E6D2, 0xFAF0DC, 0xE6DCC3], seconds=60, scale=1200, direction=30),
        layer("glow", pigments, seconds=10, scale=48, background=WHITE, blend="multiply"),
        layer("wave", [*pigments, 0xF0E6D2], seconds=48, scale=1900, direction=20, lights=STRIPS), layer("sync", pigments, seconds=40, lights=MICE)]


def pane():
    return [
        layer("fireflies", [0xFF9632, 0xFF3C28, 0x28B4A0, 0xFFC878, 0x5A78FF], seconds=50, scale=105, density=.6, background=0x050A18),
        layer("rain", [0xB4D2F0, 0x7896BE, 0xDCEBFF], seconds=5, scale=34, density=.4, blend="add", opacity=.75, lights=KEYBOARDS),
        layer("wave", [0x0A0A14, 0x780F08, 0xC81E0F, 0x320A0A, 0x0A0A14, 0x8C7850, 0xFFE6B4, 0x3C3220], seconds=16, scale=1300, direction=180, lights=STRIPS),
        layer("sync", [0xFFA046], lights=MICE), layer("sync", [0x28190A], lights=MATS),
        layer("ripple", [0xF0F8FF, 0x78A0C8], scale=70, speed=60, crests=2, decay=1.6, blend="add", opacity=.8)]


def lake():
    sky_ = dict(seconds=26, scale=150)
    green = PALETTES["Northern Sky"][1]
    return [
        layer("borealis", green, background=0x02040F, spread=1, **sky_),
        layer("stars", [WHITE, 0xC8DCFF], density=.12, seconds=7, blend="lighten", lights=KEYBOARDS),
        layer("borealis", [scaled(color, .45) for color in green], background=0x00060C, spread=1, lights=LAYOUT, **sky_),
        layer("water", [0x1EA078, 0xB4FFE6, WHITE], thickness=75, speed=200, crests=3, decay=2.4, room=0, blend="add", lights=LAYOUT),
        layer("wave", [0x0A3C32, 0x149664, 0x1E4678, 0x46288C, 0x0F3246], seconds=34, scale=1500, direction=15, lights=STRIPS),
        layer("sync", [0x0A3C28], lights=MATS), layer("drift", [0xFF7814, 0xFFA032, 0xC84B0A], seconds=.8, lights=MICE)]


def skyline():
    windows_ = layer("cycle", [WHITE] * 9 + [0x0A0A0A] * 4, seconds=50, blend="multiply", lights=KEYBOARDS)
    return [
        layer("music", [0xFFB45A, 0xFFDCA0, 0xFF6E3C], background=0x060A1E, spread=1, release=.6),
        windows_,
        layer("gradient", [0x140A32, 0x3C1446, 0x0A0A28], direction=90, blend="add", opacity=.5, lights=KEYBOARDS),
        layer("rings", [0x0A1450, 0x3C50DC, 0xFF6EB4, 0xFFDCA0], background=0x0A0A28, scale=1600, speed=900, lights=STRIPS + MATS),
        layer("pulse", [0x500A0A, 0xFF1E0A], background=0x280400, lights=MICE),
        layer("glow", [0xB4DCFF], seconds=2.5, scale=9, blend="lighten")]


def embers():
    coals = [0x0C0402, *(glowing(kelvin, light) for kelvin, light in ((800, .24), (900, .4), (1050, .52), (1250, .66)))]
    return [
        layer("plasma", [*coals, *coals[::-1]], seconds=34, scale=130),
        layer("cycle", [0x787878, WHITE, 0x505050, 0xC8C8C8], seconds=13, randomness=1, blend="multiply"),
        layer("ripple", [glowing(1300, .62), glowing(1000, .42)], scale=170, speed=120, crests=1, thickness=130, decay=2.2, blend="screen"),
        layer("comets", [0xFFB43C, 0xFF7814], seconds=4, direction=270, scale=22, density=.3, blend="add", lights=KEYBOARDS),
        sky([(0, 0x5A1C04), (7, 0x7D2A06), (13, 0x4B1603), (22, 0x8C340A), (31, 0x5A1C04), (38, 0x6E2405), (47, 0x3C1002), (60, 0x5A1C04)], lights=STRIPS),
        layer("drift", [0x8C2C06, 0xC8460A, 0x6E1E04], seconds=1.2, lights=MICE)]


def clouds():
    return [
        layer("plasma", [0x466EB4, 0xF0BEBE, 0xFFF0E1, 0xFFD7B4, 0xDCB4C8, 0x5A82C3], seconds=75, scale=520),
        layer("plasma", [WHITE, 0xC0C0D0, 0xF0F0F0, 0x9090A8], seconds=40, scale=170, blend="multiply"),
        layer("spiral", [0x2850A0] * 9 + [0xFF9650, 0xFFE6B4, 0xFF9650] + [0x3C64AF] * 6, seconds=60, scale=2000, lights=STRIPS), layer("sync", [0xFFDCA0], lights=MICE),
        layer("shockwave", [0xFFFFFF, 0xFFDCB4], scale=220, thickness=70, speed=160, sharpness=.1, decay=1.4, blend="screen", opacity=.6)]


def sonar():
    return [
        layer("wave", [0x000A08, 0x001410, 0x000C14], seconds=40, scale=1100, direction=60),
        layer("water", [0x00C864, 0xB4FFC8, WHITE], crests=1, thickness=130, speed=300, decay=1, edges=1, reflection=.95, damping=0, sharpness=.1, strength=1.4, intensity=1.1, room=0, blend="add"),
        layer("radar", [0x3CFF8C, 0x00783C], seconds=6, softness=.7, density=.35, spread=1, background=0x000A06, lights=KEYBOARDS),
        layer("map", background=0x000C08, lights=LAYOUT),
        layer("water", [0x00C864, 0xB4FFC8, WHITE], crests=1, thickness=130, speed=300, decay=1, edges=1, reflection=.95, damping=0, sharpness=.1, strength=1.4, intensity=1.1, room=0, blend="add", lights=LAYOUT),
        layer("wave", [0x001428, 0x003C5A, 0x000F1E, 0x00283C], seconds=26, scale=1000, direction=75, blend="add", lights=STRIPS), layer("sync", dots(8, {0: 0xFF1E0A}, 0x280400), seconds=6, lights=MICE)]


def surf():
    return [
        layer("stars", [0xDCF0FF, 0xB4C8FF], density=.3, seconds=8, background=0x02041A),
        layer("wave", [0x00061E] * 9 + [0x001E46, 0x0078B4, 0x5AF0FF, 0x00A0D2, 0x003C6E, 0x001432], seconds=9, scale=620, direction=78, lights=LAYOUT),
        layer("cycle", [WHITE, 0x606060, 0xD0D0D0, 0x383838, 0xA0A0A0], seconds=2.4, randomness=1, blend="multiply", lights=LAYOUT),
        layer("glow", [0x28DCFF, 0x00A0E6], seconds=4.5, scale=23, blend="lighten", lights=LAYOUT),
        layer("wave", [0x000A1E, 0x005078, 0x3CDCF0, 0x001E3C, 0x000A1E, 0x000A1E], seconds=9, scale=1300, direction=78, lights=STRIPS),
        layer("sync", [0x281E0F], lights=MATS), layer("breathe", [0x3CDCF0], seconds=9, background=0x001E32, lights=MICE)]


def arena():
    """A glow of black that multiplies is a key that goes out and comes back slowly: an ability that was used."""
    skills = {"Q W E R": 0xFF1E50, "D F": 0xFFD200, "1 2 3 4 5 6": 0x00C8FF, "B": 0xFFFFFF, "Tab Space": 0x8C3CFF}
    return [
        layer("gradient", [0x0A3CFF, 0x0A1450, 0x140A1E, 0x500A14, 0xFF1E28]),
        layer("gradient", [0x1E50FF, 0x1E1450, 0x50143C, 0xFF2832], spread=1, lights=KEYBOARDS),
        layer("map", background=0x0C0618, lights=LAYOUT), layer("comets", [0x5078FF, 0xFF505A], seconds=5, density=.35, scale=110, blend="add", lights=STRIPS),
        *(layer("sync", [color], lights=keys(names)) for names, color in skills.items()),
        layer("glow", [BLACK], seconds=8, scale=6, background=WHITE, blend="multiply", lights=keys(" ".join(skills))),
        layer("shockwave", [0x3C1EA0, 0xB4A0FF], scale=260, speed=420, thickness=40, blend="add", opacity=.35),
        layer("sync", [0x3214A0], lights=MATS), layer("heartbeat", [0xFF1E32], seconds=2.4, background=0x46060C, lights=MICE)]


def drums():
    return [
        layer("rings", [0x3C00FF, 0xC800FF, 0xFF3C96], gain=6, background=0x0A0018), layer("pulse", [0xFF3C96, 0xC83CFF], gain=8, background=0x3C0064, lights=[*MATS, *MICE]),
        layer("map", background=0x020208, lights=KEYBOARDS), layer("notes", [0x001E3C, 0x0096FF, 0x00FFD2, WHITE], gain=9, floor=.05, release=.45, blend="add", lights=KEYBOARDS),
        layer("glow", [0xFF3C96], seconds=1.2, scale=15, blend="lighten")]


def code():
    """Far columns that are slow and dim, near ones that are fast. Twice a minute the far ones fill the screen and go out."""
    return [
        layer("matrix", [0x001E08, 0x006E28, 0x00A03C], seconds=11, scale=110, density=1, background=0x000A02),
        shade([(0, .3), (14, 1), (19, 1), (21, .06), (24, .15), (30, .3)], 30, 45),
        layer("matrix", [0x002808, 0x00C83C, 0xDCFFDC], seconds=2.6, scale=34, density=.55, seed=5, blend="lighten", lights=KEYBOARDS),
        layer("spiral", dots(12, {0: 0xDCFFDC, 1: 0x00C83C, 2: 0x00641E, 6: 0x50FF78, 7: 0x00641E}, 0x001E08), seconds=14, scale=2000, reverse=1, lights=STRIPS),
        layer("steps", [0x00C83C, 0x003210, 0x50FF78, 0x006E1E], seconds=3, softness=.1, lights=[*MATS, *MICE]),
        layer("glow", [0xF0FFF0, 0x50FF78], seconds=3.5, scale=8, blend="lighten")]


def terminal():
    """Each "wipe" is a line of text. In nine turns it changes its color once, from left to right, when it is printed, and once when the screen clears."""
    lit, dim, spaces = 0xFF9600, 0x1E0A00, {"4", "8", "-", "W", "Y", "P", "D", "K", "V", "M", "RAlt"}
    lines = [[name for label, r, c, x, *_ in KEYS if r == row and 1 <= x < 16 and (name := key_name(label, c)) not in spaces] for row in range(1, 6)]
    return [
        layer("scanner", [0x8C4600], seconds=8, direction=90, scale=60, softness=.8, background=dim),
        *(layer("wipe", [dim] * (row + 1) + [lit] * (7 - row) + [dim], seconds=5, direction=0, softness=0, spread=1, lights=keys(" ".join(names)))
          for row, names in enumerate(lines)),
        layer("sync", [0xFFC850, 0xFFC850, dim, dim], seconds=1.6, lights=keys("KPEnt")),
        layer("spiral", dots(16, {0: 0xFFAA1E, 1: 0x783C00}, 0x3C1900), seconds=16, scale=2000, lights=STRIPS),
        layer("sync", [0x783700], lights=MATS), layer("breathe", [0xFF9600], seconds=4, background=0x3C1900, lights=MICE),
        layer("glow", [0xFFE6A0], seconds=2.2, scale=9, blend="lighten")]


def night():
    """Red of long waves disturbs the eye least that is used to the dark. Bright is only what you touch, and after two minutes alone nearly all goes out."""
    return [
        layer("gradient", [0x2D0000, 0x460500, 0x2D0000], direction=90, mirror=1),
        layer("sync", [0x780A00], lights=keys("F J Esc Enter Space")),
        layer("wave", [0x3C0200, 0x280000, 0x640A00, 0x280000], seconds=40, scale=2000, lights=STRIPS), layer("sync", [0x500500], lights=[*MATS, *MICE]),
        layer("heat", [BLACK, 0x5A0A00, 0xA02800, 0xC84600], seconds=6, scale=34, blend="add", opacity=.35, lights=KEYBOARDS),
        {**layer("sync", [0x505050], blend="multiply"), "when": "idle", "after": 120}]


def fir():
    """A tree on the keys, and strings of bulbs, which go in two groups that take turns."""
    red, green, gold, blue = 0xFF1414, 0x00C832, 0xFFB41E, 0x2850FF
    return [
        layer("rain", [0xDCF0FF, 0x8CB4E6], seconds=9, scale=9, density=.45, background=0x020A20),
        layer("map", background=0x030A1C, lights=LAYOUT), layer("stars", [0x5A78AA], density=.1, seconds=8, background=BLACK, blend="add", lights=LAYOUT),
        layer("cycle", [0x006E1E, 0x004B14, 0x008C28], seconds=9, randomness=1, lights=keys("7 Y U G H J V B N M")),
        layer("sync", [0xFFE678, 0xFFFFDC, 0xFFC83C], seconds=4, lights=keys("F6")), layer("sync", [0x5A2800], lights=keys("Space")),
        layer("steps", [red, 0x004B14, gold, 0x004B14, blue, 0x004B14], seconds=2.2, softness=.6, lights=keys("G J V M")),
        layer("steps", [0x004B14, blue, 0x004B14, red, 0x004B14, gold], seconds=2.2, softness=.6, seed=3, lights=keys("Y N")),
        layer("spiral", [red, red, 0x140A00, green, green, 0x140A00, gold, gold, 0x140A00, blue, blue, 0x140A00], seconds=60, scale=2000, lights=STRIPS),
        shade([(0, 1), (2, .65), (4, 1)], 4, 12, lights=STRIPS), layer("sync", [0xB4781E], lights=MATS), layer("steps", [red, green, gold, blue], seconds=2.2, softness=.6, lights=MICE),
        layer("glow", [0xFFF0B4], seconds=2.5, scale=9, blend="lighten")]


def pumpkin():
    """The face is cut out: the candle, a fire over the whole desk, shows only through it."""
    face = "3 4 E 9 0 O H X C B N , ."
    return [
        layer("plasma", [0x14002D, 0x6400B4, 0x14002D, 0x328200], seconds=24, scale=420), layer("fireflies", [0xC8FF28, 0xFFB400], density=.35, seconds=30, background=BLACK, blend="add"),
        layer("sync", [0x3C0F00], lights=LAYOUT), layer("sync", [0x005A14], lights=keys("F5 F6")),
        layer("sync", [0xFFB432], lights=keys(face)),
        layer("cycle", [WHITE, 0xB4B4B4, 0xF0F0F0, 0xC8C8C8, 0xE6E6E6, 0xA0A0A0], seconds=2.5, blend="multiply", lights=keys(face)),
        shade([(0, 1), (17, 1), (17.8, .12), (18.4, .12), (19.2, 1), (60, 1)], 60, 60, lights=keys("3 4 E 9 0 O")),
        layer("cycle", [0xFF7800, 0x963200, 0xF06E00, 0xB44600, 0xDC5A00], seconds=2.5, lights=[*MATS, *MICE]),
        layer("glow", [0xFF6400], seconds=2, scale=7, blend="lighten")]


def snakes():
    """One on each device, and apples on the keys."""
    return [
        layer("snake", [0xB4FF50, 0x28DC28, 0x008C3C], seconds=16, scale=330, spread=1, background=0x00140A),
        layer("stars", [0xFF1E1E], density=.05, seconds=9, background=BLACK, blend="lighten", lights=KEYBOARDS),
        layer("spiral", dots(16, {0: 0xB4FF50, 1: 0x50E63C, 2: 0x28C828, 3: 0x008C3C, 8: 0xFF1E1E}, 0x00140A), seconds=12, scale=2000, lights=STRIPS),
        layer("sync", [0x005A1E], lights=MATS), layer("breathe", [0xFF1E1E], seconds=3, background=0x3C0505, lights=MICE),
        layer("glow", [0xFFDC3C], seconds=1.5, scale=9, blend="lighten")]


# (name, what it is and does, for the window, and the function that makes it). "simulated" and "computed" stand only where that is true, see the top
# A session of work or of a film, for lights in one room: see session(). The colors of a day, by the share of it that is over
DAY = [(0, 0xFF5A1E), (.12, 0xFF9646), (.35, 0xFFD2A0), (.5, 0xFFE6C8), (.65, 0xFFD2A0), (.88, 0xFF8232), (1, 0xE63C14)]
DUSK, LAMP, NOON = 0x120C07, 0x4A443C, .6  # what is always there, the light to work in, and how strong the sun is
STOPS, WIDE = 16, .09  # the sun wanders over so many places, each a bell in time that is so wide. 1 is from the left end of the desk to the right


def session():
    """A sun that goes over the desk once in 50 minutes, over a quiet light to work in. A film or game that fills the screen covers both with the light of the
    screen, and the session goes on below. Keys send a wave through the room, by the true way to each light."""
    length, slow, frames = 3000., 120., {}  # slow: a dawn of two minutes, and a dusk of four
    for n in range(STOPS):
        x = n / (STOPS - 1)
        moments = sorted({min(max(x + k * WIDE / 2, 0.), 1.) for k in range(-6, 7)})  # three widths to each side: 1 % is left there
        colors = [(at, between(DAY, at)) for at in moments]
        frames[f"color {n + 1}"] = [{"at": round(at * length, 2), "value": scaled(color, NOON * exp(-.5 * ((at - x) / WIDE) ** 2) if abs(at - x) < 2.9 * WIDE else 0)} for at, color in colors]
    frames["opacity"] = [{"at": 0, "value": 0}, {"at": slow, "value": 1}, {"at": length - 2 * slow, "value": 1, "curve": "soft"}, {"at": length, "value": 0}]

    def once(**some):
        return {"begin": length, "once": True, "frames": some}
    film = {"only": {"name": "fullscreen", "above": .5}}
    return [layer("sync", [DUSK]),
            layer("sync", [LAMP], timeline=once(opacity=frames["opacity"])),
            layer("gradient", [BLACK] * STOPS, blend="screen", timeline=once(**frames)),
            layer("sync", [BLACK], **film),
            layer("screen", opacity=.5, **film),
            layer("water", [0xFFB46E, 0xFFE6C8], speed=700, thickness=180, decay=3, strength=2, damping=0, background=0, blend="screen", opacity=.14)]


SCENES = [
    ("Total Eclipse", "The moon's shadow crosses the desk from left to right in a minute. In the dark the stars come out, the corona stands on the keyboard and the strip shows sunset "
     "all around, then the light breaks out on the left.", eclipse),
    ("Lighthouse", "A slow sea at night. The beam comes round every ten seconds, over the strip, the laptop and the keyboard. The mouse is the buoy with its red light.", lighthouse),
    ("Two Tides", "A day in a minute: the sea comes up the keyboard row by row, with foam at its edge, and goes again, twice. The sand it leaves is wet, then dries. "
     "Meanwhile the moon goes once around the strip. The waves that your keys make are simulated.", tide),
    ("Stained Glass", "A window of colored glass, a pane for each key. The sun wanders behind it, and the strip shows the colors it throws on the walls. The mouse is a candle.", glass),
    ("Night Windows", "A town at night from above. Each key is a window: lamps go on and off, some have a blue screen. White and red cars drive around the strip, and the mouse is the traffic light.", windows),
    ("Synchronous Fireflies", "Six flashes together, then nine dark seconds, as some kinds of firefly do it. Mist drifts along the strip, and the mouse is one that answers in the dark.", fireflies),
    ("Five Bells", "Five bells of the keyboard ring the changes: in each round neighbors swap places, until after ten rounds they stand in order again. No two rounds are the same. "
     "Their sound spreads over the laptop and the strip.", bells),
    ("Night Train", "From the window of a night train: lamps rush by up close, the lights of towns drift by far away, both from right to left, and rain runs down the glass. The strip is the lamp in the carriage.", train),
    ("Kintsugi", "A green bowl that broke and was mended with gold. Light runs along its cracks, and each key you press is another one.", kintsugi),
    ("Final Approach", "Landing at night. The runway lies on the keyboard with its green threshold and red end, a light runs up its middle, and the town lies on the laptop. Blue lights pass on the strip. "
     "Two white and two red on F9 to F12 mean: the height is right.", approach),
    ("Orrery", "Mercury, Venus, Earth and Mars go around the strip, with their years in true proportion. The mousepad and the mouse are the sun, and stars are on the keys.", orrery),
    ("Box Breathing", "Four seconds in, four hold, four out, four hold. The keys fill and empty, and a light goes around the strip once in each breath.", breath),
    ("Calling in Morse", "CQ V4, a call to anyone who hears it, goes out from the mouse as rings of light, long and short, over the keyboard, the laptop and the strip.", morse),
    ("Shy Reef", "Shallow water, with simulated waves. Fish and corals hide while you type. Leave the keyboard alone for some seconds and they come out.", reef),
    ("Forge", "Your typing heats the keys, in the colors that glowing iron has by physics. The strip glows with the temperature of the processor, and the mouse is a piece that cools down.", forge),
    ("Weather Front", "A blue day clouds over, rain and distant lightning come, and then a rainbow stands on the strip in the evening light. It takes a minute.", front),
    ("Pendulum Waves", "Twelve pendulums on the keyboard, each a little faster than the one to its left. Waves, zigzags and disorder come of it, and after a minute they all swing together again.", pendulums),
    ("Watered Silk", "Two sets of fine stripes lie over each other and move slowly. Where they meet, broad folds appear and wander.", moire),
    ("Fresh Snow", "Snow lies on the keyboard and falls on the laptop and the strip. Each key you press leaves a footprint, which fills with snow again in ten seconds. The mouse is a lantern.", snow),
    ("Watercolor", "White paper. Each key puts down a drop of paint that runs and mixes as real paint does, darker where two meet, and dries away. The strip and the mouse show the paint box.", watercolor),
    ("Rain on the Window", "Lamps of a town, out of focus behind a wet pane, with drops that run down. A key makes one more drop, and head and tail lights go by on the strip.", pane),
    ("Aurora over a Lake", "Northern lights stand over the laptop, and the keyboard is the lake that mirrors them. Your keys make waves on it, which are simulated. The mouse is the campfire on the shore.", lake),
    ("Dancing Skyline", "The windows of a town at night light up as high as the music plays, and the strip is the sky above it, with rings of color on each beat.", skyline),
    ("Glowing Coals", "A bed of coals, in the colors that they have by physics between 800 and 1250 kelvin. Each key blows on them, and sparks fly up.", embers),
    ("Above the Clouds", "Morning, seen from an airplane: clouds in white and rose, with the blue between them. The sun goes around the strip in a minute.", clouds),
    ("Sonar", "Each key sends out a ping, a simulated wave that comes back from the edges of the desk. On the laptop the sweep goes around, and the strip is the deep sea.", sonar),
    ("Glowing Surf", "A warm night at the sea, with plankton that glows where the water moves: in each wave that rolls in, and around the keys you press. Stars stand over it on the laptop.", surf)]

# The same for other shelves than "Scenes": (category, name, what it is and does, function)
OTHERS = [
    ("Gaming", "Arena", "For games with abilities on Q W E R. One that you used goes dark and fills again in eight seconds, whatever the game says. Blue has its base on the left of the desk, red on the right.", arena),
    ("Music", "Drums and Notes", "The strip, the mousepad and the mouse beat with the drums, and the keys play the notes.", drums),
    ("Retro", "Code Rain", "Fast columns of code in front of slow ones. The far ones fill the screen twice a minute, then it clears. Keys that you press stay bright for some seconds.", code),
    ("Retro", "Amber Terminal", "An old amber screen prints five lines of text on the keyboard, one after the other, then clears it and starts again. The cursor blinks on the number pad.", terminal),
    ("Focus", "Ambient Focus", "A session of 50 minutes for the strip behind the monitor and the lights around the desk together. A small sun rises at the left end, passes behind the "
       "monitor and sets at the right, over a quiet light to work in; when only dusk is left, the time is over. A film or game that fills the screen lights the wall and the room instead. "
       "Your keys send a soft wave over the desk and up the wall. With a tempo of 200 % it lasts 25 minutes.", session),
    ("Focus", "Night Shift", "Very dim red, for a dark room. F, J, Esc, Enter and Space stand out a little, it gets warmer only where you type, and after two minutes alone nearly all goes out.", night),
    ("Seasonal", "Holiday Lights", "A fir tree with a star and colored bulbs stands on the keyboard. Snow falls on the laptop, and a string of bulbs goes around the desk.", fir),
    ("Seasonal", "Pumpkin Glow", "A carved face on the keyboard with a candle behind it. Now and then it closes its eyes. Fog and small lights drift over the rest of the desk.", pumpkin),
    ("Retro", "Snake", "A snake winds through the keys of each keyboard, with apples on its way, and another one goes around the strip.", snakes)]
