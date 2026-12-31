"""A desk of 1200 x 600 mm with a keyboard, a mousepad, a strip of 87 lights on its edges and one of 102 behind a monitor, through the app's own code, for being_check.py and dream_check.py."""
import numpy as np

from v4.core import convert, desk, looks, scene, settings
from v4.core.layout import NAMES
from v4.core.scene import Device, Led
from v4.engine import made, player


def strip(id, name, count, length):
    return Device(id, name, "strip", length, 10., 1, count, tuple(Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))


DESK, RING, KEYS, MAT = strip("t:desk", "Desk", 87, 4350.), strip("t:ring", "Monitor", 102, 1700.), scene.BLACKWIDOW_V4, scene.GOLIATHUS
DEVICES = [KEYS, MAT, DESK, RING]
LEADS = {DESK.id: .05, RING.id: .05}


def data(*layers):
    found = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    now = {"width": 1200, "depth": 600, "devices": []}
    under = {"id": DESK.id, "on": True, "length": DESK.width, **desk.along(now, DESK, DESK.width, "under")}
    desk.set_faces(now, DESK, under, ("back",))
    desk.set_start(now, DESK, under, ["back left", 0])
    behind = {"id": RING.id, "on": True, **desk.behind_screen(now, RING, z=120.)}
    flat = [{"id": d.id, "on": True, "x": x, "y": y, "angle": 0} for d, x, y in ((KEYS, 30., 105.), (MAT, 120., 140.))]
    found["desk"] = {"unit": "cm", "snap": True, "current": "A", "arrangements": {"A": {"width": 1200, "depth": 600, "devices": [*flat, under, behind]}}}
    for look in found["looks"]:
        look.update(tempo=1., layers=[{"id": i + 1, **layer} for i, layer in enumerate(layers)])
    found, problems = looks.clean(found)
    assert not problems, problems
    return found


def playing(*layers):
    """A Player without anything that listens, and the only Engine in it."""
    one = player.Player()
    one.listen = lambda wanted: None
    one.arrange(data(*layers), DEVICES, LEADS)
    return one, one.engines["desk"]


def stage():
    return playing({"pattern": "sync"})[1].stage()


def key(stage, name):
    """Where the light of this key is."""
    count = [(led.row, led.column) for led in KEYS.leds].index(NAMES[name])
    return stage.spots[count]


def wall(colors, points, wide=45.):
    """What a wall 70 mm behind shows of (lights, 3) of light: each point as a spot with this standard deviation, at the places of the lights. For how much a coarser strip changes."""
    d2 = ((points[:, None] - points[None]) ** 2).sum(axis=2)
    much = np.exp(-d2 / (2 * wide ** 2))
    return much @ colors / much.sum(axis=1).max()


__all__ = ["data", "playing", "stage", "key", "wall", "made", "DESK", "RING", "KEYS", "MAT", "DEVICES", "LEADS"]
