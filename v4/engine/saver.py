"""The lights of a screen saver: core/savers says what the world looks like at each of them at the moment when it is seen there.

The layer has {"pattern": "saver", "saver": {"name", "seed", what the user set, "began", "stage", "late"}}. `began`: when the world began on time.monotonic(), as the window on the monitor
takes it too. `stage`: where the pictures are, as savers.Stage.said() has it.
Without them, as in a profile, it is a world of the lights alone. It has chapters of savers.chapter() seconds by the computer's clock, each another world: so the lights and the preview in the window, two
processes that know nothing of each other, show the same, and one that is shown for days need not remember all that was.
`late`: milliseconds that the user wants all lights later than worked out.
"""
import numpy as np

from ..core import savers, scene
from . import made

ENDS = 2.5   # seconds in which a world of the lights alone goes out at its end


class Show(made.Base):
    layer, said = {}, None

    def arrange(self, stage):
        self.stage = stage
        if self.said is not None:
            self.said = None
            self.tell({}, (), 1.)

    def tell(self, values, colors, tempo):
        said = self.layer.get("saver")
        said = said if isinstance(said, dict) else {}
        if said == self.said:
            return
        if self.said and 0 in self.worlds and {**said, "wave": None} == {**self.said, "wave": None}:   # the same world is touched
            self.said, self.worlds[0].touched = dict(said), said.get("wave")
            return
        self.said, stage, self.worlds = dict(said), self.stage, {}
        try:
            self.place = savers.stage_.back(said["stage"])
        except (KeyError, TypeError, ValueError):
            real = [n for n in np.flatnonzero(stage.lights) if not stage.ids[n].endswith(scene.ONE)]     # nor what is the same strip again
            self.place = savers.stage_.around([stage.kinds[n] for n in real], stage.spots[real], stage.depth, stage.width, [stage.ids[n] for n in real])
        self.lamps = savers.Lamps(stage.kinds, stage.spots, stage.depth, self.place)
        self.began, self.chapter = said.get("began"), savers.chapter(said)
        self.parts = [(float(early), np.flatnonzero(stage.early == early)) for early in np.unique(stage.early)]
        self.lamps_of = [savers.stage_.some(self.lamps, numbers) for _, numbers in self.parts]

    def at(self, now):
        """(the world of this moment, seconds since it began, how much of its light)."""
        number, t = (0, now - self.began) if self.began is not None else divmod(now, self.chapter)
        if number not in self.worlds:
            said = self.said if self.began is not None else {**self.said, **savers.today(self.said.get("name")), "seed": int(number)}
            self.worlds = {**dict(list(self.worlds.items())[-1:]), number: savers.world(said, self.place)}   # the one before too: a light that is late still shows it
        return self.worlds[number], max(t, 0.), 1. if self.began is not None else min(1., (self.chapter - t) / ENDS)

    def colors(self, now, locked):
        found = np.zeros((len(self.lamps), 3))
        for (early, numbers), lamps in zip(self.parts, self.lamps_of):
            world, t, much = self.at(now + early - self.said.get("late", 0) / 1000)
            found[numbers] = world.light(lamps, t) * much
        return self.sent(found)
