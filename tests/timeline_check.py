#!/usr/bin/env python3
"""Checks timelines: layers that change by themselves, while something holds or when something happens, and profiles that switch on in the same way. From
looks.json down to the bytes that made-up lights get. No device is touched.

    python3 tests/timeline_check.py [part ...]

What each part must show stands in its docstring, written before its first run. All colors are worked out by hand: a still color C at strength s over black
is C x s, rounded (engine.h: fading to black is exactly a scaling of the value), and between two colors each of red, green and blue goes in a straight line."""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import signals_check as base  # noqa: E402  the made-up lights, desks and services of that check. It sets the folders up
from signals_check import KB, NAMES, at, looks, loop, playing, rows  # noqa: E402

ROW = rows("a:row")
WHITE = {"pattern": "sync", "colors": [0xFFFFFF]}
FPS = 50
PARTS = {}


def part(function):
    PARTS[function.__name__] = function
    return function


def frames(**names):
    """{"opacity": [(at, value, curve), ...]} as looks.json has it."""
    return {name.replace("_", " "): [dict(zip(("at", "value", "curve"), one)) for one in found] for name, found in names.items()}


def line(begin=0, middle=0, end=0, **more):
    said = {key: more.pop(key) for key in ("once", "leave", "event", "toggle", "again") if key in more}
    return {"timeline": {"begin": begin, "middle": middle, "end": end, "frames": frames(**more), **said}}


class Film:
    """A profile on one row of lights, picture by picture: film(2.5) is the first light's color 2.5 s after the first one. `then`: {second: what happens}"""
    def __init__(self, layers, until, then=None, device=ROW, readings=None, idle=None, play=None):
        self.play, self.seen, then = play or playing(layers, (device, 0., 0.)), [], dict(then or {})
        for i in range(round(until * FPS) + 1):
            now = i / FPS
            for when in [when for when in then if when <= now + 1e-9]:
                then.pop(when)(self.play)
            self.seen.append(self.play.frames(100 + now, idle(now) if idle else 0., readings(now) if readings else None)[device.id])

    def __call__(self, now, light=0):
        return tuple(self.seen[round(now * FPS)][3 * light:3 * light + 3])

    def grays(self, *moments):
        """The red of the first light at these moments."""
        return [self(now)[0] for now in moments]


@part
def smoke():
    """One layer, from the file to the bytes. White whose strength goes from 0 to 1 in the first second, back to 0 in a middle of 2 s that repeats: at 0 s 0, .2 s
    51, .6 s 153, 1 s 255; in the middle 2 s is half: 128 (127.5), 2.98 s is .01: 3 (2.55); then it repeats: 3 s 255, 4 s 128, 5 s 255. A
    change that faded in for .4 s, as other changes do, would be behind at .2 s."""
    film = Film([{**WHITE, **line(1, 2, opacity=[(0, 0), (1, 1), (3, 0)])}], 5)
    got = film.grays(0, .2, .6, 1, 2, 2.98, 3, 4, 5)
    return got == [0, 51, 153, 255, 128, 3, 255, 128, 255], got


@part
def moments():
    """What moments say. Red to blue over 2 s: at 1 s 128 0 128 (127.5). Each curve a quarter of the way from black to white: straight 64 (63.75), soft
    3/16 - 2/64 = .15625: 40, slow start 1/16: 16, slow end 7/16: 112, held 0, and one that a later version may have goes straight. Before the first
    moment and after the last it stays. A second color of a layer with one: a gradient from left to right gets it, white to black, at once from the
    first to the last light, and turned by 180 degrees from .5 s to 1.5 s it is the other way round; in the middle, at 90 degrees, the whole row,
    which has no height, has one color. The look's tempo counts: at 2, .2 s are .4: 102."""
    def quarter(curve):
        return Film([{**WHITE, **line(4, opacity=[(0, 0, curve), (4, 1)])}], 1)(1)[0]
    blend = Film([{**WHITE, **line(4, color_1=[(1, 0xFF0000), (3, 0x0000FF)])}], 3.6)
    colors = blend(0), blend(1), blend(2), blend(3), blend(3.6)
    curves = [quarter(curve) for curve in ("line", "soft", "slow start", "slow end", "hold", "later")]
    turned = Film([{"pattern": "gradient", "colors": [0xFFFFFF], **line(2, color_2=[(0, 0)], direction=[(.5, 0), (1.5, 180)])}], 1.8)
    ends = [(turned(now)[0], turned(now, 9)[0]) for now in (0, .5, 1, 1.6)]
    play = playing([{**WHITE, **line(1, 9, opacity=[(0, 0), (1, 1)])}], (ROW, 0., 0.))
    play.looks["desk"]["tempo"] = 2.
    fast = Film(None, .5, play=play)(.2)[0]
    good = (colors == ((255, 0, 0), (255, 0, 0), (128, 0, 128), (0, 0, 255), (0, 0, 255)) and curves == [64, 40, 16, 112, 0, 64]
            and [ends[0], ends[1], ends[3]] == [(255, 0), (255, 0), (0, 255)] and ends[2][0] == ends[2][1] and fast == 102)
    return good, f"{colors}, curves {curves}, gradient {ends}, at double tempo {fast}"


@part
def holds():
    """While the load is above 50. The parts are 1 s up, 1 s at full that repeats as 255 to 204, .5 s down. It holds from .5 to 3.2 s: dark
    until .5, then half at 1 s: 128, the middle from 1.5, .4 s in it 255 - .4 x 51 = 234.6: 235, and so again a round later, 2.9. "finish": the
    round that runs until 3.5 goes on, 3.3 is .8 in: 214.2, and then the end, 3.75: half of 255 is 128, and from 4 on dark. "end": the
    end is there at 3.2: 3.45 is its half, 128, and 3.7 dark. "once": after one middle comes the end, 2.75: 128, and from 3 on dark although it holds.
    A condition that ends and comes back during the round does not start it anew: gone from 2 to 2.2, all is as before. Over a blue layer the
    blue shows whenever this one does not. Without a reading nothing starts. A layer for an idle computer begins when that is idle for 2 s."""
    shape = {"opacity": [(0, 0), (1, 1), (1.999, .8), (2, 1), (2.5, 0)]}
    only = {"only": {"name": "cpu", "above": 50}}

    def film(until=4.2, times=((.5, 3.2),), below=(), **more):
        return Film([*below, {**WHITE, **only, **line(1, 1, .5, **shape, **more)}], until, readings=lambda now: at(80 if any(a - 1e-9 <= now < b - 1e-9 for a, b in times) else 20))
    moments = 0, .48, 1, 1.9, 2.9, 3.3, 3.76, 4.02
    # an end at a moment that is no whole picture: 3.76 is .26 of .5 s, so .48 x 255 = 122.4
    finish, end, once = film().grays(*moments), film(leave="end").grays(2.9, 3.46, 3.7), film(once=True).grays(1.9, 2.76, 3.02, 3.18)
    back = film(times=((.5, 2), (2.2, 3.2))).grays(*moments)
    blue = film(below=[{"pattern": "sync", "colors": [0x0000FF]}])
    under = blue(.4), blue(1.5), blue(4.1)
    silent = Film([{**WHITE, **only, **line(0, 1)}], 1)
    idle = Film([{**WHITE, "when": "idle", "after": 2, **line(1, 1, opacity=[(0, 0), (1, 1)])}], 4, idle=lambda now: now).grays(1.98, 2.5, 3.5)
    want = [0, 0, 128, 235, 235, 214, 122, 0]
    good = (finish == want and back == want and end == [235, 122, 0] and once == [235, 122, 0, 0] and under == ((0, 0, 255), (255, 255, 255), (0, 0, 255))
            and not any(any(frame) for frame in silent.seen) and idle == [0, 128, 255])
    return good, f"finish {finish}, back {back}, end {end}, once {once}, over blue {under}, idle {idle}"


@part
def events():
    """When something happens. A flash from full to dark in 1 s, half after .5 s: 128. The key W at .5 s starts it, E does not: 1 s is 128, 1.5 dark. A
    second W at 1 s, "restart": at 1 s 255, at 1.5 128. "ignore": 128 and 0. "copy": white at a strength of s over white at s: on the way
    down the one below has 255 x s and the new one covers it; both at a tenth of a layer that adds: .1 x 255 = 25.5, two of them 51. Any key: E does it too. A
    program's "goal" the same, "goals" not. On and off with each: from the first on for good, 255 after 3 s, and after the second the round of 1 s
    ends and then the end of .5 s. While a condition does not hold an event does nothing."""
    def press(name):
        return lambda play: play.press(NAMES[name])
    fade = {"opacity": [(0, 1), (1, 0)]}
    w, twice = {"key": "W"}, {.5: press("W"), 1: press("W")}
    # the keys are those of a keyboard that stands far away and does not show the layer
    film = lambda then, until=2.2, layer=WHITE, **more: Film([{**layer, **line(1, **{**fade, "event": w, **more})}], until, then)  # noqa: E731
    one, other = film({.5: press("W")}).grays(.4, .5, 1, 1.5), film({.5: press("E")}).grays(.5, 1)
    again = [film(twice, again=way).grays(1, 1.5, 2) for way in ("restart", "ignore")]
    faint = {**WHITE, "blend": "add"}
    copy = film(twice, layer=faint, again="copy", opacity=[(0, .1)]).grays(.9, 1, 1.48, 1.5, 1.98, 2)
    any_ = film({.5: press("E")}, event={"key": ""}).grays(.5, 1)
    said = [film({.5: lambda play, name=name: play.event(name)}, event={"name": "goal"}).grays(.5, 1) for name in ("goal", "goals")]
    full = {"middle": 1, "end": .5, "opacity": [(0, 1), (1, 1), (1.5, 0)], "event": w, "toggle": True}
    toggle = Film([{**WHITE, **line(0, **full)}], 4.2, {.5: press("W"), 3.2: press("W")}).grays(.4, .5, 3.1, 3.4, 3.76, 4.02)
    shut = Film([{**WHITE, "only": {"name": "cpu", "above": 50}, **line(1, **fade, event=w)}], 1, {.5: press("W")}, readings=lambda now: at(20)).grays(.5, .6)
    good = (one == [0, 255, 128, 0] and other == [0, 0] and again == [[255, 128, 0], [128, 0, 0]] and copy == [26, 51, 51, 26, 26, 0] and any_ == [255, 128]
            and said == [[255, 128], [0, 0]] and toggle == [0, 255, 255, 255, 122, 0] and shut == [0, 0])
    return good, f"one {one}, another key {other}, restart and ignore {again}, copies {copy}, any key {any_}, programs {said}, on and off {toggle}, shut {shut}"


@part
def copies():
    """A thousand events in 10 s: at most 4 of a layer at the same time, so white at .1 that adds up is at most 4 x 25.5 = 102. A look with all 16 layers, of which
    four are such: the engine never gets more than 16, the other twelve stay, and each of the four shows its newest. While a program colors lights too it
    has one less for that. With every number of layers nothing fails."""
    faint, w = {**WHITE, "blend": "add", "opacity": .1}, NAMES["W"]
    flood = Film([{**faint, **line(1, event={"key": ""}, again="copy")}], 3, {i / 100: lambda play: play.press(w) for i in range(300)})
    most = max(frame[0] for frame in flood.seen)
    still = [{"pattern": "sync", "colors": [0x000001], "blend": "add", "opacity": 1}] * 12
    play, given = playing([*still, *[{**faint, "colors": [0xFF0000], **line(1, event={"key": ""}, again="copy")}] * 4], (ROW, 0., 0.)), []
    whole = play.engines["desk"]._take
    play.engines["desk"]._take = lambda look: given.append(len(look["layers"])) or whole(look)
    for i in range(200):
        play.press(w)
        frame = play.frames(100 + i / 50, painted={ROW.id: {(0, 9): 0x00FF00}} if i > 100 else None)[ROW.id]
        if i == 100:
            alone = tuple(frame[:3])
    good = most == 102 and max(given) == 16 and alone == (102, 0, 12) and tuple(frame[27:]) == (0, 255, 0)
    return good, f"at most {most}, layers for the engine at most {max(given)}, the look with 16 shows {alone}, and what a program colors {tuple(frame[27:])}"


@part
def follow():
    """A value of a layer that follows a signal, with a range on both sides: 0 to 200 of the signal is a strength of .2 to 1, so 100 is .6: 153, and -5
    and 999 stay at the ends: 51 and 255. The other way round 50 is .8: 204. A color from red to blue at half: 128 0 128. With a timeline too, at its own moment: red at
    a strength of .5 from the timeline, and the color blue from the signal. Without a reading it keeps its own: white."""
    def shown(value, name="cpu", **values):
        play = playing([{**WHITE, "follow": {key.replace("_", " "): {"name": name, **one} for key, one in values.items()}}], (ROW, 0., 0.))
        return tuple(base.settled(play, readings=at(value))[ROW.id][:3])
    ends = {"low": 0, "high": 200, "from": .2, "to": 1}
    up = [shown(value, opacity=ends)[0] for value in (100, -5, 999)]
    down, color = shown(50, opacity={**ends, "from": 1, "to": .2})[0], shown(50, color_1={"from": 0xFF0000, "to": 0x0000FF})
    both = Film([{**WHITE, "follow": {"color 1": {"name": "cpu", "from": 0xFF0000, "to": 0x0000FF}}, **line(2, opacity=[(0, 0), (2, 1)])}], 1, readings=lambda now: at(100))(1)
    silent = shown(50, name="nobody", opacity=ends)
    return up == [153, 51, 255] and down == 204 and color == (128, 0, 128) and both == (0, 0, 128) and silent == (255, 255, 255), f"{up}, down {down}, {color}, both {both}, silent {silent}"


@part
def flashing():
    """No way in flashes too fast (WCAG 2.3.1: three in a second): a middle that is white and black by turns 7.5 times a second, the same by a key pressed 7.5 times
    a second that starts over, and by copies. After the first half second at most 3 are left in any second, as the engine check holds for effects (its `strobe`).
    The detector is the one of that check. A slow one, 2 in a second, comes as it is: down to 0 and up to 255."""
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent / "native"))
    from engine_check import flashes
    turns = {"opacity": [(0, 1, "hold"), (.0667, 0)]}

    def count(layer, then=None):
        play, seen = playing([layer], (KB, 0., 0.)), []
        for i in range(360):
            if then and i % 8 == 0:
                play.press(NAMES["W"])
            frame = np.frombuffer(play.frames(100 + i / 60)[KB.id], np.uint8).reshape(-1, 3).astype(int)
            seen.append(frame[[led.row * KB.columns + led.column for led in KB.leds]])
        return flashes(np.array(seen)[30:], 60)[0], seen
    fast = count({**WHITE, **line(0, .1333, **turns)})[0]
    pressed = [count({**WHITE, **line(.1333, **turns, event={"key": "W"}, again=again)}, True)[0] for again in ("restart", "copy")]
    slow, seen = count({**WHITE, **line(0, .5, opacity=[(0, 1, "hold"), (.25, 0)])})
    good = fast <= 3 and max(pressed) <= 3 and slow in (2, 3) and np.array(seen).max() == 255 and np.array(seen)[30:].min() == 0
    return good, f"in a second: middle {fast}, keys {pressed}, the slow one {slow}"


@part
def files():
    """The file. What is right is kept as it is, with what a later version adds, and goes to another computer. What makes no sense costs that layer and is named.
    Then 3000 files with a value somewhere in a timeline, a condition or what follows a signal replaced by something wild: none stops the reading, the profile beside it stays
    as it was, and whatever is left plays with keys, events and readings without an error."""
    data = looks.clean(base.convert.convert(base.settings.clean({"sync": {}})[0], "sync")[0])[0]
    layer = {"id": 1, **WHITE, **line(1, 2, .5, opacity=[(0, 0, "soft"), (1, 1)], color_2=[(0, 5)], once=True, leave="end", event={"key": "W"}, again="copy"), "only": {"name": "cpu", "above": 5},
             "follow": {"seconds": {"name": "cpu", "low": 0, "high": 50, "from": 1, "to": 9}, "color 1": {"name": "goals", "from": 0, "to": 255}}}
    layer["timeline"].update(leave="later", new=[1, {"a": 2}])
    looks.add(data, "New", [layer, WHITE])
    again, problems = looks.clean(json.loads(json.dumps(data)))
    kept = not problems and again == data and looks.exported(again, ["New"])["looks"][0]["layers"][0] == layer
    good, one = {"middle": 1}, {"at": 0, "value": 0}
    wrong = [5, {}, {"middle": 0}, {"middle": -1}, {"middle": 3601}, {"middle": float("nan")}, {"middle": True}, {"middle": 10 ** 400}, *({**good, **more} for more in (
        {"frames": []}, {"frames": {"opacity": []}}, {"frames": {"opacity": [0]}}, {"frames": {"opacity": [{"at": 1}]}}, {"frames": {"opacity": [{**one, "value": "1"}]}}, {"frames": {"opacity": [{**one, "at": 2}, one]}},
        {"frames": {"color 1": [{**one, "value": .5}]}}, {"frames": {"color 1": [{**one, "value": 0x1000000}]}}, {"frames": {"background": [{**one, "value": -1}]}}, {"frames": {"opacity": [one] * 65}},
        {"event": "W"}, {"event": {"key": 5}}, {"toggle": 1}, {"once": "yes"}, {"again": 5}))]
    said = [looks.layer_problem({**WHITE, "timeline": line_}) for line_ in wrong]
    bad = [looks.layer_problem({**WHITE, "follow": one}) for one in (5, {"opacity": {"name": "cpu"}}, {"opacity": {"name": "cpu", "from": 0, "to": "1"}}, {"color 1": {"name": "cpu", "from": 0, "to": .5}}, {"opacity": {"from": 0, "to": 1}})]
    dice, survived = random.Random(5), 0
    wild = [None, True, -1, 0, 1, .5, 1e308, -1e308, 10 ** 400, "", "W", "color 1", "opacity", "pattern", "lights", [], {}, [[]], {"at": 0}, float("nan"), float("inf"), "finish", 0xFFFFFF, [one], {"key": ""}]
    plain = looks.find(data, "Synced Rainbow") or data["looks"][0]

    def places(value):
        for key in value if isinstance(value, dict) else range(len(value)):
            yield value, key
            if isinstance(value[key], (dict, list)):
                yield from places(value[key])
    play = playing([WHITE], (ROW, 0., 0.))
    for number in range(3000):
        spoiled = json.loads(json.dumps(layer))
        for _ in range(dice.choice((1, 1, 2, 4))):
            holder, key = dice.choice([one for name in ("timeline", "only", "follow") if isinstance(spoiled.get(name), (dict, list)) for one in [(spoiled, name), *places(spoiled[name])]] or [(spoiled, "only")])
            if isinstance(holder, dict) and dice.random() < .3:
                holder[dice.choice(["pattern", "lights", "id", "opacity", "color 1", "color 65", "background", "keys"])] = holder.pop(key)
            else:
                holder[key] = dice.choice(wild)
        found, _ = looks.clean({**data, "looks": [plain, {"name": "Bad", "layers": [spoiled, {"pattern": "wave"}]}]})
        if found["looks"][0] != plain:
            return False, f"file {number} changed another profile"
        survived += len(found["looks"][1]["layers"]) == 2
        looks.show(found, "Bad")
        found["desk"] = play.data["desk"]
        play.arrange(found, [ROW], {})
        for i in range(4):
            play.press(NAMES["W"]), play.event("goal")
            play.frames(100 + number + i / 3, 0., at(dice.choice((0, 30, 1e12, -1e12))))
    return kept and set(said) == {"timeline"} and set(bad) == {"follow"} and 300 < survived < 2700, f"kept {kept}, damaged ones named {said.count('timeline')} of {len(wrong)}, {bad.count('follow')} of {len(bad)}; of 3000 wild ones {survived} still made sense, and none stopped anything"


class Fed(base.Seen):
    """A strip whose user has said nothing about its supply."""
    feed = None


def limits(service, run, strip, slow, ways):
    """What each of `ways`, {name: what to do}, brings: {name: (the most mA of the strip in a frame, by hand, and its brightest byte)}; and all that the light that wears out got."""
    found = {}
    for name, do in ways.items():
        do()
        run(.15)
        start = len(strip.frames)
        run(1.)
        new = [frame for _, frame in strip.frames[start:]]
        found[name] = max(round(87 + sum(frame) / 255 * 20) for frame in new), max(map(max, new))
    return found, [tuple(frame) for _, frame in slow.frames]


@part
def service():
    """From a program and a key to the bytes, through the running service, and what holds for each way in which a color comes. A strip of 87 lights whose user said nothing
    about its supply gets at most 680 mA: 87 when dark and 5220 for white, so white is 28 (tests/power_check.py), here for a timeline, an event, a value that follows a signal and a color of a
    program. It is dark while the event has not come. A light that stores each color gets the green of its settings once, and nothing more through a hundred events.
    `--event goal` says nothing, and a name that is none is refused."""
    strip, slow = Fed(rows("b:strip", 87)), base.Seen(rows("c:slow", 1))
    slow.belongs({"keeps": True, "power": "maker", "fps": 30})  # so what it is asked to draw is what it would store
    mine = {"lights": [{"device": strip.device.id}]}
    green = {"pattern": "sync", "colors": [0x00FF00], "lights": [{"device": slow.device.id}]}
    layers = [{**WHITE, **mine, "id": 1, **line(0, .5, opacity=[(0, 0), (.25, 1), (.5, 0)])}, {**WHITE, "id": 2, **line(1, event={"name": "goal"}, again="restart")},
              {**WHITE, **mine, "id": 3, "follow": {"opacity": {"name": "build", "from": 0, "to": 1}}}, {**green, "id": 4}]
    service, run = base.serving([green], strip, slow)
    base.switched(True)
    with loop.Store().edit("Bright") as data:
        data["app"]["brightness"] = 100
    run(1.)
    dark, answers = max(strip.frames[-1][1]), []

    def only(*numbers):
        with loop.Store().edit("Tried", chosen=True) as data:
            looks.find(data, "Tried")["layers"] = [layer for layer in layers if layer["id"] in (*numbers, 4)]
        run(.3)

    def goals():
        only(2)
        base.told(run, {"do": "event", "name": "goals"})
        run(.5)
        answers.append(max(strip.frames[-1][1]))
        for _ in range(100):
            answers.append(base.told(run, {"do": "event", "name": "goal"}))
    ways = {"timeline": lambda: only(1), "event": goals, "follow": lambda: (only(3), base.told(run, {"do": "signal", "name": "build", "value": 100})),
            "program": lambda: (only(), base.told(run, {"do": "color", "device": strip.device.id, "color": "#FFFFFF"}))}
    got, steady = limits(service, run, strip, slow, ways)

    def call(name):
        done = subprocess.Popen([sys.executable, str(base.ROOT / "v4lighting.py"), "--event", name], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        while done.poll() is None:
            run(.05)
        return done.returncode, "".join(done.communicate())
    said, refused = call("goal"), call("Goal!")
    good = (dark == 0 and answers == [0] + [{"ok": True}] * 100 and all(most <= 680 and top == 28 for most, top in got.values()) and steady == [(0, 255, 0)] and said == (0, "") and refused[0] and "a-z" in refused[1])
    return good, f"mA and brightest byte {got}, before the event {answers[0]}, the light that wears out {steady}, {said}, {refused}"


def main():
    wanted = sys.argv[1:] or list(PARTS)
    if set(wanted) - set(PARTS):
        sys.exit(f"Parts: {', '.join(PARTS)}")
    bad = []
    cache = os.environ.get("XDG_CACHE_HOME") or tempfile.mkdtemp(prefix="v4-timeline-cache-")
    for name in wanted:
        folder = Path(tempfile.mkdtemp(prefix="v4t-"))
        (folder / "rt").mkdir(mode=0o700)
        try:
            done = subprocess.run([sys.executable, __file__, "--part", name], env={**os.environ, "V4_CHECK": str(folder), "XDG_CACHE_HOME": cache}, capture_output=True, text=True, timeout=180)
            said = done.stdout.strip() or "FAIL  " + "\n".join(done.stderr.strip().splitlines()[-6:] or ["it said nothing"])
        except subprocess.TimeoutExpired:
            said = "FAIL  not over after 180 s"
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        bad += [] if said.startswith("PASS") else [name]
        print(f"{said[:6]}{name:<9} {said[6:]}", flush=True)
    print("Timeline check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    if sys.argv[1:2] != ["--part"]:
        main()
    ok, detail = PARTS[sys.argv[2]]()
    print(f"{'PASS' if ok else 'FAIL'}  {detail}", flush=True)
    os._exit(0)
