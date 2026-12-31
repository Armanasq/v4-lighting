"""Somewhere Else: the room travels from place to place while you work, so slowly that it should not be seen to move. See made.py.

It goes on only while keys or the pointer say that the eyes are busy on the screen, and stands within a picture once they rest for STILL seconds: then somebody may be looking up.
Nothing else tells it. Whoever stops again and again to catch it (LOOKS times within HUNT seconds) finds it standing for WARY seconds, however much they type. And the next time
that they look up someone has lit a small light there, which is gone again later.

How slow is slow enough? SPEED is the most that a light changes in a second, as a distance in OKLab. It and the fastest that can be set, 1.5 times as much, are our own choice: nobody has
tested this room. What is known of others:
- 198 people were told to pay attention to a couch in a picture whose hue went 1.5 degrees a second, each for a time drawn by chance up to 40 s. 43 of them, 21.7 %, noticed it (Frey and Whitney
  2026, "Slow change blindness from serial dependence", experiment 2, doi 10.1186/s12915-026-02700-w). By our own sum, from its hue, saturation and value, that is .0029 to .0059 a second,
  .0044 on average: SPEED is at the lower end of it, 1.5 times SPEED in its middle. Their couch kept its saturation and value. Here light and dark change too.
- Changes of color all over a still picture are hardest to detect if they are smooth, keep the same brightness and do not come together (Goddard and Clifford 2013, doi 10.1167/13.5.20,
  only its abstract was read). So each area has a time of its own to change, and none ever jumps.
- The light on a desk may change by about a fifth before people at office tasks notice, whether that takes no time or 16 s (Shikakura and others 2003, as told by Newsham and others 2006, "The
  effect of ramps in temperature and electric light level on office occupants"). Nothing here is set by that: from place to place the light changes by much more.
Here the eyes are on the screen, not on the wall. But where they are is a guess: who types blind and watches the wall for minutes can find out that it creeps.
"""
import math
import zlib

import numpy as np

from ..core import keepsakes, pictures
from . import made

COLUMNS, RING = 11, 12       # areas on the wall above the desk, and around the monitor: 5 below, left, right, 5 above
SPEED = .003                 # see above
WAY = 900.                   # seconds of work from one place to the next, at the usual speed
STILL, BUSY = 1.5, .3        # seconds without a key or the pointer after which it stands; and the share of the last seconds with some that it needs to go on
LOOKS, HUNT, WARY = 3, 90., 240.
JUMP = .02                   # An LED goes in 255 steps, so in the dark a single one is a jump, and one just notices .02 in OKLab. Each area gets the light that it needs to stay below that, and no
                             # more: 2 to 5 % of white, by its hue
DARK, APART = .45, .3        # below this lightness two LEDs that step at once would still be a jump: there only one of an area does, and the next one not before so many seconds
ONE = np.linalg.inv(made.AS_SEEN) / 255  # what one step of each LED of a strip adds, as light of a screen
STEP = .25                   # seconds at most that count between two pictures: the service rests longer, and then nothing was done anyway

# Each place: what the wall above the desk shows from left to right, around the monitor the horizon below, the left, the right and the sky above; the floor; the keys as (color, share of them lit,
# the others); and what may be there: its place on the wall and its color. As sent to the lights.
PLACES = {
    "glacier": dict(ground=(0x5AC8FF, 0xB4F0FF, 0xDCFAFF, 0x78D2FF, 0x28A0F0, 0x0050B4, 0x000A32, 0x00143C, 0x3CB4F0, 0xA0E6FF, 0x3296E6),
                    low=(0x46A0E6, 0x2878D2, 0x0A3C96, 0x001450, 0x1E6EC8), left=0x1450AA, right=0x0A3282, top=(0x0A2878, 0x081E64, 0x061650, 0x061650, 0x081E64),
                    floor=0x003C96, keys=(0x78C8FF, .5, 0x001E50), guest=(7, 0xFF4600)),
    "forest": dict(ground=(0x021005, 0x062808, 0x3C6E0A, 0xD2DC32, 0x5A8C0F, 0x0A370A, 0x031A06, 0x021005, 0x0A2D08, 0x052308, 0x010A03),
                   low=(0x82A01E, 0x1E500C, 0x062308, 0x031405, 0x08280A), left=0x4B780F, right=0x031405, top=(0xDCDC46, 0x6E960F, 0x0C320A, 0x041A06, 0x020F04),
                   floor=0x041E05, keys=(0x3C780A, .3, 0x020F03), guest=(8, 0xFF8C1E)),
    "desert": dict(ground=(0x1E0502, 0x500F02, 0xB43C05, 0xFF780F, 0xFF9B28, 0xC84B08, 0x6E1E03, 0x320A02, 0x1E0502, 0x140302, 0x0F0202),
                   low=(0x5A143C, 0x46104B, 0x280A50, 0x1E0850, 0x140646), left=0x1E0A5A, right=0x0F0640, top=(0x0C0646, 0x0A0540, 0x0A0540, 0x1E1E78, 0xB4C8FF),
                   floor=0x280802, keys=(0xA0B4FF, .1, 0x06021E), guest=(8, 0xFF5000)),
    "ocean": dict(ground=(0x000A14, 0x00141E, 0x000C1E, 0x000A1E, 0x001428, 0x001E32, 0x00323C, 0x009678, 0x00DCA0, 0x005A50, 0x001423),
                  low=(0x00142D, 0x001932, 0x00233C, 0x002D46, 0x003C50), left=0x003250, right=0x001E3C, top=(0x005078, 0x0082AA, 0x1EB4D2, 0x006E96, 0x003C64),
                  floor=0x000A1E, keys=(0x00B48C, .08, 0x00081A), guest=(2, 0xFFE6B4)),
    "city": dict(ground=(0xFF6E0A, 0x5A1E02, 0xFFA032, 0xFFBE5A, 0x781E02, 0xFF780F, 0x1E0601, 0x0A0301, 0xC84B05, 0xFF9628, 0x461402),
                 low=(0x501402, 0x6E2305, 0x501402, 0x140502, 0x3C0F02), left=0x0A0514, right=0x080412, top=(0x03030F, 0x03030F, 0x04040F, 0x03030F, 0x03030F),
                 floor=0x230A01, keys=(0xFFA03C, .38, 0x0A0402), guest=(7, 0x1E5AFF)),
}


def lab(colors):
    """OKLab of colors as sent."""
    raw = np.asarray(colors, np.int64)
    return pictures.oklab(pictures.linear(np.stack([raw >> 16 & 255, raw >> 8 & 255, raw & 255], axis=-1) / 255.))


def areas(place, guest):
    """The colors of all areas of a place: the wall, the ring, the floor."""
    ground = list(place["ground"])
    if guest:
        ground[place["guest"][0]] = place["guest"][1]
    found = lab([*ground, *place["low"], place["left"], place["right"], *place["top"], place["floor"]])
    jump = np.linalg.norm(pictures.oklab(pictures.from_oklab(found)[:, None] + ONE / 1e3) - found[:, None], axis=2).max(axis=1) * 1e3
    return found * np.maximum(jump / JUMP, 1)[:, None] ** .5  # OKLab goes with the cube root of light, so with k times the light a step is k ** (2 / 3) times smaller, and all of it k ** (1 / 3) larger


class Show(made.Base):
    def __init__(self, stage):
        self.before, self.idle, self.rested, self.wary, self.owed = None, math.inf, [], -math.inf, False
        self.busy, self.moving = 0., False
        self.names, self.at, self.done, self.said = list(PLACES), None, 0., 0  # done: seconds that this way has gone on
        super().__init__(stage)

    def tell(self, values, colors, tempo):
        super().tell(values, colors, tempo)
        if self.at is None or values["place"] != self.said:       # a place that was just chosen shows at once
            self.said = values["place"]
            self.at = int(values["place"]) - 1 if values["place"] else keepsakes.today() % len(PLACES)
            self.now = areas(PLACES[self.names[self.at]], False)
            self.keys = self.keyed(self.at, self.key_of)
            self.held = None
            self.go()

    def arrange(self, stage):
        super().arrange(stage)
        x, z = stage.spots[:, 0], stage.spots[:, 2]
        wall, ring = stage.shines == made.WALL, stage.shines == made.RING
        wide = max(stage.width, 2 * abs(x[wall]).max(initial=0)) or 1.
        self.area = np.full(len(x), COLUMNS + RING)              # the floor and single lights
        self.area[wall] = np.clip((x[wall] / wide + .5) * COLUMNS, 0, COLUMNS - 1).astype(int)
        if ring.any():
            (left, right), (low, high) = ((v[ring].min(), v[ring].max()) for v in (x, z))
            across = np.clip((x - left) / max(right - left, 1.) * 5, 0, 4).astype(int)
            side = np.where(z < low + 20, across, np.where(z > high - 20, 7 + across, np.where(x < (left + right) / 2, 5, 6)))
            self.area[ring] = COLUMNS + side[ring]
        self.lies = np.zeros(len(x), bool)
        for board in stage.boards():
            self.lies[board] = True
        self.key_of = np.array([zlib.crc32(b"%d %d" % (round(a), round(b))) / 2 ** 32 for a, b in stage.spots[self.lies, :2]])  # a number of its own for each key, the same each time
        if getattr(self, "at", None) is not None:
            self.keys = self.keyed(self.at, self.key_of)
            self.aim = self.keyed(self.next, self.key_of)

    def keyed(self, number, own):
        lit, share, others = PLACES[self.names[number]]["keys"]
        return np.where((own * 7.13 % 1 < share)[:, None], *lab([lit, others])[:, None])

    def arrive(self):
        self.now, self.keys, self.at = self.end, self.aim, self.next
        self.go()

    def go(self):
        """Set out for the next place. Each area gets a time of its own, as long as its change needs at SPEED."""
        self.next, self.start = (self.at + 1) % len(PLACES), self.now
        guest, self.owed = self.owed, False
        self.end = areas(PLACES[self.names[self.next]], guest)
        self.aim = self.keyed(self.next, self.key_of)
        self.done, far = 0., np.linalg.norm(self.end - self.start, axis=1)
        need = far * math.pi / 2 / SPEED                         # a smooth change is fastest in its middle, pi / 2 times its mean
        order = np.random.default_rng(zlib.crc32(b"%d %d" % (self.at, guest))).permutation(len(far))
        turn = np.empty(len(far))
        turn[order] = np.linspace(0, 1, len(far))
        self.need = np.maximum(need, 1.)
        self.begin, self.long = turn * np.maximum(WAY - self.need, 0), max(WAY, float(self.need.max()))

    # whether anybody looks

    def hands(self, idle, now):
        """Seconds without a key or the mouse. If nobody knows, it always stands: it may never be seen to move."""
        idle = math.inf if idle is None else idle
        passed = min(max(now - (self.before if self.before is not None else now), 0.), STEP)
        self.before = now
        active = idle < .35
        self.busy += (active - self.busy) * (1 - math.exp(-passed / 2))
        if idle > STILL and self.idle <= STILL:                   # the hands just came to rest: that may be a look
            self.rested = [at for at in self.rested if now - at < HUNT] + [now]
            if len(self.rested) >= LOOKS:
                self.wary, self.rested = now + WARY, []
                self.light()
        self.idle = idle
        self.moving = idle < STILL and self.busy > BUSY and now > self.wary
        if self.moving:
            self.done += passed * self.values["pace"] * self.tempo
            if self.done >= self.long:
                self.arrive()

    def light(self):
        """Somebody lights a small light in the next place, or in the one after if it is too late for that."""
        place = PLACES[self.names[self.next]]
        area, color = place["guest"][0], lab([place["guest"][1]])[0]
        self.owed = self.done >= self.begin[area]
        if not self.owed:
            self.end[area], self.need[area] = color, max(np.linalg.norm(color - self.start[area]) * math.pi / 2 / SPEED, 1.)
            self.long = float((self.begin + self.need).max())

    def stepped(self, areas, now):
        """The amounts of light to give to a strip for each area, see DARK."""
        want = made.on_wall(np.clip(pictures.from_oklab(areas), 0, 1)) * 255
        if self.held is None or not self.real:
            self.held, self.last = np.round(want), np.full(len(want), -math.inf)
        dark, off = areas[:, 0] < DARK, abs(want - self.held)
        self.held[~dark] = np.round(want[~dark])
        due = np.flatnonzero(dark & (off.max(axis=1) > .5) & (now - self.last > APART) & self.moving)
        most = off[due].argmax(axis=1)
        self.held[due, most], self.last[due] = np.round(want[due, most]), now
        return np.where(dark[:, None], self.held, want) / 255

    def colors(self, now, locked):
        if not self.real:                                         # a small picture in the window: the way in fast motion
            passed, self.before = min(max(now - (now if self.before is None else self.before), 0), 1), now
            self.done += 150 * passed
            if self.done >= self.long:
                self.arrive()
        part = np.clip((self.done - self.begin) / self.need, 0, 1)
        part = .5 - .5 * np.cos(math.pi * part)
        now_shown = self.start + (self.end - self.start) * part[:, None]
        shown = now_shown[self.area]
        if self.lies.any():
            one = np.clip((self.done / self.long * 1.6 - self.key_of * .6), 0, 1)[:, None]
            shown[self.lies] = self.keys + (self.aim - self.keys) * one
        out, strips = self.sent(np.clip(pictures.from_oklab(shown), 0, 1)), self.stage.shines != made.DESK
        out[strips, :3] = pictures.encoded(self.stepped(now_shown, now)[self.area[strips]])
        return out

