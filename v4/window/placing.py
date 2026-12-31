"""The ready-made places for a strip as the window shows them: a card with a picture for each, its questions as fields, and what it looks like. They need no
device, so a strip can be described before it is there. The places themselves are in core/places.py, and strips.py lays the chosen strip there.

A place is what `core/places.py` calls "place": {"kind": "ceiling", "below": 80}. The QML parts are PlaceCards (which one), PlaceForm (its questions) and
StripFront (how it runs there).
"""
from itertools import pairwise
from types import SimpleNamespace

from ..core import places, room, segments
from .desk import measure, read

OWN = "own:"  # before the name of a place that the user made
TYPED = "Size as typed"
SLANT = .35  # how far something seen from the front goes aside for each mm toward who looks


def cards(data):
    """[{"key", "label", "hint", "picture", "group", "own"}] of all places, the user's own last."""
    found = [{"key": key, "label": label, "hint": hint, "group": "Monitor and desk"} for key, (label, hint) in places.DESK.items()]
    found += [{"key": key, "label": kind.label, "hint": kind.hint, "group": "Monitor and desk" if kind.frame == "desk" else "Room and furniture"} for key, kind in places.KINDS.items()]
    found.sort(key=lambda card: card["group"])
    return [*({**card, "picture": "place-" + card["key"], "own": False} for card in found),
            *({"key": OWN + name, "label": name, "hint": "Your own place", "group": "Your own", "picture": "place-" + _picture(way), "own": True} for name, way in data.get("places", {}).items())]


def key_of(way):
    """The card of how a strip lies, as desk.way_of() says it, or ""."""
    if "place" in way:
        return way["place"]["kind"]
    run = way.get("run", {"edge": ""})
    return "screen" if "screen" in way else "faces" if run.get("faces") == ["back"] else {"room": "walls"}.get(run["edge"], run["edge"])


def _picture(way):
    return key_of(way) or "line"


def fresh(data, kind):
    """A place of this kind that nobody has said anything about yet: at the first thing of the room that it fits, if there is one."""
    first = next(iter(_things(data, kind)), None)
    return {"kind": kind, **({"of": first} if first else {})}


def _things(data, kind):
    """{id: name} of what is in the room and can answer where it is and how large."""
    return {thing["id"]: thing["name"] for thing in (room.now(data) or {"things": []})["things"] if thing["kind"] in places.KINDS[kind].things}


def _words(ask, place, said, size):
    return places.ways(said, size) if ask.key == "clockwise" else ask.options


def fields(data, place, unit):
    """Its questions: [{"key", "label", "value", "options", "unit"}], a list to choose from if it has options, else a number to type."""
    (said, size), things = room.answered(data, place), _things(data, place["kind"])
    of = place.get("of") if place.get("of") in things else None
    found = [{"key": "of", "label": "Which one", "value": things.get(of, TYPED), "options": [*things.values(), TYPED], "unit": ""}] if things else []
    for ask in places.KINDS[place["kind"]].asks:
        if ask.thing and of:
            continue
        words = _words(ask, place, said, size) if ask.options else {}
        found.append({"key": ask.key, "label": ask.label, "value": words[said[ask.key]] if words else str(said[ask.key]) if ask.plain else measure(said[ask.key], unit),
                      "options": list(words.values()), "unit": "" if words or ask.plain else unit})
    return found


def told(data, place, key, text, unit):
    """The place with this answer as it was typed or chosen, and what there is to say about it. None if it is no answer."""
    if key == "of":
        of = next((id for id, name in _things(data, place["kind"]).items() if name == text), None)
        return {**{k: v for k, v in place.items() if k != "of"}, **({"of": of} if of else {})}, ""
    ask, (said, size) = next(ask for ask in places.KINDS[place["kind"]].asks if ask.key == key), room.answered(data, place)
    if ask.options:
        value = next((value for value, words in _words(ask, place, said, size).items() if words == text), None)
        return None if value is None else ({**place, key: value}, "")
    value = read(text, "" if ask.plain else unit)
    if value is None:
        return None
    good = min(max(value, ask.least), ask.most)
    show = (lambda number: str(round(number))) if ask.plain else lambda number: f"{measure(number, unit)} {unit}"
    return {**place, key: round(good) if ask.plain else round(good, 2)}, "" if show(good) == show(value) else f"{ask.label} can be {show(ask.least)} to {show(ask.most)}."


def seen(data, place, unit, length=None, lights=0, tape=10.):
    """How the strip runs there, for StripFront: things on a wall from the front, the ceiling and the desk from above. In mm, y down from the middle of the
    picture. `length`: how long the strip is, if it is known, and `lights` how many it has."""
    (said, size), kind = room.answered(data, place), places.KINDS[place["kind"]]
    parts = [{"points": points, "on": "free"} for points, _ in places.pieces(said, size)]
    near, above = min((p[1] for part in parts for p in part["points"]), default=0), kind.frame != "wall"

    side = SLANT if said.get("climbs") == "right" else -SLANT  # across the way that stairs go up, as along it one step would hide the next

    def flat(point):
        return (point[0], point[1]) if above else (point[0] + side * (point[1] - near), -point[2] + SLANT * (point[1] - near))
    around, thing = [flat(point) for part in parts for point in part["points"]], {}
    if above or "high" in said:
        wide, high = size[:2] if above else (said["wide"], said["high"])
        thing = {"x": -wide / 2, "y": -high / 2 if above else -high, "wide": wide, "high": high, "name": "Your desk" if kind.frame == "desk" else "Room" if above else ""}
        around += [(thing["x"], thing["y"]), (thing["x"] + wide, thing["y"] + high)]
    low, high = ([end(axis) for axis in zip(*around)] for end in (min, max))
    middle = [(a + b) / 2 for a, b in zip(low, high)]

    def put(point):
        return [round(at - mid, 2) for at, mid in zip(flat(point), middle)]
    long = sum(map(segments.long, parts))
    runs = segments.runs(SimpleNamespace(leds=range(lights or 1), together=False), parts, length, put)
    corners = []
    for name in kind.loop:
        (first, *_), _ = places.pieces({**said, "start": name}, size)[0]
        x, y = put(first)
        corners.append({"x": x, "y": y, "corner": name.capitalize(), "start": name == said["start"]})
    if not kind.loop and runs:
        corners = [{"x": runs[0]["a"][0], "y": runs[0]["a"][1], "corner": "", "start": True}]
    if thing:
        thing.update(x=thing["x"] - middle[0], y=thing["y"] - middle[1])
    return {"long": round(long, 2), "off": round(long - length, 2) if length else 0, "wide": max(high[0] - low[0], 1), "high": max(high[1] - low[1], 1), "thing": thing, "corners": corners, "lines": [[put(a), put(b)] for part in parts for a, b in pairwise(segments.line(part))],
            "end": runs[-1]["b"] if runs else [0, 0], "caption": "Seen from above" if above else "Seen from inside the room",
            "view": {"runs": runs, "first": -1, "seen": lights, "tape": tape}, "says": f"{kind.label}, {measure(long, unit)} {unit} in {len(parts)} {'part' if len(parts) == 1 else 'parts'}"}


def unsure(data, place):
    """What to say as long as nobody has said how large the room is, and the place is in it."""
    return "" if room.now(data) or places.KINDS[place["kind"]].frame == "desk" else (
        "Nobody has said yet how large your room is, so this is for a usual one. Type its size on the page Room, and the strip follows.")


def trouble(off, say, slack):
    """What to say if a strip is `off` mm shorter than its way, or longer if that is negative. `slack`: see segments.py."""
    return "" if abs(off) < slack else f"The strip is {say(off)} shorter than the way, so it ends that far before the end of it." if off > 0 else f"The strip is {say(-off)} longer than the way. The rest is at its end."
