"""The marble: over the keys, up in the picture on a wheel, down through rails, bells and chimes, shot out over the edge, down the wall, along the floor and back.

It is one ball under one weight. On a rail it gains what height it loses (a full ball that rolls: 5/7 of what a sliding one would), each turn costs a little, in the air it flies a
parabola, and a bell throws it back with a part of its speed. PULL is an eighth of the Earth's, so all of it takes 2.8 times as long as the real thing. The wheel turns at one pace, so the
marble waits at its foot until the next cup comes. While it is away the machine builds itself anew.
"""
import math

import numpy as np

from .stage import GLOW, KEYS, Trail, along, below, beside, flat, joined, lit
from . import Acts, Base

PULL = 1220.            # mm/s^2
ROLLS = 5 / 7
CUPS, TURN = 8, 11.     # of the wheel, and seconds in which it turns once
FRICTION = .93          # of its speed is left after a rail
KEEPS = .55             # of its speed after a bell, and .84 of the height of its speed after a chime
LOADED = .55            # seconds in the spring
RINGS = .9              # seconds until a bell is a third as loud
SINKS = .3              # seconds until a key that it has left is a third as bright
RIPPLE = 260.           # mm/s of the ring that runs out from a key


class Act:
    pass


class World(Base):
    def begin(self):
        x, y, z, wide, high, _ = self.stage.screen
        self.wide, self.high, self.foot, self.middle, self.plane = wide, high, z, x, y
        self.r = .045 * high
        self.side = 1 if self.dice(0).random() < .5 else -1
        self.wheel = -.27 * wide, .44 * high, .355 * high   # across from the middle in the way that the marble goes first, up from the foot, and its size
        self.acts = Acts(self.make)

    # The machine, in mm across from the middle (times side) and up from the picture's lower edge

    def machine(self, dice):
        """The parts in the order in which it meets them: ("rail", (a, bend, c)), ("bell", (x, z)), ("chimes", [(x, z), ...]), and its way through them."""
        W, H, r = self.wide, self.high, self.r
        a = math.radians(30)
        x, z, R = self.wheel[0] + self.wheel[2] * math.sin(a), self.wheel[1] + self.wheel[2] * math.cos(a), self.wheel[2]
        v = np.array([math.cos(a), -math.sin(a)]) * R * 2 * math.pi / TURN
        parts, ways, chimes = [], [], dice.choice((0, 2, 3, 2, 3))
        t, rings, go = 0., [], 1
        floor = [.655 * H, .43 * H, .205 * H]
        for number in (1, 2, 3):
            if number > 1:      # a bell sends it the other way
                bell = x + go * (r + dice.uniform(20, 32))
                t, x, z, v = self.fly(ways, t, x, z, v, lambda t, x, z, goal=bell - go * r, go=go: go * (x - goal))
                parts.append(("bell", (bell, z)))
                rings.append((t, len(parts) - 1, 0))
                go, v = -go, np.array([-min(abs(v[0]) * .85, .24 * W) * go, v[1]]) if number == chimes else np.array([-v[0] * KEEPS, v[1]])   # over the chimes it needs time
            low = floor[number - 1] + dice.uniform(-.012, .012) * H
            if number == chimes:
                bars = []
                for k in range(5):
                    t, x, z, v = self.fly(ways, t, x, z, v, lambda t, x, z, goal=low - k * .021 * H + r: goal - z)
                    bars.append((x, z - r))
                    rings.append((t, len(parts), k))
                    v = np.array([v[0], abs(v[1]) * .84])
                parts.append(("chimes", bars))
                continue
            drop, bend = dice.uniform(.075, .1) * H, dice.uniform(-.35, .75)
            t, x, z, v = self.fly(ways, t, x, z, v, lambda t, x, z, goal=low + drop + r: goal - z)
            end = go * dice.uniform(.32, .385) * W if number < 3 else go * dice.uniform(.24, .33) * W
            if go * (end - x) < .3 * W:
                end = x + go * .3 * W
            rail = (x - go * 9, low + drop + 1.5), ((x + end) / 2, low + drop / 2 - bend * drop / 2), (end, low)
            parts.append(("rail", rail))
            t, x, z, v = self.roll(ways, t, rail, x, abs(v[0]) * .8, go)
        cup = x + go * (r + 14), .085 * H
        t, x, z, v = self.fly(ways, t, x, z, v, lambda t, x, z: cup[1] - z)
        cup = x, cup[1]
        way = Trail(np.concatenate([w[0] for w in ways]), np.concatenate([w[1] for w in ways]))
        return parts, way, rings, cup

    def fly(self, ways, t, x, z, v, until):
        """In the air until `until` is not negative any more. It says how far there is, so the moment is found by halving."""
        def at(s):
            return x + v[0] * s, z + v[1] * s - PULL * s * s / 2
        low, high = 0., .02
        while until(high, *at(high)) < 0 and high < 3:
            low, high = high, high + .02
        for _ in range(24):
            half = (low + high) / 2
            low, high = (half, high) if until(half, *at(half)) < 0 else (low, half)
        s = np.linspace(0, high, max(3, int(high / .012)))
        ways.append((t + s, np.stack([x + v[0] * s, z + v[1] * s - PULL * s * s / 2, np.zeros_like(s)], axis=1)))
        return t + high, *at(high), np.array([v[0], v[1] - PULL * high])

    def roll(self, ways, t, rail, x, speed, go):
        """On a bent rail, from x to its end."""
        s = np.linspace(0, 1, 60)[:, None]
        a, b, c = (np.array(p) for p in rail)
        line = (1 - s) ** 2 * a + 2 * s * (1 - s) * b + s ** 2 * c
        line = line[go * (line[:, 0] - x) >= 0]
        step = np.gradient(line, axis=0)
        step /= np.linalg.norm(step, axis=1, keepdims=True)
        line = line + np.stack([-step[:, 1], step[:, 0]], axis=1) * go * self.r   # its middle is that much above
        long = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        speeds = np.sqrt(np.maximum(speed ** 2 + 2 * ROLLS * PULL * (line[0, 1] - line[:, 1]), 40. ** 2)) * np.linspace(1, FRICTION, len(line))
        gone = np.concatenate([[0.], np.cumsum(2 * np.diff(long) / (speeds[1:] + speeds[:-1]))])
        ways.append((t + gone, np.column_stack([line, go * long / self.r])))
        return t + gone[-1], line[-1, 0], line[-1, 1], step[-1] * speeds[-1]

    # Its whole way, in the room

    def put(self, trail):
        """A way in the machine as one in the room: x, y, z and how far it has turned."""
        p = trail.p
        return Trail(trail.t, np.column_stack([self.middle + self.side * p[:, 0], np.full(len(p), self.plane), self.foot + p[:, 1], self.side * p[:, 2]]))

    def make(self, number, before):
        dice, act, stage = self.dice(1, number), Act(), self.stage
        act.parts, way, act.rings, act.cup = self.machine(dice)
        act.last = before.parts if before else None
        parts, at = [], 0.
        act.hits, act.steps, speed = [], [], 260.    # (when, x, y) of the keys that throw it back, and of all that it steps on
        seen = stage.has("picture")
        lift = self.middle + self.side * self.wheel[0]
        start = before.next if before else self.enters(dice)
        if stage.board:
            keys, act.hits, act.steps, speed = self.over_keys(dice, start, lift)
            parts.append(keys)
        last = parts[-1].p[-1] if parts else np.array([lift, self.plane + 60, 0., 0.])
        foot = [last[:3], (lift, self.plane + 25, 0.), (lift, self.plane, max(0., self.foot - 20))]
        if seen:
            foot.append((lift, self.plane, self.foot + self.wheel[1] - self.wheel[2]))
        gap = along(foot, speed)
        parts.append(Trail(gap.t, np.column_stack([gap.p, np.zeros(len(gap.t))])))
        at = sum(part.long for part in parts)
        tooth, act.rises, act.shot, act.enters = TURN / CUPS, math.inf, math.inf, math.inf
        side = self.side if act.cup[0] > 0 else -self.side
        if seen:
            act.rises = math.ceil(at / tooth - 1e-6) * tooth        # the next cup
            turn = np.linspace(math.pi, 2 * math.pi + math.radians(30), 60)
            wheel = Trail((turn - math.pi) / (2 * math.pi) * TURN, np.column_stack([self.wheel[0] + self.wheel[2] * np.sin(turn), self.wheel[1] + self.wheel[2] * np.cos(turn), np.zeros(60)]))
            act.enters = act.rises + wheel.long
            act.shot = act.enters + float(way.t[-1]) + LOADED
            parts += [_still(parts[-1].p[-1], act.rises - at), self.put(wheel), self.put(way), _still(self.put(way).p[-1], LOADED)]
        else:       # nobody sees the picture: it goes up behind it
            parts.append(_plain(along([(lift, self.plane, self.foot), (lift + self.side * 120, self.plane, self.foot + self.high * .4), (self.middle + side * self.wide * .33, self.plane, self.foot + self.high * .5)], 520.)))
        back = self.leaves(act, parts, side, dice)
        gap, long = tooth * (self.much - 1), sum(part.long for part in parts)
        act.long = math.ceil((long + back.long + gap) / tooth) * tooth      # so that the wheel goes on turning evenly
        if back.long:
            back.t *= (act.long - gap - long) / back.long                   # and it takes its time where nobody sees it, to be there when the next act begins
        act.way = joined(*parts, back)
        act.came = before.way if before else act.way
        return act

    def enters(self, dice):
        """Where it comes up at the front edge of the keys."""
        if not self.stage.board:
            return None
        left, _, right, front = self.stage.board
        return left + (right - left) * dice.uniform(.2, .8), front

    def over_keys(self, dice, start, lift):
        """From the front edge to the back one, thrown back by a few keys on the way."""
        left, rear, right, front = self.stage.board
        x, y = start
        toward = min(max(lift, left + 25), right - 25)
        n = dice.choice((2, 3, 3, 4))
        points, sign = [(x, front)], 1 if x < (left + right) / 2 else -1
        for k in range(n):
            reach = left + 12 if sign < 0 else right - 12
            points.append(self.stage.key(x + (reach - x) * dice.uniform(.55, .95), front + (rear - front) * min(1., max(0., (k + dice.uniform(.35, 1.0)) / (n + .4)))))
            x, sign = points[-1][0], -sign
        points.append((toward, rear))
        speed, parts, hits, at = 330., [], [], 0.
        for k, (a, b) in enumerate(zip(points, points[1:])):
            far = math.dist(a, b)
            end = math.sqrt(max(speed ** 2 - 2 * 60. * far, 190. ** 2))     # rolling over keys costs speed
            p = np.linspace(0, 1, 12)[:, None]
            line = np.array(a) + (np.array(b) - a) * p
            parts.append(along(np.column_stack([line, np.zeros(12), p * far / self.r]), np.linspace(speed, end, 12)))
            at += parts[-1].long
            if k < len(points) - 2:
                hits.append((at, *b))
            speed = max(end * .72, 220.) + 40.                               # and a key throws it back
        way = joined(*parts)
        when = np.arange(0, way.long, .004)
        keys = np.array(self.stage.keys)
        nearest = np.concatenate([np.hypot(*(keys[None] - way.many(some)[:, None, :2]).T).T.argmin(axis=1) for some in np.array_split(when, max(1, len(when) // 256))])
        steps = [(float(max(when[i], SINKS / 7)), *self.stage.keys[nearest[i]]) for i in range(len(when)) if i == 0 or nearest[i] != nearest[i - 1]]
        return way, hits, steps, end

    def leaves(self, act, parts, side, dice):
        """Out over the upper edge, down the wall, behind the desk and along the floor."""
        x, _, z = parts[-1].p[-1][:3]
        top, stage = self.foot + self.high, self.stage
        act.next = self.enters(dice)
        over = dice.uniform(45, 95) if stage.outside else 22.
        up = math.sqrt(2 * PULL * (top + over - z))
        falls = up / PULL + math.sqrt(2 * over / PULL)      # seconds until it is at the height of the edge again
        goal = beside(stage, side) if stage.outside else x + side * 40
        across = (goal - x) / falls
        down = up / PULL + math.sqrt(2 * (top + over + 12.) / PULL) if stage.outside or stage.has("rear") else falls
        s = np.linspace(0, down, max(4, int(down / .012)))
        parts.append(Trail(s, np.column_stack([x + across * s, np.full(len(s), self.plane), z + up * s - PULL * s * s / 2, side * s * 9.])))
        act.falls = side
        if not stage.board:
            return _still(parts[-1].p[-1], 0)
        end = parts[-1].p[-1][0]
        limit = stage.desk[0] / 2 - 40
        way = below(stage, min(max(end, -limit), limit), act.next, side)[:-1 if stage.has("floor") else None]
        return _plain(along(np.array([*way[:-1], (*act.next, 0.)]), 820.))

    # At a moment

    def marbles(self, t):
        """[(place, how far turned, the act, seconds since the act began, number), ...]"""
        act, now, _ = self.acts.at(t)
        for k in range(self.much):
            s = now - k * TURN / CUPS
            if 0 <= s <= act.way.long:
                yield act.way.at(s), act, s, k

    def glows(self, t):
        found = []
        for place, act, s, k in self.marbles(t):
            color, keys = self.colors[k % 3], -9 < place[2] <= 0 and place[1] > self.plane + 30
            found.append((*place[:3], GLOW, *(color * self.around(place))))
            for back, much in ((.06, .3), (.12, .18), (.2, .1)):      # what is fast draws a tail
                before = act.way.at(max(s - back, 0.))
                if not keys and math.dist(before[:3], place[:3]) > 12 and (before[2] < 0) == (place[2] < 0):
                    found.append((*before[:3], GLOW * .8, *(color * much)))
            for when, x, y in act.steps:        # key after key: full at once, then it sinks
                since = s - when + SINKS / 7
                if 0 <= since < 6 * SINKS:
                    found.append((x, y, 0., 5., *(color * 3.4 * min(since / SINKS * 3.4, 1.) * math.exp(-since / SINKS))))
            for when, x, z, much, tone in self.sounding(act, s):
                found.append((self.middle + self.side * x, self.plane, self.foot + z, 85., *(self.colors[(tone + 1) % 3] * .5 * much)))
        return found

    def around(self, place):
        """How bright the light around it is there. Over the keys it is faint, as they show the marble itself, and it goes out and on where it passes the desk's front edge."""
        _, y, z = place[:3]
        if z > 0 or not self.stage.board:
            return 1.
        off = max(self.stage.board[1] - y, y - self.stage.board[3], 0.) if z > -30 else 60.
        return (.05 + .95 * min(off / 60, 1.)) * (min(abs(z + 8) / 14, 1.) if y > 0 and -22 < z < -.5 else .57 if y > 0 and off else 1.)

    def shine(self, lamps, t):
        """Its light, and the ring that runs out over the keys from each that throws it back."""
        found, keys = lit(lamps, self.glows(t)), np.flatnonzero(lamps.what == KEYS)
        for _, act, s, k in self.marbles(t) if len(keys) else ():
            for when, x, y in act.hits:
                since = s - when
                if 0 < since < .9:
                    off = np.hypot(lamps.seen[keys, 0] - x, lamps.seen[keys, 1] - y) - RIPPLE * since
                    found[keys] += (np.exp(-.5 * (off / 11) ** 2) * .5 * (1 - since / .9))[:, None] * self.colors[k % 3]
        return found

    @staticmethod
    def sounding(act, s):
        """(when, x, z, how loud still, which color) of each bell and chime that sounds."""
        for when, part, k in act.rings:
            since = s - act.enters - when
            if 0 <= since < 3 * RINGS:
                kind, where = act.parts[part]
                x, z = where[k] if kind == "chimes" else where
                yield when, x, z, math.exp(-since / RINGS) * min(since * 18, 1.), part + k

    def parts(self, act):
        """[rails 1 to 3 as (ax, az, bx, bz, cx, cz), chimes 1 to 5 as (x, z), bells 1 and 2], those that are not there out of sight."""
        rails = [sum(p, ()) for kind, p in act if kind == "rail"]
        chimes = next((p for kind, p in act if kind == "chimes"), [])
        bells = [p for kind, p in act if kind == "bell"]
        rails += [(-.3 * self.wide, -40, 0, -46, .3 * self.wide, -52)] * (3 - len(rails))
        return np.array([v for p in (rails, list(chimes) + [(0., -30.)] * (5 - len(chimes)), bells + [(0., -30.)] * (2 - len(bells))) for one in p for v in one])

    def flat(self, act, s):
        """A marble as the picture has it: across, up, how far turned, and whether its light is there."""
        x, y, z, turned = act.way.at(max(s, 0.))
        return *flat(self.stage, x, y, z), turned, float(z > 0 or 0 <= y - self.plane < 250)

    def busy(self, t):
        return any(abs(p[0] - self.middle) < self.wide / 2 and p[1] <= self.plane + 1 and 0 < p[2] - self.foot < self.high for p, *_ in self.marbles(t * self.pace))

    def draw(self, t):
        act, now, _ = self.acts.at(t)
        there = min(max((now - .3) / 3., 0.), 1.)
        parts = self.parts(act.parts)
        if act.last and there < 1:
            each = np.clip(there * 1.6 - np.linspace(0, .6, len(parts)), 0, 1)
            parts = self.parts(act.last) * (1 - each * each * (3 - 2 * each)) + parts * each * each * (3 - 2 * each)
        loud, squeezed, fired = np.zeros((7, 2)), 0., 0.
        marbles, before = [(0., 0., 0., 0.)] * 3, [(0., 0., 0., 0.)] * 3
        for place, _, s, k in self.marbles(t):
            marbles[k] = self.flat(act, s)
            before[k] = *self.flat(act, s - .05)[:2], *self.flat(act, s - .12)[:2]
            for when, x, z, much, tone in self.sounding(act, s):
                n = next((i for i in range(7) if abs(parts[18 + 2 * i] - x) + abs(parts[19 + 2 * i] - z) < 1e-6), None)
                if n is not None and much > loud[n, 0]:
                    loud[n] = much, tone
            wait = s - act.shot
            if -LOADED < wait < 0:
                squeezed = 1 - (wait / LOADED) ** 2
            elif 0 <= wait < 1.2:
                fired = math.exp(-wait * 4) * math.cos(wait * 26)
        turn = (t % TURN) / TURN * 2 * math.pi
        rail = [part for i in range(3) for part in (parts[6 * i:6 * i + 4], parts[6 * i + 4:6 * i + 6])]
        cup = act.cup if not act.last or there > .5 else (act.cup[0], act.cup[1] - 60)
        return [(t % 3600, self.much, self.r, self.side), (self.middle, self.foot, self.wide, self.high), *marbles, *self.colors, *rail,
                (*self.wheel, turn), (*cup, squeezed, fired), *((*parts[18 + 2 * i:20 + 2 * i], *loud[i]) for i in range(7)), *before,
                (self.middle - .16 * self.wide, self.foot + .8 * self.high)]


def _still(place, seconds):
    return Trail([0., max(seconds, 1e-6)], [place, place])


def _plain(trail):
    return Trail(trail.t, np.column_stack([trail.p, np.zeros(len(trail.t))]))
