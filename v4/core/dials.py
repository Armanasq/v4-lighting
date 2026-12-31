"""The few sliders of ambient light: how bright it is, how quick, and how much of it each place gets. They change the settings of the layers, see engine/kinds.py for how
such a look is built, so all of them can be changed one by one in the Studio as well."""
import math

DARKER = {"behind": "Darker: monitor", "desk": "Darker: desk", "gear": "Darker: keys", "room": "Darker: room"}

HEARS = "spatial", "halo", "score", "mirror"    # effects of engine/made.py that follow the music
OWN = "screen", *HEARS      # those that have a brightness of their own, .5 as they are and 1 for all that the lights can give


def darker(place):
    """The layer that takes light away from this place, by its strength."""
    return {"pattern": "sync", "colors": [0], "lights": [{"group": place}], "label": DARKER[place]}


def _lit(layers):
    """The layers from which the light comes. The others only take some of it away, or lie above."""
    found = [one for one in layers if one.get("on", True) and "only" not in one and one.get("blend", "normal") == "normal" and one["pattern"] != "map" and any(one.get("colors", [1]))]
    return [one for one in found if one["pattern"] == "screen"] or found


def _most(layers):
    """The strongest color part of all their colors, 1 to 255."""
    return max((color >> shift & 255 for one in layers for color in one.get("colors", [0xFFFFFF]) for shift in (0, 8, 16)), default=255)


def _darker(layers, place):
    return next((one for one in layers if one["pattern"] == "sync" and not any(one.get("colors", [1])) and one.get("lights") == [{"group": place}]), None)


def dials(layers):
    """What the window offers for ambient light, each 0 to 1: {"light", "speed" (None if it follows neither the screen nor, as Spatial Music does, the sound), "places": {place: its share}}."""
    lit = _lit(layers)
    follows = next((one for one in lit if one["pattern"] == "screen"), None)
    hears = next((one for one in lit if one["pattern"] in HEARS), None)
    slow = follows and follows.get("ease", 0.) + .3 * follows.get("smooth", .3)
    dark = {place: _darker(layers, place) for place in DARKER}
    return {"light": (follows or hears).get("light", .5) if follows or hears else max((one.get("opacity", 1.) for one in lit), default=0.) * _most(lit) / 255,
            "speed": max(0., 1 - (math.sqrt(.09 + 4.8 * slow) - .3) / 2.4) if follows else 1 - hears.get("smooth", .3) if hears else None,  # turn() backwards
            "places": {place: 1 - one.get("opacity", 1.) if one and one.get("on", True) else 1. for place, one in dark.items()}}


def turn(layers, what, part):
    """Set one of dials(): "light", "speed" or a place."""
    lit = _lit(layers)
    if what == "speed":  # at 0 a cut takes about 3 s, at 1 nothing is held back
        for one in lit:
            one.update({"smooth": round(1 - part, 3), **({"ease": round(1.2 * (1 - part) ** 2, 3)} if one["pattern"] == "screen" else {})})
    elif what == "light" and any(one["pattern"] in OWN for one in lit):
        for one in lit:
            one.update({"light": part} if one["pattern"] in OWN else {})
    elif what == "light" and lit:  # its colors as bright as they can be once, and then only how much of them shows: so no hue gets lost at the dark end
        most, strongest = _most(lit), max(one.get("opacity", 1.) for one in lit) or 1.
        for one in lit:
            if "colors" in one:
                one["colors"] = [sum(min(255, round((color >> shift & 255) * 255 / most)) << shift for shift in (0, 8, 16)) for color in one["colors"]]
            one["opacity"] = round((one.get("opacity", 1.) or 1.) / strongest * part, 3)
    elif what in DARKER:
        one = _darker(layers, what)
        if not one:
            one = darker(what)
            one["id"] = max((other.get("id", 0) for other in layers), default=0) + 1
            layers.insert(1 + max((n for n, other in enumerate(layers) if any(other is each for each in lit)), default=-1), one)
        one.update(on=True, opacity=round(1 - part, 3))
