"""Another look, or on and off, goes through the room by real distance instead of everywhere at once.

It starts at the middle of the main keyboard, or at the device if only another one changed, and runs at a speed in mm/s. Until it
reaches a light, that light keeps the last color it had, and then goes over to the new one while the soft edge passes.
"""
import math

from ..core import scene

EDGE = 150.  # mm from where a light begins to change to where it has
REST = .25   # seconds that all stays dark after the last light went off, so that slow lights have shown it before they are let go


class Change:
    def __init__(self):
        self.shows, self.last, self.going, self.end = {}, {}, {}, -math.inf  # going: {device id: (start, mm to each cell, the frame before)}

    def spread(self, frames, shows, now, player, speed, leads):
        """The frames to draw. `shows` has what each device shows, "" for nothing. Those that show something else than the last
        time change now, also in the middle of a change before; one that is new was dark."""
        other = [id for id in shows if shows[id] != self.shows.get(id, shows[id] if id == scene.NET else "")]
        if other and scene.NET in shows and scene.NET not in self.shows:  # the mesh is only looked at: it goes along, but starts nothing itself
            other.append(scene.NET)
        if other:
            start = middle(player, player.main.id if player.main.id in other else other[0])
            for id in other:
                far = distances(player, id, start)
                self.going[id] = now, far, self.last.get(id, b"")
                self.end = max(self.end, now + (max(far) + EDGE) / speed + REST)
        self.shows, found = shows, dict(frames)
        for id, (start, far, before) in list(self.going.items()):
            front = (now + leads.get(id, 0.) - start) * speed
            if id not in frames or front >= max(far) + EDGE:
                del self.going[id]
                continue
            new, old = frames[id], before if len(before) == len(frames[id]) else bytes(len(frames[id]))
            mixed = bytearray(new)
            for cell, mm in enumerate(far[:len(new) // 3]):
                part = (front - mm) / EDGE
                if part < 1:
                    part = max(part, 0.)
                    part *= part * (3 - 2 * part)
                    for i in range(3 * cell, 3 * cell + 3):
                        mixed[i] = round(old[i] + (new[i] - old[i]) * part)
            found[id] = bytes(mixed)
        self.last = dict(found)  # the service takes out of `found` what is no device
        return found

    def over(self, now):
        return now >= self.end


def places(player, id):
    """[(cell, its points in mm from the middle of the desk's top)] of each light."""
    if id == scene.NET:
        return [(i, [point]) for i, point in enumerate(player.net[2])]
    device, place = player.places[id]
    where = player.lifted.get(id) or [points for _, points in scene.on_desk(device, place)]
    return [(led.row * device.columns + led.column, [(*point, 0.)[:3] for point in points]) for led, points in zip(device.leds, where)]


def middle(player, id):
    if id in player.places and id not in player.lifted:
        place = player.places[id][1]
        return place.x, place.y, 0.
    points = [point for _, light in places(player, id) for point in light]
    return tuple(sum(v) / len(points) for v in zip(*points))


def distances(player, id, start):
    """mm from `start` to each cell of the frame, for a light over several places to the nearest. One without a light goes with the one before."""
    device, known = player.net[0] if id == scene.NET else player.places[id][0], {cell: min(math.dist(start, point) for point in points) for cell, points in places(player, id)}
    found, last = [], min(known.values(), default=0.)
    for cell in range(device.rows * device.columns):
        last = known.get(cell, last)
        found.append(last)
    return found
