"""A made-up desk on which the kinds of ambient light are drawn in small: a monitor with a strip behind it, a strip round the desk, a keyboard and a lamp.

    scene = Small(layers)                      one of these for each picture
    picture = drawn(*scene.shown(now))         rows x columns x 3 bytes: what somebody at the desk sees

What is on its monitor is made up as well, light.test_screen(), so a picture never shows the user's screen. The same desk is used by tests/kinds_check.py.
"""
import functools

import numpy as np

from ..core import ambient, looks, pictures, regions, room, scene, signals
from ..core import desk as desks
from ..engine import native
from . import light

MONITOR = 0, -250            # where the middle of its picture stands on the desk, mm from the middle of the top
WIDE, HIGH, LOW = 597, 336, 110  # its picture, and how far that is above the desk
SIZE, STEP = (264, 132), 5.  # of a small picture in pixels, and mm of one
FLOOR = 170                  # mm of it below the back edge of the desk: the desk and the keyboard as one looks down on them


def _strip(id, count, length):
    return scene.Device(id, id, "strip", length, 10, 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))


BACK, ROUND = _strip("kinds:back", 32, 2 * (WIDE + HIGH) - 160), _strip("kinds:round", 46, 4600)
LAMP = scene.Device("kinds:lamp", "Lamp", "other", 60, 60, 1, 1, (scene.Led(0, 0, ((30., 30.),)),))
KEYS = scene.BLACKWIDOW_V4
DEVICES = [KEYS, BACK, ROUND, LAMP]


@functools.lru_cache(maxsize=1)
def stage():
    """(data as in looks.json, the lights in each place as regions.lights() gives them, the arguments for an engine)"""
    x, y = MONITOR
    a, b, low, high = WIDE / 2 - 20, 35, LOW + 20, LOW + HIGH - 20
    data = {"looks": [{"name": "x", "layers": []}], "desk": {"current": "Desk", "arrangements": {"Desk": {"width": 1600, "depth": 800, "devices": [
        {"id": KEYS.id, "x": 0, "y": 200}, {"id": ROUND.id, **desks.around({"width": 1600, "depth": 800, "devices": []}, ROUND, 4600)}]}}}, "rooms": {"current": "Room", "rooms": {"Room": {
            "width": 4000, "depth": 3500, "height": 2500, "things": [
                {"id": "desk", "kind": "desk", "desk": "Desk", "x": 0, "y": -1300, "z": 0},
                {"id": "monitor", "kind": "monitor", "on": "desk", "x": x, "y": y, "z": 0, "size": [WIDE, 200, LOW + HIGH], "details": {"screen": HIGH}},
                {"id": "back", "kind": "wall strip", "on": "desk", "device": BACK.id, "x": x, "y": y - b, "z": 0,
                 "path": [[a, 0, low], [a, 0, high], [-a, 0, high], [-a, 0, low], [a, 0, low]]},
                {"id": "lamp", "kind": "bulb", "device": LAMP.id, "x": 1500, "y": -1500, "z": 1500}]}}}}
    data, problems = looks.clean(data)
    assert not problems, problems
    places = {device.id: (device, place) for device, place in desks.places(data["desk"], DEVICES, everything=True).values()}
    devices, lifted = [device for device, _ in places.values()], room.lifted(data, DEVICES)
    where = regions.standing(places, lifted)
    (width, depth) = desks.size(data["desk"])
    return data, regions.lights(data, where, {BACK.id, ROUND.id}), (devices, {id: place for id, (_, place) in places.items()}, {
        "desk": (-width / 2, -depth / 2, width / 2, depth / 2), "room": lifted}), where


@functools.lru_cache(maxsize=1)
def _drawing():
    """(how much of each light each pixel gets, where the monitor's picture is, where the keyboard is). Not how light really falls: a glow around each light that shows which are on."""
    (columns, rows), (_, _, (devices, _, _), where) = SIZE, stage()
    x, z = np.meshgrid((np.arange(columns) + .5 - columns / 2) * STEP, (rows - .5 - np.arange(rows)) * STEP - FLOOR)
    reach = []
    for device in devices:
        for _, _, points in where[device.id]:
            a, b, c = np.mean(points, axis=0)
            if device.id == BACK.id:
                at, wide, strong = (a, c), 95., .85
            elif device.id == ROUND.id:   # the back of the desk at its far edge, its sides and front around the lower part of the picture
                deep = (b + 405) / 810
                at, wide, strong = (a * (.72 + .08 * deep), 8 - (FLOOR + 6) * deep), 30., 1.
            elif device.id == LAMP.id:
                at, wide, strong = (columns * STEP / 2 - 45, rows * STEP - FLOOR - 40), 120., 1.4
            else:
                at, wide, strong = (.95 * a, -88 - .5 * (b - 200)), 9., .75
            r2 = (x - at[0]) ** 2 + (z - at[1]) ** 2
            reach.append((strong * (wide * wide / (r2 + wide * wide)) ** 2).ravel())
    screen = (np.abs(x) < WIDE / 2) & (z > LOW) & (z < LOW + HIGH)
    case = (np.abs(x) < WIDE / 2 + 8) & (z > LOW - 10) & (z < LOW + HIGH + 8) | (np.abs(x) < 45) & (z > 0) & (z <= LOW)
    keys = np.array([device.id == KEYS.id for device in devices for _ in device.leds])
    board = (np.abs(x) < 222) & (np.abs(z + 88) < 46)
    return np.array(reach, np.float32).T, screen, case, keys, board


class Small:
    """A look on the made-up desk. `quick`: for a picture, in which a day is one minute long, and it is morning."""
    def __init__(self, layers, quick=False):
        self.data, self.found, (self.devices, places, more), _ = stage()
        self.layers = [{key: value for key, value in one.items() if key != "when"} for one in layers]
        day = quick and any(one["pattern"] == "day" for one in layers)
        self.layers = [{**one, "seconds": 60} if day and one["pattern"] == "day" else one for one in self.layers]
        self.engine, self.cells = native.Engine(self.devices, places, layers=max(1, len(layers)), **more), [light.frame_cells(device) for device in self.devices]
        self.stands = functools.lru_cache(maxsize=2)(lambda monitors, shows: ambient.placed(self.data, monitors, shows))
        if day:
            self.lights(1000 - 18, light.test_screen(0))

    def lights(self, now, seen, music=None, hour=12.):
        """{device id: (lights, 3), 0 to 1 as sent}. `seen`: a system.screen.Seen, `music`: a native.Music or None for silence."""
        readings, layers = {"hour": signals.reading("hour", hour)}, []
        for layer in self.layers:
            share = signals.level(layer, readings)
            if share is not None:
                layers.append(signals.drawn(layer, share, native.patterns()[layer["pattern"]].colors if layer["pattern"] in native.patterns() else [0], lambda layer, _: layer["lights"]))
        look = looks.drawable(self.data, {"tempo": 1., "layers": layers}, found=self.found)
        self.engine.see(seen, self.stands)
        self.engine.bands(np.zeros(32) if music is None else np.concatenate([music.left, music.right])[:32])
        self.engine.music(music or native.Music())
        frames = self.engine.render(look, now)
        return {device.id: light.colors_of(frames[device.id], cells) for device, cells in zip(self.devices, self.cells)}

    def shown(self, now):
        """What drawn() wants, `now` seconds after the beginning, with the made-up picture and sound of all small pictures."""
        seen = light.test_screen(300 + int(now * 10))
        colors = self.lights(1000 + now, seen, light.test_music(now))
        return np.concatenate([colors[device.id] for device in self.devices]), seen


def drawn(colors, seen):
    """The picture for these colors of all lights, device after device."""
    (columns, rows), (reach, screen, case, keys, board) = SIZE, _drawing()
    power = pictures.linear(colors.astype(np.float32))
    glow = (reach[:, ~keys] @ power[~keys]).reshape(rows, columns, 3) + .012
    on_keys = (reach[:, keys] @ power[keys]).reshape(rows, columns, 3)
    out = np.where(board[..., None], on_keys + .006, glow + .25 * on_keys)
    out = out / np.maximum(out.max(axis=2, keepdims=True), 1)
    out[case] = .004
    monitor, shown = seen.monitors[0], np.flatnonzero(screen.any(axis=1))
    left, right = np.flatnonzero(screen.any(axis=0))[[0, -1]]
    wide, high = monitor.grid
    picture = np.frombuffer(seen.pictures[0], np.uint8).reshape(high, wide, 4)[..., 2::-1] / 255.
    a, b = np.linspace(0, high - 1, len(shown)).astype(int), np.linspace(0, wide - 1, right - left + 1).astype(int)
    out[shown[0]:shown[-1] + 1, left:right + 1] = pictures.linear(picture[np.ix_(a, b)])
    return (255 * pictures.encoded(out) + .5).astype(np.uint8)


if __name__ == "__main__":
    data, found, (devices, places, more), where = stage()
    for key, some in found.items():
        print(key, [(p["device"], len(p["cells"])) for p in some])
    for id in (BACK.id, ROUND.id, LAMP.id):
        print(id, [tuple(round(v) for v in points[0]) for _, _, points in where[id]][::5])
