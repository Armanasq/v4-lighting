"""Kinds of ambient light: ready-made looks for what somebody does at the screen. samples.py has them with the others, and the window shows them as a list of their own.

A kind is layers like any look. At the bottom is where its light comes from: the screen, the sound, the hour, or nothing that changes. Above it lies black, one layer for
each place that gets less of it, and its strength is a slider in the Studio: regions.PLACES knows which lights are behind the monitor, round the desk, in the room, or a keyboard.

What each is for, and by how much it differs from the others, is a table in tests/kinds_check.py that is measured there. A new one gets a row there first:
one that no number can tell from another is only another name. docs/dev/KINDS.md says what was read, and which were left out.

How strong a light is stands here as the devices get it, 0 to 1. Half of that is about a fifth of the light.
"""
from ..core import regions
from ..core.dials import DARKER
from ..core.palettes import white
from .scenes import layer, session

WARM, SOFT, DAY = 2200, 3000, 5000  # kelvin
# How much light and how warm that of an office is through the day: (hour, kelvin, share of the most light). In the evening little and warm light, as lighting
# research advises it (Brown and others 2022). It knows the clock and not the sun
OFFICE = (0, 2200, .07), (5, 2200, .07), (7, 3000, .25), (9, 5000, .55), (16, 5000, .55), (18, 3800, .4), (20, 2900, .2), (22, 2200, .07), (24, 2200, .07)


def places(**shares):
    """The layers that leave each place its share of what is below: behind, desk, gear, room."""
    assert shares.keys() <= DARKER.keys() <= regions.PLACES.keys()
    return [layer("sync", [0], opacity=round(1 - share, 2), lights=[{"group": place}], label=DARKER[place]) for place, share in shares.items()]


def screen(**said):
    return layer("screen", label="Your screen", **said)


def through_the_day():
    """A color for each half hour from midnight to midnight."""
    found = []
    for n in range(49):
        hour = n / 2
        (a, warm, little), (b, cold, much) = next((p, q) for p, q in zip(OFFICE, OFFICE[1:]) if p[0] <= hour <= q[0])
        share = (hour - a) / (b - a)
        found.append(white(1 / ((1 - share) / warm + share / cold), little * (much / little) ** share))  # by 1 / kelvin and by ratios of light: such steps look about equal
    return found


def cinema():
    """BT.2035: D65 and a tenth of the white of the screen behind it. White is what the lights make of 255, 255, 255, and a tenth of it is 89."""
    return [layer("sync", [0x595959], label="White light"), *places(desk=0, gear=0, room=0)]


def movie():
    return [screen(depth=.12, smooth=.8, ease=.35), *places(behind=.85, desk=.45, gear=0, room=.35)]


def game():
    return [screen(depth=.05, smooth=.05, vivid=1.3), *places(gear=.8)]


def competitive():
    return [screen(depth=1, smooth=1, ease=1.2, vivid=.5), *places(behind=.55, desk=0, gear=0, room=0),
            layer("map", keys={"W A S D": 0x808080, "Space LShift LCtrl": 0x404040}, label="Keys of the game")]


def sport():
    return [screen(depth=.6, smooth=.8, ease=.36, vivid=.9, glow=.6), *places(desk=.9, gear=.4, room=.7)]


def office():
    return [layer("sync", through_the_day(), signal={"name": "hour", "as": "color"}, label="Light through the day"), *places(desk=.6, gear=.5)]


def night():
    return [layer("sync", [white(WARM, .08)], label="Dim warm light"), *places(desk=0, gear=.75, room=0)]


def reading():
    return [layer("sync", [white(SOFT)], label="Warm white light"), *places(gear=.35)]


def music():
    return [screen(depth=.4, smooth=.6, ease=.3, vivid=1.4, glow=1),
            layer("rings", [0x606060, 0xFFFFFF, 0xFFFFFF], background=0x606060, scale=1100, speed=1400, room=1, blend="multiply", label="The bass runs through it")]


def spatial():
    return [layer("mirror", label="The sound that plays")]


def party():
    return [layer("plasma", [0xFF0064, 0x7800FF, 0x0050FF, 0x00FFB4, 0xFFB400], seconds=6, scale=500, label="Colors"),
            layer("rings", [0x808080, 0xC0C0C0, 0xFFFFFF], background=0x808080, scale=900, speed=900, room=1, blend="multiply", label="The bass runs through it")]


def relax():
    return [layer("wave", [0xB43C14, 0xC86414, 0x96283C, 0x781E50, 0xAA3214], seconds=60, scale=2000, label="Slow colors"), *places(behind=.8, desk=.7, gear=.35, room=.7)]


def call():
    return [layer("sync", [white(4300)], label="Even white light"), *places(desk=0, gear=.25, room=0),
            layer("sync", [white(4300)], lights=[{"group": "facing"}], label="Lights in front of you")]


# In the order of the list in the window
KINDS = [
    ("Cinema", "A dim white light behind the screen that never changes, and nothing else. Colors of the film look as they were made.", cinema),
    ("Movie", "The picture goes on softly behind the screen. Dark scenes stay dark, and a cut does not flash.", movie),
    ("Game", "All lights follow the screen at once and in strong colors, also the keyboard.", game),
    ("Competitive", "A dim, slow light in soft colors of the screen, and the keys to move with. Nothing pulls your eyes away.", competitive),
    ("Sport", "Bright and even in the color of the pitch. Fast camera moves don't make it flicker.", sport),
    ("Office", "White light that stands still, cooler by day and warmer and dimmer in the evening.", office),
    ("Ambient Focus", "Your working time is one day: the sun goes over the monitor, and when the moon stands there, 50 minutes are over.", session),
    ("Coding at Night", "A little warm light behind the screen and on the keys. The rest is dark.", night),
    ("Reading", "Bright, warm white from all lights, to read on paper.", reading),
    ("Music and Picture", "The colors come from the screen, the movement from the bass of what plays.", music),
    ("Spatial Music", "Every light follows a sound that plays now: low notes below, high ones above, left and right as you hear them. Drums flash on the beat.", spatial),
    ("Party", "Strong colors over all lights, and the bass runs through them.", party),
    ("Relax", "Colors of a sunset that pass by in a minute. It follows neither screen nor sound.", relax),
    ("Video Call", "Even white light from the lights in front of you, by way of the wall behind the screen. The others stay out of the picture.", call),
]
