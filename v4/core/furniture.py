"""What can stand in a room: its usual measures, where those come from, and its shape.

    kind = KINDS["desk"]
    kind.size, kind.details["top"].usual, kind.source      the standard size, and who says so
    kind.shape((1200, 900, 740), {"top": 25, "legs": 50})   its parts in mm

Every measure is only where a new thing starts: the size and the details are fields of the thing in looks.json, and the
user can change each. Only what no light notices is drawn as it comes: the stand of a monitor, the foot of a chair. `source` names a standard where there is one. The standards are not free to read: what is cited of
them here was read in other publications. Where there is no standard it says so, and names a product or calls it usual.
"""
import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Part:
    """A box, or an upright cylinder that fills it, in mm from the middle of the thing's bottom."""
    shape: str
    low: tuple   # x, y, z
    high: tuple
    shade: float = 1.  # how bright its color is beside the thing's own


@dataclass(frozen=True)
class Detail:
    label: str
    usual: float  # mm
    least: float
    most: float


@dataclass(frozen=True)
class Kind:
    label: str
    size: tuple          # width, depth, height
    color: int
    source: str
    form: object         # (width, depth, height, **details) -> [(shape, low, high, shade)]
    details: dict = field(default_factory=dict)
    bears: bool = False  # other things can stand on it
    wall: bool = False   # hangs on a wall
    aim: str = ""        # it can be a light, and usually shines this way
    z: float = 0.        # the usual height of its bottom

    def usual(self):
        return {name: detail.usual for name, detail in self.details.items()}

    def shape(self, size, details):
        """[Part, ...]. Details that don't fit into the size are cut off at it."""
        wide, deep, high = size
        ends, found = ((-wide / 2, wide / 2), (-deep / 2, deep / 2), (0, high)), []
        for shape, low, top, shade in self.form(wide, deep, high, **details):
            low, top = (tuple(min(max(v, a), b) for v, (a, b) in zip(end, ends)) for end in (low, top))
            if all(b - a > .5 for a, b in zip(low, top)):
                found.append(Part(shape, low, top, shade))
        return found


def screen(diagonal, across=16, down=9):
    """Width and height in mm of the picture of a screen, from its diagonal in inches and its shape."""
    unit = diagonal * 25.4 / math.hypot(across, down)
    return across * unit, down * unit


def _box(x0, y0, z0, x1, y1, z1, shade=1.):
    return "box", (x0, y0, z0), (x1, y1, z1), shade


def _round(wide, deep, z0, z1, shade=1.):
    return "cylinder", (-wide / 2, -deep / 2, z0), (wide / 2, deep / 2, z1), shade


def _whole(w, d, h):
    return [_box(-w / 2, -d / 2, 0, w / 2, d / 2, h)]


def _board(w, d, h, top, legs):
    x, y = w / 2, d / 2
    return [_box(-x, -y, h - top, x, y, h), *(_box(a, b, 0, a + legs, b + legs, h - top, .6) for a in (-x, x - legs) for b in (-y, y - legs))]


def _chair(w, d, h, seat, cushion, back):
    x, y = .42 * w, d / 2
    return [_round(w, d, 0, 60, .7), _round(60, 60, 60, seat - cushion, .7), _box(-x, back - y, seat - cushion, x, y, seat), _box(-x, -y, seat, x, back - y, h)]


def _monitor(w, d, h, screen, thick):
    y = d / 2
    return [_box(-w / 2, -thick / 2, h - screen, w / 2, thick / 2, h), _box(-30, -thick / 2 - 30, 12, 30, -thick / 2, h - screen / 2), _box(-.2 * w, -y, 0, .2 * w, y, 12)]


def _speakers(w, d, h, each):
    return [_box(-w / 2, -d / 2, 0, each - w / 2, d / 2, h), _box(w / 2 - each, -d / 2, 0, w / 2, d / 2, h)]


def _shelf(w, d, h, board, gap):
    x, y, inside = w / 2, d / 2, w / 2 - board
    count = max(1, round((h - board) / gap))
    return [_box(-x, -y, 0, -inside, y, h), _box(inside, -y, 0, x, y, h), _box(-inside, -y, 0, inside, 5 - y, h),
            *(_box(-inside, 5 - y, at, inside, y, at + board) for at in ((h - board) * i / count for i in range(count + 1)))]


def _sofa(w, d, h, seat, arms, back, legs):
    x, y = w / 2, d / 2
    return [_box(arms - x, back - y, legs, x - arms, y, seat), _box(-x, -y, legs, x, back - y, h),
            *(_box(a, back - y, legs, a + arms, y, min(h, seat + 200)) for a in (-x, x - arms))]


def _bed(w, d, h, top, mattress):
    x, y = w / 2, d / 2
    return [_box(-x, -y, 0, x, 50 - y, h, .5), _box(-x, 50 - y, 80, x, y, top - mattress, .5), _box(-x, 50 - y, top - mattress, x, y, top)]


def _plant(w, d, h, pot, crown):
    return [_round(.55 * w, .55 * d, 0, pot, .8), _round(50, 50, pot, h - crown, .6), _round(w, d, h - crown, h)]


def _lamp(w, d, h, shade, pole):
    return [_round(.8 * w, .8 * d, 0, 25, .3), _round(pole, pole, 25, h - shade, .3), _round(w, d, h - shade, h)]


_USUAL = "No standard. A usual size"
KINDS = {
    "desk": Kind("Desk", (1200, 800, 740), 0xB08D62, "EN 527-1: 740 mm high, give or take 20, if it can't be adjusted, and usually 800 deep",
                 _board, {"top": Detail("Thickness of the top", 25, 5, 200), "legs": Detail("Width of the legs", 50, 5, 1000)}, True),
    "chair": Kind("Chair", (600, 600, 1150), 0x2B2D33, "EN 1335-1: seat height from 420 to 510 mm for an office chair. The rest is a usual size",
                  _chair, {"seat": Detail("Height of the seat", 465, 100, 1200), "cushion": Detail("Thickness of the seat", 80, 5, 400), "back": Detail("Thickness of the back", 70, 5, 400)}),
    "monitor": Kind("Monitor", (610, 200, 460), 0x18191C, "27 inch, 16:9: the picture is 598 x 336 mm. Its frame and stand are a usual size",
                    _monitor, {"screen": Detail("Height of the screen", 350, 50, 3000), "thick": Detail("Thickness of the screen", 45, 2, 500)}),
    "tv": Kind("TV", (1230, 60, 700), 0x111214, "55 inch, 16:9: the picture is 1218 x 685 mm. Its frame is a usual size", _whole, wall=True, z=900),
    "pc": Kind("PC", (220, 450, 460), 0x222429, _USUAL + " of a case for an ATX board, which is 305 x 244 mm (ATX specification 2.2)", _whole, bears=True),
    "speakers": Kind("Speakers", (1000, 200, 290), 0x26272B, _USUAL + " of bookshelf speakers", _speakers, {"each": Detail("Width of each speaker", 170, 20, 2000)}),
    "shelf": Kind("Shelf", (800, 280, 2020), 0xD9D2C5, "No standard. That of IKEA's BILLY, 80 x 28 x 202 cm", _shelf,
                  {"board": Detail("Thickness of the boards", 18, 2, 100), "gap": Detail("From one board to the next", 330, 50, 3000)}, True),
    "sofa": Kind("Sofa", (2000, 900, 820), 0x596273, _USUAL + " for three", _sofa, {
        "seat": Detail("Height of the seat", 440, 50, 1200), "arms": Detail("Width of the arms", 200, 0, 1000),
        "back": Detail("Thickness of the back", 230, 5, 1000), "legs": Detail("Height of the legs", 60, 0, 500)}),
    "bed": Kind("Bed", (1600, 2050, 1000), 0xC9CCD4, _USUAL + " of a mattress, 1600 x 2000 mm, with a headboard", _bed,
                {"top": Detail("Height of the mattress's top", 520, 50, 1500), "mattress": Detail("Thickness of the mattress", 200, 10, 600)}),
    "table": Kind("Table", (900, 550, 450), 0x8F6B47, "No standard. That of IKEA's LACK coffee table, 90 x 55 x 45 cm. A dining table is usually 740 mm high",
                  _board, {"top": Detail("Thickness of the top", 50, 5, 200), "legs": Detail("Width of the legs", 50, 5, 1000)}, True),
    "cabinet": Kind("Cabinet", (800, 400, 750), 0xE4E1DB, _USUAL, _whole, bears=True),
    "plant": Kind("Plant", (450, 450, 1000), 0x4E7A46, _USUAL, _plant, {"pot": Detail("Height of the pot", 280, 10, 2000), "crown": Detail("Height of the leaves", 550, 10, 5000)}),
    "window": Kind("Window", (1200, 60, 1200), 0x2A3442, _USUAL, _whole, wall=True, z=900),
    "door": Kind("Door", (860, 40, 1985), 0xE8E4DC, "DIN 18101: a leaf of 860 x 1985 mm, about 40 thick", _whole, wall=True),
    "floor lamp": Kind("Floor lamp", (320, 320, 1600), 0xE9E4D8, _USUAL, _lamp,
                       {"shade": Detail("Height of the shade", 280, 10, 2000), "pole": Detail("Width of the pole", 25, 2, 300)}, aim="all"),
    "bulb": Kind("Bulb", (60, 60, 110), 0xF4F2EC, "A60: a bulb 60 mm wide, as its name says. The length is a usual one",
                 lambda w, d, h: [_round(w, d, 0, h)], aim="all", z=2200),
    "light panel": Kind("Light panel", (300, 30, 300), 0xF4F4F4, _USUAL, _whole, wall=True, aim="front", z=1200),
    "light bar": Kind("Light bar", (450, 30, 30), 0xEDEDED, _USUAL, _whole, aim="up"),
    "wall strip": Kind("Light strip", (2000, 10, 10), 0xF0F0F0, _USUAL + ": most strips are 10 mm wide", lambda w, d, h, band: [],
                       {"band": Detail("Width of the strip", 10, 1, 200)}, wall=True, aim="front", z=2000),
}
# The room itself. German building codes ask for at least 2400 mm in rooms to live in; 2500 is a usual height.
ROOM = {"width": (1000, 20000, 4000), "depth": (1000, 20000, 3500), "height": (1800, 8000, 2500)}  # least, most, usual

# Height in mm of the devices on a desk, above which their lights are. Makers rarely publish it: usual ones. "tall" in the
# desk arrangement is the user's.
TALL = {"keyboard": 32, "keypad": 32, "mousepad": 4, "mouse": 38, "headset": 180, "laptop": 22, "strip": 4, "other": 40}
HANGS = 20  # mm that a strip around the edge of a desk hangs below its board, until the arrangement says "z"


if __name__ == "__main__":  # python3 -m v4.core.furniture
    assert [round(v) for v in screen(27)] == [598, 336] and [round(v) for v in screen(55)] == [1218, 685]
    for name, kind in KINDS.items():
        for part in kind.shape(kind.size, kind.usual()):
            assert all(a < b for a, b in zip(part.low, part.high)), name
        assert all(d.least <= d.usual <= d.most for d in kind.details.values()), name
    print("ok:", len(KINDS), "kinds")
