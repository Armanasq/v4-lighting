"""One Day: somebody's working time is one day over the desk. The strip on the wall and the one behind the monitor are the sky, the keys are the sea, and the floor is its depth.

    0 to OPENS seconds   the whole day flies by, so that everybody sees what is coming: sunrise, noon, the green moment, moon and stars. Then the light of the first morning rolls over the desk
    to SET of the time   the sun goes from the left end of the desk over the monitor to the right end, too slowly to see it move
    then                 it is night: the moon stands over the monitor and stars lie on the keys, until the user begins anew

The colors are light as a screen has it, made.on_wall() finds what the LEDs must be sent for that. Moving is all by the clock, so a day that is paused stands still and the service rests.
"""
import math

import numpy as np

from . import made
from .made import clip, step

OPENS, FLIES, ROLLS = 14., 8., 10.6     # seconds: until the day goes its own pace, until the flight reaches the night, and when the first morning begins to roll in
SET, LOW = .91, .03                     # shares: of the time, when the sun is gone, and of its way, where it stands at the beginning, so that it is seen at once
SIZE, TOP = .085, 1.05                  # of the sun, of the desk's width, and how high it gets, of the highest light
GOLD, ROSE, VIOLET, DUSK = (1., .30, .02), (.85, .05, .16), (.45, .08, .78), (.10, .12, .72)   # a low sky: near the sun, far from it, above, and above on the other side
HAZE, FAR, BLUE, CLEAR = (1., .66, .30), (.16, .44, .95), (.12, .38, 1.), (.03, .17, .85)   # by day, in the same order
SEA, DEEP, SHADE = (.02, .34, .44), (.10, .28, .62), (.10, .14, .64)   # keys and floor by day, and both when the sun is low
NIGHT, STILL, MOON = (.015, .05, .34), (.008, .025, .13), (.72, .86, 1.)
RED, WHITE, GREEN = (1., .16, .01), (1., .80, .50), (.03, .95, .10)


class Session:
    """The clock of one day. The player has one for all lights, so what another profile covers for a while goes on."""
    def __init__(self):
        self.began = self.stopped = self.wish = None

    def ask(self, message):
        self.wish = message.get("do")   # done with the next picture, which knows what time it is

    def gone(self, now):
        """Seconds of the day that are over."""
        if self.began is None or self.wish == "again":
            self.began, self.stopped = now, None
        elif self.wish == "pause" and self.stopped is None:
            self.stopped = now
        elif self.wish == "go on" and self.stopped is not None:
            self.began, self.stopped = self.began + now - self.stopped, None
        self.wish = None
        return (now if self.stopped is None else self.stopped) - self.began


def bump(away, wide):
    return np.exp(-(away / wide) ** 2)


class Show(made.Base):
    def __init__(self, stage):
        self.own, self.told = Session(), None   # its own clock: for a small picture in the window
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        x, y, z = stage.spots.T
        self.x, self.wide = x, stage.width
        at = {place: stage.on(place) for place in (made.RING, made.WALL, made.FLOOR, made.DESK)}
        self.sky, self.floor, self.keys = np.concatenate([at[made.RING], at[made.WALL]]), at[made.FLOOR], at[made.DESK]
        self.top = max(300., z[self.sky].max(initial=0))
        self.up, self.near = z.clip(0), clip((y + stage.depth / 2) / stage.depth, 0, 1)   # near: how far toward the user
        some = [np.modf(np.abs(np.sin(np.round(x) * 12.9898 + np.round(y) * 78.233 + n) * 43758.5453))[0] for n in range(3)]   # by the place, so two lights at one place are one star
        self.star, self.strong, self.wave = some[0], .3 + .7 * some[1], some[2]
        self.made = None

    def ask(self, message):
        (self.session or self.own).ask(message)

    def colors(self, now, locked):
        gone, total = (self.session or self.own).gone(now), 60 * self.values["minutes"]
        self.told = {"left": max(0., total - gone), "minutes": self.values["minutes"], "paused": (self.session or self.own).stopped is not None}
        moment = max(gone, 0.) if gone < OPENS else round(min(gone, total) * 4) / 4, total   # it is so slow that four pictures a second are more than one sees
        if self.made is None or moment != self.made[0]:
            self.made = moment, self.sent(self.light(*moment))
        return self.made[1]

    def light(self, gone, total):
        if gone >= OPENS or total < 4 * OPENS:
            return self.at(min(gone / total, 1.))
        part = gone / FLIES   # it lingers at the horizon, where the colors are
        flight = self.at((part - .125 * math.sin(2 * math.pi * part)) * SET if part < 1 else SET + (1 - SET) * min(1., (gone - FLIES) / 1.6), 1.5)
        flight *= step(.04 * self.wide, .45 * self.wide, gone * .55 * self.wide - self.x - self.wide / 2)[:, None]   # out of the dark, from the left end
        if gone < ROLLS:
            return flight
        behind = (gone - ROLLS) * (self.wide * 1.3) / (OPENS - ROLLS - 1.) - self.x - self.wide / 2   # mm that the morning is past each light
        there = step(0., .3 * self.wide, behind)[:, None]
        return flight * (1 - there) + self.at(gone / total) * there * (1 + .7 * bump(behind - .25 * self.wide, .22 * self.wide))[:, None]

    def at(self, now, size=1.):
        """The light of this share of the time. `size`: of the sun."""
        way = LOW + (1 - LOW) * now / SET
        high = math.sin(math.pi * way) if way < 1 else -math.pi * (way - 1)
        x, east = self.x, self.wide * (way - .5)
        full, night = float(step(.05, .6, high)), float(step(.96 * SET, .985, now))
        side = np.exp(-np.abs(x - east) / (.45 * self.wide))   # 1 where the sun is
        out = np.zeros((len(x), 3))
        size *= SIZE * self.wide
        sun = np.array(RED) + (np.array(WHITE) - RED) * float(step(0, .5, high))
        there = float(step(-.06, .10, high))
        green = float(bump(high - .10, .06)) * (way > .5)

        def horizon(at):
            near = side[at][:, None]
            return (np.array(GOLD) * near + np.array(ROSE) * (1 - near)) * (1 - full) + (np.array(HAZE) * near + np.array(FAR) * (1 - near)) * .65 * full
        at = self.sky
        if len(at):
            up, near = clip(self.up[at] / self.top, 0, 1)[:, None], side[at][:, None]
            above = np.array(VIOLET) * near + np.array(DUSK) * (1 - near)
            rise = step(0, .75, up)
            blue = (np.array(BLUE) * near + np.array(CLEAR) * (1 - near)) * .65
            away = np.hypot(x[at] - east, self.up[at] - self.top * TOP * high)
            glow = clip(bump(away, size) + .45 * np.exp(-away / (2.2 * size)), 0, 1)[:, None] * there
            dim = 1 - (.25 - .25 * near) * (1 - full)
            sky = (horizon(at) * (1 - rise) + (above * (1 - full) + blue * full) * rise) * dim * (1 - .8 * glow) + sun * glow
            shines = .96 * green * bump(away, 2.4 * size)[:, None]
            moon = bump(np.hypot(x[at], self.up[at] - self.top), .13 * self.wide)[:, None]
            out[at] = (sky * (1 - shines) + np.array(GREEN) * shines) * (1 - night) + (np.array(NIGHT) * (1 - .5 * up) * (1 - moon) + np.array(MOON) * .8 * moon) * night
        at = self.floor
        if len(at):
            near = bump(x[at] - east, .30 * self.wide)[:, None] * there * (1 - .9 * full)   # by day it is one color: a strip that takes only a few of them has the more left for the wall
            sea = np.array(SHADE) * (1 - full) + np.array(DEEP) * full
            out[at] = (sea * (1 - .7 * near) + (sun * (1 - green) + np.array(GREEN) * green) * .95 * near) * (1 - night) + np.array(STILL) * night
        at = self.keys
        if len(at):   # the path of the light on the water: from below the sun to the user, who sits in the middle. It gets wider on its way and breaks up into sparks
            def path(from_, wide):
                return bump(x[at] - from_ * (1 - self.near[at]), wide * (.5 + .9 * self.near[at])) * (.35 + .65 * step(.25, .75, .5 + .5 * np.sin(6.283 * self.wave[at] + 60 * now)))
            glitter = (path(east, 1.5 * size) * there * (1 - .55 * full))[:, None]
            sea = (np.array(SHADE) * (1 - full) + np.array(SEA) * full) * (.75 + .5 * self.wave[at])[:, None]
            silver, star = path(0., .10 * self.wide)[:, None] * .28, ((self.star[at] < .14) * self.strong[at])[:, None] * float(step(.95, 1., now))
            dark = np.array(STILL) * (1 - silver) + np.array(MOON) * silver
            out[at] = (sea * (1 - glitter) + (sun * (1 - green) + np.array(GREEN) * green) * glitter) * (1 - night) + (dark * (1 - star) + np.where(self.star[at] < .04, 1, 0)[:, None] * (1., .62, .25) * star + np.where(self.star[at] < .04, 0, 1)[:, None] * MOON * star) * night
        return out
