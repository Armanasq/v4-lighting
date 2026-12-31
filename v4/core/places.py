"""Ready-made places for a strip in the room: along the ceiling, round a door, on each step of the stairs. Each makes the segments of segments.py from a few
numbers, and what nobody said follows from the size of the room.

"place" of a strip in desk.py is what was said: {"kind": "ceiling", "below": 80}. ASKS has the questions of each kind, answers() fills in the rest and
pieces() gives the lines, in the order of the data. room.lay() puts them where the kind of place is and room.follow() does so again when the room changes.

Lines are in the frame of the place, in mm. On a wall: x to the right as seen from inside the room, 0 in the middle of the thing, y from the wall into the
room, z up from the lower end of the thing. For the whole room: x and y from the middle of the floor as in room.py, z from the floor. For an edge of the desk
as in desk.py, without heights, which its surface says. "aim" is seen in the same frame, so "front" is away from the wall.

The two other places, behind a monitor and round the desk, have values of their own in desk.py: behind_screen() and along().
"""
import math
from dataclasses import dataclass, replace
from itertools import pairwise

WALL = {"back": "Wall behind the desk", "right": "Right wall", "front": "Wall opposite the desk", "left": "Left wall"}
FLOOR = "back left", "back right", "front right", "front left"  # corners from above, clockwise
CORNERS = "bottom left", "top left", "top right", "bottom right"  # of something on a wall, clockwise as seen from inside the room
SIDES = {4: "All four sides", 3: "Three sides", 2: "Two sides", 1: "One side"}
WAYS = {"right": (1, 0, 0), "left": (-1, 0, 0), "front": (0, 1, 0), "back": (0, -1, 0), "up": (0, 0, 1), "down": (0, 0, -1)}
OFF = 5  # mm from a wall to the strip on it
TAPE, UNDER = 10, 30  # mm: how wide a strip is, and from the edge of the desk to one below it, as in desk.py


@dataclass(frozen=True)
class Ask:
    """One question. `usual` is the answer where nobody gave one, or room size -> that. `options`: {value: words}, else it is a number in mm, or without a
    unit if `plain`."""
    key: str
    label: str
    usual: object
    least: float = 0
    most: float = 20000
    options: dict = None
    plain: bool = False
    thing: bool = False  # says where the thing is or how large, so a thing of the room answers it

    def good(self, value):
        if self.options:
            return type(value) is type(next(iter(self.options))) and value in self.options
        return type(value) in ((int,) if self.plain else (int, float)) and self.least <= value <= self.most


@dataclass(frozen=True)
class Kind:
    label: str
    hint: str
    asks: tuple
    form: object       # answers, (width, depth, height) of the room -> ([points, ...], aim or [aim, ...])
    things: tuple = ()  # kinds of furniture that answer its questions
    frame: str = "wall"  # or room or desk
    loop: tuple = ()   # names of its corners, where it can start at each of them


def _name(words):
    return {word: word.capitalize() for word in words}


def _where(across=0, up=None, most=20000):
    """The questions about where on a wall something is."""
    return (Ask("wall", "On", "back", options=WALL, thing=True), Ask("across", "To the right of its middle", across, -20000, 20000, thing=True),
            *(() if up is None else (Ask("up", "Above the floor", up, 0, most, thing=True),)))


def _size(wide, high, deep=None):
    return (Ask("wide", "Width", wide, 50, thing=True), Ask("high", "Height", high, 50, 10000, thing=True), *(() if deep is None else (Ask("deep", "Depth", deep, 10, 5000, thing=True),)))


def _round(corners, sides=4, start=None):
    return (Ask("start", "It starts", start or corners[0], options=_name(corners)), Ask("clockwise", "And goes", True, options={True: "", False: ""}),
            Ask("sides", "Along", sides, options=SIDES))


ENDS = Ask("start", "It starts", "left", options={"left": "At the left end", "right": "At the right end"})
TURNS = Ask("zigzag", "The data runs", True, options={True: "To and fro", False: "Always the same way"})


def _loop(points, names, a):
    """Along so many sides from the corner where it starts."""
    first, way = names.index(a["start"]), 1 if a["clockwise"] else -1
    return [points[(first + way * i) % len(points)] for i in range(a.get("sides", len(points)) + 1)]


def _line(a, points):
    return points if a["start"] == "left" else points[::-1]


def _zigzag(a, lines):
    return [line[::-1] if a["zigzag"] and i % 2 else line for i, line in enumerate(_line(a, list(lines)) if "start" in a else lines)]


def _ceiling(a, room):
    x, y, z = room[0] / 2 - a["margin"], room[1] / 2 - a["margin"], room[2] - a["below"]
    return [_loop([(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)], FLOOR, a)], a["shines"]


def _walls(a, room):
    x, y, z = room[0] / 2 - OFF, room[1] / 2 - OFF, a["up"]
    way = _loop([(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)], FLOOR, a)
    into = [{(0, -1): "front", (1, 0): "left", (0, 1): "back", (-1, 0): "right"}[tuple(round((p + q) / 2 / half) for p, q, half in zip(one, two, (x, y)))] for one, two in pairwise(way)]
    return [list(pair) for pair in pairwise(way)], into if a["shines"] == "front" else a["shines"]


def _wall(a, room):
    return [_line(a, [(-a["long"] / 2, OFF, 0), (a["long"] / 2, OFF, 0)])], a["shines"]


def _frame(a, room):
    x, low, high = a["wide"] / 2 + a["away"], max(-a["away"], -a.get("up", 0)), a["high"] + a["away"]  # a door stands on the floor
    return [_loop([(-x, OFF, low), (-x, OFF, high), (x, OFF, high), (x, OFF, low)], CORNERS, a)], "front"


def _shelf(a, room):
    x, y = a["wide"] / 2, max(OFF, a["deep"] - 20)
    return _zigzag(a, [[(-x, y, a["first"] + i * a["gap"]), (x, y, a["first"] + i * a["gap"])] for i in range(a["boards"])]), "down"


def _bed(a, room):
    x, y = a["wide"] / 2 - a["inset"], a["deep"] - a["inset"]
    return [_line(a, [(-x, 0, a["height"]), (-x, y, a["height"]), (x, y, a["height"]), (x, 0, a["height"])])], "down"


def _head(a, room):
    return [_line(a, [(-a["wide"] / 2 + a["inset"], OFF, a["height"]), (a["wide"] / 2 - a["inset"], OFF, a["height"])])], a["shines"]


def _cabinet(a, room):
    x, y, low, high = a["wide"] / 2 - a["inset"], max(OFF, a["deep"] - a["inset"]), a["inset"], a["high"] - a["inset"]
    return [_loop([(-x, y, low), (-x, y, high), (x, y, high), (x, y, low)], CORNERS, a)], "back"


def _stairs(a, room):
    way, first = 1 if a["climbs"] == "right" else -1, (1 - a["steps"]) / 2
    steps = [[(way * a["tread"] * (first + i), y, a["rise"] * (i + 1) - 20) for y in (OFF, a["wide"])] for i in range(a["steps"])]
    return [line[::-1] if a["zigzag"] and i % 2 else line for i, line in enumerate(steps if a["start"] == "low" else steps[::-1])], "left" if way > 0 else "right"


def _free(a, room):
    return [[(a["from_x"], OFF, a["from_z"]), (a["to_x"], OFF, a["to_z"])]], a["shines"]


SHAPES = {"triangle": "Triangle", "square": "Square", "diamond": "Diamond", "hexagon": "Hexagon", "circle": "Circle", "star": "Star", "zigzag": "Zigzag"}


def _shape(a, room):
    """Its first corner is at the top, and it goes clockwise from there as seen from inside the room, or the other way. A zigzag goes from left to right."""
    r, name = a["size"] / 2, a["shape"]
    if name == "zigzag":
        points = [(-r + a["size"] * i / 6, OFF, r / 3 * (-1) ** i) for i in range(7)]
    else:
        count, first = {"triangle": (3, 0), "square": (4, 45), "diamond": (4, 0), "hexagon": (6, 0), "circle": (24, 0), "star": (10, 0)}[name]
        points = [(far * math.sin(turn), OFF, far * math.cos(turn)) for i in range(count + 1)
                  for far, turn in [(r * (.4 if name == "star" and i % 2 else 1), math.radians(first + 360 * i / count))]]
    return [points if a["clockwise"] else points[::-1]], "front"


def _edge(a, room):
    """Of the desk, whose size stands for that of the room here."""
    upright, on = a["side"] in ("right", "left"), a["side"] if a["on"] == "upright" else a["on"]
    long, out = room[upright] / 2 - a["gap"], room[not upright] / 2 + {"under": -UNDER - TAPE / 2, "top": -TAPE / 2}.get(on, TAPE / 2)
    out = out if a["side"] in ("right", "front") else -out
    return [_line(a, [(out, at) if upright else (at, out) for at in (-max(long, 5), max(long, 5))])], on


SHINES = Ask("shines", "It shines", "front", options={"front": "Into the room", "up": "Up", "down": "Down"})
BESIDE = Ask("away", "From its edge", 20, 0, 1000)
KINDS = {
    "ceiling": Kind("Around the ceiling", "In a cove or below the ceiling, on all sides or some", (
        Ask("below", "Below the ceiling", 100, 0, 5000), Ask("margin", "From the walls", 100, 0, 5000),
        Ask("shines", "It shines", "up", options={"up": "Up, from a cove", "down": "Down", "all": "All around"}), *_round(FLOOR)), _ceiling, frame="room", loop=FLOOR),
    "walls": Kind("Around the room", "On the walls at one height", (Ask("up", "Above the floor", 2000, 0, 10000), SHINES, *_round(FLOOR)), _walls, frame="room", loop=FLOOR),
    "wall": Kind("Along a wall", "A straight line at a height", (
        *_where(up=2000, most=10000), Ask("long", "Length", lambda room, a: room[a["wall"] in ("right", "left")] - 100, 10), SHINES, ENDS), _wall),
    "door": Kind("Around a door", "Up one side, across and down the other", (*_where(), *_size(860, 1985), BESIDE, *_round(CORNERS, 3)), _frame, ("door",), loop=CORNERS),
    "window": Kind("Around a window", "Its frame, on all sides or some", (*_where(up=900), *_size(1200, 1200), BESIDE, *_round(CORNERS)), _frame, ("window",), loop=CORNERS),
    "picture": Kind("Around a mirror or picture", "On the wall beside its frame", (*_where(up=1200), *_size(600, 800), BESIDE, *_round(CORNERS)), _frame, loop=CORNERS),
    "shelf": Kind("Shelf", "Below the front edge of each board", (
        *_where(), Ask("wide", "Width", 760, 50, thing=True), Ask("deep", "Depth", 280, 10, 5000, thing=True), Ask("boards", "Boards", 3, 1, 30, plain=True, thing=True),
        Ask("first", "Lowest above the floor", 900, 0, 10000, thing=True), Ask("gap", "From one to the next", 330, 20, 5000, thing=True), ENDS, TURNS), _shelf, ("shelf",)),
    "bed": Kind("Under a bed", "Along its sides and foot, to the floor", (
        *_where(), Ask("wide", "Width", 1600, 50, thing=True), Ask("deep", "Length", 2050, 50, 5000, thing=True), Ask("height", "Above the floor", 250, 0, 2000),
        Ask("inset", "From its edge", 50, 0, 500), ENDS), _bed, ("bed",)),
    "head": Kind("Behind the head of a bed", "Up the wall from behind it", (
        *_where(), Ask("wide", "Width", 1600, 50, thing=True), Ask("height", "Above the floor", 900, 0, 5000), Ask("inset", "From its edge", 50, 0, 500), replace(SHINES, usual="up"), ENDS), _head, ("bed",)),
    "cabinet": Kind("Wardrobe or glass cabinet", "Inside its front edge, to light what is in it", (
        *_where(up=0), *_size(800, 2000, 400), Ask("inset", "From its edge", 30, 0, 500), *_round(CORNERS, 3)), _cabinet, ("cabinet",), loop=CORNERS),
    "stairs": Kind("Stairs", "A piece under the front of each step", (
        *_where(), Ask("steps", "Steps", 14, 1, 40, plain=True), Ask("wide", "Width", 900, 50, 5000), Ask("tread", "Depth of a step", 260, 20, 2000), Ask("rise", "Height of a step", 180, 10, 1000),
        Ask("climbs", "They go up", "right", options={"right": "To the right", "left": "To the left"}), Ask("start", "It starts", "low", options={"low": "At the lowest", "high": "At the highest"}), TURNS), _stairs),
    "line": Kind("A line on a wall", "From any point to any other", (
        Ask("wall", "On", "back", options=WALL), Ask("from_x", "Start, right of the middle", -500, -20000, 20000), Ask("from_z", "Start, above the floor", 1200, 0, 10000),
        Ask("to_x", "End, right of the middle", 500, -20000, 20000), Ask("to_z", "End, above the floor", 1800, 0, 10000), SHINES), _free),
    "shape": Kind("A shape on a wall", "Triangle, hexagon, star and more", (
        Ask("shape", "Shape", "hexagon", options=SHAPES), *_where(up=1500, most=10000), Ask("size", "Size", 600, 50, 10000),
        Ask("clockwise", "It goes", True, options={True: "Clockwise", False: "The other way"})), _shape),
    "edge": Kind("One edge of the desk", "Below it, on it or on its upright edge", (
        Ask("side", "Edge", "back", options={"back": "Behind", "right": "Right", "front": "Front", "left": "Left"}),
        Ask("on", "On", "under", options={"under": "Below the desk", "upright": "Its upright edge", "top": "On the desk"}), Ask("gap", "Free at both ends", 0, 0, 2000), replace(ENDS, options={"left": "At the left or back end", "right": "At the right or front end"})), _edge, frame="desk"),
}

# The names of all places, for whoever shows them: also of those that desk.py lays by calls of their own, behind_screen() and along()
DESK = {"screen": ("Behind a monitor", "On its back, to light the wall"), "under": ("Under the edge of the desk", "3 cm from its edge, on all sides"),
        "faces": ("Under the desk, upright behind", "On the upright edge of the desk top behind, and below it on the other three sides"), "desk": ("Around the desk", "Outside its edge")}
NAMES = {**{key: label for key, (label, _) in DESK.items()}, **{key: kind.label for key, kind in KINDS.items()}}


def lights_wall(place):
    """Which of its lights a strip at this place throws at a wall: "back" for the one behind the desk, "all" for one that shines along the wall it is on, "" for none."""
    said = {ask.key: ask.usual for ask in KINDS[place["kind"]].asks} | place
    if place["kind"] == "edge":
        return "back" if (said["side"], said["on"]) == ("back", "upright") else ""
    return "all" if place["kind"] != "ceiling" and said.get("shines", "front") != "front" else ""


def clean(raw):
    """What was said about a place, without what is no answer, and whether all of it was fine. None if nobody can tell which place it is."""
    if not isinstance(raw, dict) or not isinstance(raw.get("kind"), str) or raw["kind"] not in KINDS:
        return None, False
    found, asks = {"kind": raw["kind"]}, {ask.key: ask for ask in KINDS[raw["kind"]].asks}
    for key, value in raw.items():
        if key in asks and asks[key].good(value) or key == "of" and KINDS[raw["kind"]].things and isinstance(value, str) and 0 < len(value) <= 100:
            found[key] = value
    return found, len(found) == len(raw)


def answers(place, room):
    """All answers for a place: what was said, and what is usual in a room of this (width, depth, height)."""
    found = {"kind": place["kind"]}
    for ask in KINDS[place["kind"]].asks:
        found[ask.key] = place[ask.key] if ask.key in place else ask.usual(room, found) if callable(ask.usual) else ask.usual
    return found


def pieces(place, room):
    """[([(x, y, z), ...], aim, or the surface on a desk), ...] of a place whose answers() are complete, in the order of the data."""
    lines, aim = KINDS[place["kind"]].form(place, room)
    return [(line, one) for line, one in zip(lines, aim if isinstance(aim, list) else [aim] * len(lines))]


def ways(place, room):
    """In which direction it goes from its start, clockwise and the other way, in words."""
    words, kind = {}, KINDS[place["kind"]]
    for clockwise in (True, False):
        (a, b, *_), _ = pieces({**place, "clockwise": clockwise}, room)[0]
        way = max(WAYS, key=lambda way: sum(w * (q - p) for w, p, q in zip(WAYS[way], a, b)))
        words[clockwise] = {"front": "To the front", "back": "To the back", "up": "Up", "down": "Down"}.get(way, f"To the {way}")
    return words if kind.loop else dict(next(ask.options for ask in kind.asks if ask.key == "clockwise"))
