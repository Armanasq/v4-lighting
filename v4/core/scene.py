"""Where every light is: devices, their LEDs and their places on the desk, all in millimetres.

x runs right and y runs toward the user. An LED is one color with one or more sample points: a key
has one, a single-zone mousepad has many along its edge and shows their average.
Patterns see only desk positions, so an effect crosses from one device to the next by itself.
"""
import json
import math
from dataclasses import asdict, dataclass, replace

from . import layout_titan
from .layout import KEYS

KEY = 19.05  # standard distance between keys
KINDS = {"keyboards": "keyboard", "mousepads": "mousepad", "mice": "mouse", "headsets": "headset", "strips": "strip"}  # groups that a look can aim at: all of a kind
ONE = "/one"  # ends the id that one() gives
NET = "/net"  # the id of what net() gives


@dataclass(frozen=True)
class Led:
    row: int
    column: int
    points: tuple  # of (x, y) from the device's top left corner


@dataclass(frozen=True)
class Device:
    id: str       # stable between runs, the key for its saved place
    name: str
    kind: str     # keyboard, mousepad, mouse, headset, strip or other
    width: float
    height: float
    rows: int     # size of the frame its driver expects
    columns: int
    leds: tuple
    assumed: str = ""  # what here was neither measured nor published, in words for the user
    inside: bool = False  # part of the computer: its keys are the computer's own keyboard, whatever its lights are connected to
    together: bool = False  # its controller shows one color for all of its lights: they are what pieces() made of it


@dataclass(frozen=True)
class Place:
    x: float = 0.  # the device's center on the desk
    y: float = 0.
    angle: float = 0.  # degrees, clockwise as seen from above


def device_from(data):
    """The Device that dataclasses.asdict() and JSON made plain."""
    leds = tuple(Led(led["row"], led["column"], tuple(map(tuple, led["points"]))) for led in data["leds"])
    return Device(**{**data, "leds": leds})


def pieces(device):
    """A strip that is lit as one, with a light at each of its points instead: what an effect does along it. Others stay as they are."""
    if device.kind != "strip" or len(device.leds) != 1 or len(device.leds[0].points) < 2:
        return device
    points = device.leds[0].points
    return replace(device, columns=len(points), leds=tuple(Led(0, i, (point,)) for i, point in enumerate(points)), together=True)


def one(device):
    """What the light of such a strip really is, at the same places, under an id of its own."""
    return replace(device, id=device.id + ONE, columns=1, together=False, leds=(Led(0, 0, tuple(led.points[0] for led in device.leds)),))


def net(points):
    """The nodes of the mesh, [(x, y), ...] in mm from the middle of the desk, as places that show what is there. The engine keeps them apart
    from real lights by their id: they have no light, and change nothing for those that have one. Its Place is Place()."""
    return Device(NET, "Mesh", "other", 0., 0., 1, len(points), tuple(Led(0, i, (tuple(point),)) for i, point in enumerate(points)))


def on_desk(device, place):
    """[(led, ((x, y), ...)), ...] with every sample point in desk coordinates."""
    c, s = math.cos(math.radians(place.angle)), math.sin(math.radians(place.angle))
    middle_x, middle_y = device.width / 2, device.height / 2
    return [(led, tuple((place.x + (x - middle_x) * c - (y - middle_y) * s,
                         place.y + (x - middle_x) * s + (y - middle_y) * c) for x, y in led.points))
            for led in device.leds]


def edge(width, height, count):
    """`count` points spread evenly around a rectangle, clockwise from the top left."""
    points = []
    for i in range(count):
        d = i * 2 * (width + height) / count
        points.append((d, 0.) if d < width else (width, d - width) if d < width + height
                      else (2 * width + height - d, height) if d < 2 * width + height
                      else (0., 2 * (width + height) - d))
    return tuple(points)


# ponytail: body sizes are published ones, the key block is assumed centered; measure if a few mm ever show.
def _key_leds(width, height):
    """Keys, the four media keys above the number pad, and a bar of 9 lights on each side (row 6)."""
    left, top = (width - 23.75 * KEY) / 2, (height - 6.25 * KEY) / 2
    keys = [(row, column, x + size / 2) for _, row, column, x, size, *_ in KEYS]
    keys += [(0, 18 + i, 20.25 + i) for i in range(4)]
    # The order of the lights in the bars, back to front, is assumed.
    bars = [(6, i + 9 * side, side * width, (i + .5) * height / 9) for side in (0, 1) for i in range(9)]
    return tuple([Led(row, column, ((left + x * KEY, top + (row + .5 + .25 * (row > 0)) * KEY),)) for row, column, x in keys]
                 + [Led(row, column, ((x, y),)) for row, column, x, y in bars])


BLACKWIDOW_V4 = Device("1532:0287", "BlackWidow V4", "keyboard", 466, 152, 8, 23, _key_leds(466, 152),
                       "The exact place of the keys in the body, and the order of the lights in the side bars")
GOLIATHUS = Device("1532:0c02", "Goliathus Extended Chroma", "mousepad", 920, 294, 1, 1,
                   (Led(0, 0, edge(920, 294, 48)),))
# The whole laptop, 397 x 330 mm (Tom's Hardware's review). The column of a light is the USB HID usage code of its key.
TITAN_KEYBOARD = Device("1038:113a", "Titan GT77HX keyboard", "keyboard", 397, 330, 1, 256,
                        tuple(Led(0, usage, ((x, y),)) for usage, (_, x, y) in sorted(layout_titan.KEYS.items())),
                        "That the laptop has the US keyboard", inside=True)
# 29 zones, from SteelSeries' description of 1038:1146 (M-Control-Releases v1.4.6). Reviews by Tom's Hardware and
# notebookcheck: besides its keys, this laptop has lights in the exhausts along the back and in the logo on the lid. No
# source says which zone is where; the walk in tests/hardware/laptop_keyboard.py asks the user.
TITAN_REAR = Device("1038:1146", "Titan GT77HX rear lights", "strip", 397, 8, 1, 29,
                    tuple(Led(0, i, (((i + .5) * 397 / 29, 4),)) for i in range(29)),
                    "The place of each of the 29 lights: drawn as one row along the back, left to right. One or more may be in the logo on the lid")
DEVICES = {device.id: device for device in (BLACKWIDOW_V4, GOLIATHUS, TITAN_KEYBOARD, TITAN_REAR)}
DESK = {BLACKWIDOW_V4.id: Place(-140, -40), GOLIATHUS.id: Place()}  # until the user arranges it


if __name__ == "__main__":  # python3 -m v4.scene
    at = {(led.row, led.column): led.points[0] for led in BLACKWIDOW_V4.leds}
    assert len(at) == len(BLACKWIDOW_V4.leds) == len(KEYS) + 4 + 18, "two lights share a place in the frame"
    assert math.isclose(at[3, 8][0] - at[3, 7][0], 19.05), "H to J is one key"
    assert all(0 <= x <= 466 and 0 < y < 152 for x, y in at.values()), "a light lies outside the keyboard"
    corner = Device("t", "t", "other", 100, 40, 1, 1, (Led(0, 0, ((100, 20),)),))
    (_, ((x, y),)), = on_desk(corner, Place(10, 5, 90))  # the right end turns to point at the user
    assert math.isclose(x, 10) and math.isclose(y, 55), (x, y)
    assert device_from(json.loads(json.dumps(asdict(BLACKWIDOW_V4)))) == BLACKWIDOW_V4
    strip = Device("s", "s", "strip", 100, 10, 1, 1, (Led(0, 0, ((25, 5), (75, 5))),))
    assert len(pieces(strip).leds) == pieces(strip).columns == 2 and one(pieces(strip)).leds == strip.leds and pieces(GOLIATHUS) is GOLIATHUS
    ring = edge(920, 294, 48)
    assert len(set(ring)) == 48 and all(x in (0, 920) or y in (0, 294) for x, y in ring)
    at = {led.column: led.points[0] for led in TITAN_KEYBOARD.leds}
    assert len(at) == 99 and all(0 < x < 397 and 0 < y < 330 for x, y in at.values()), "the Titan has 99 keys"
    assert min(math.dist(a, b) for a in at.values() for b in at.values() if a != b) > 13, "two keys share a place"
    assert math.isclose(at[0x0D][0] - at[0x0B][0], 19.05, abs_tol=.1), "H to J is one key"  # places are in tenths
    print("ok:", len(DEVICES), "devices")
