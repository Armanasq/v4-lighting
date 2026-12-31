#!/usr/bin/env python3
"""Someone Small, the being of light: that it moves as something with a weight, notices what happens, and remembers only what it may. No light, screen, sound or key of whoever runs this is
touched: python3 tests/being_check.py [part ...]. About a minute.

Pass criteria, written before the first run. The desk is that of tests/support/desk_with_strips.py.
leap      by hand: from (0, 0, 0) to (400, 0, 300) is 500 mm, so it rises to 300 + 25 + 500 / 6 = 408.3 mm. At 3000 mm/s^2 up takes sqrt(2 * 408.3 / 3000) = .522 s and down
          sqrt(2 * 108.3 / 3000) = .269 s: .790 s in all, .437 s with 9810 mm/s^2. It lands within 1 mm, and is highest after .522 s
dark      while it flies from under the desk to the monitor and is farther than 150 mm from every light, the lights give less than a tenth of what they give before; so the eye has to
          complete the way. When it lands, more than before within .2 s
walk      it never goes faster than 780 mm/s but in the air, and it stands still for between 20 and 80 % of a minute in which nobody does anything: neither a running light nor a lamp
hide      (the gaps between two keys are between half and one and a half of their mean) 14 keys a second for 2 s: within 3 s of the last key it is under the desk, 20 times of 20. A minute at 4 keys a second: not once
beside    after a few keys and quiet, one that is at home sits within 45 to 110 mm of the nearest key that was pressed, and a shy one farther than 150 (first written as 200, but only four keys with a neighbor on both sides are that far from the hands: the farthest is at 214), each at least 18 times of 20 within
          30 s. Its eyes are two keys in one row with one key between them, 38.1 mm apart
bang      sound that goes from .05 to .9 makes a shy one flee, and one that is at home only flinches: its light grows wider, and it stays
pointer   the pointer at the left, the middle and the right of the screen: 4 s later it is nearer to that place behind the monitor than to the two others
drink     a gray screen with a green part at the right: it goes to a light of the monitor in the right half and its color is then greener than red. From a gray screen it drinks nothing
sleep     nobody there: asleep after 90 s, all dark after 15 minutes, and then the same bytes for 10 s, so that the service rests
alive     the test that it must not fail: two beings, one that gets the keys of a person and one that gets those of another evening. Who sees only the keys and where the light is can say
          which one belongs to the keys, at least 15 times of 20 (by chance: 1 time in 48). The judge here is a rule, not a person: hammering, and then farther from the hands
grows     by hand: after 8 hours in quiet company .1 + .87 * (1 - 1 / e) = .65 of all trust; 20 frights take 80 minutes of that back. After 21 days with an hour each it is .907, and there is
          a second one, on day 20 not yet
memory    not chosen, or drawn for the window: no file, and one that is there is not read. Chosen: a file that only its user can read, and what was in it is there again. Damaged in ten
          ways: no error. Deleted while it plays: it begins anew and does not write the old one again
areas     each strip in at most 13 colors: the wall behind it differs from what all lights would give by less than 6 % of the brightest place on the mean of a minute
flash     hammering, bangs and leaps for a minute: at most 3 flashes a second on more than a quarter of the lights, counted by engine_check.py's own detector
rests     another profile: none of it is there. While it shows, the screen is asked for in less than a tenth of 10 minutes
any       on other desks, for half a minute with keys and no error, some light each time: a mouse alone, a keyboard alone, a strip alone, two keyboards, a mousepad of one light, no key pressed on
          a desk without keys; and with the mesh of the whole desk, whose nodes show it where it is and are no place for it
white     (new, 31 Dec) one that is white: through the engine, which lays it over black, each light of a strip that it lights well shows D65 on a white wall, .1978, .4683 in the u'v' diagram, within
          .005, by the LEDs of the strips (support/chair.py)
time      a picture for these 323 lights takes less than 1.5 ms on the mean, two beings less than 3
"""
import json
import math
import os
import stat
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tests/native"), str(ROOT / "tests/support")]
TMP = tempfile.TemporaryDirectory(prefix="v4being-")
os.environ.update(V4_DATA=TMP.name + "/data", LOCALAPPDATA=TMP.name + "/local", XDG_CONFIG_HOME=TMP.name + "/config")

import chair  # noqa: E402
import desk_with_strips as place  # noqa: E402
from v4.core import kept, pictures, secrets  # noqa: E402
from v4.devices.network import banlanx  # noqa: E402
from v4.engine import being  # noqa: E402
from v4.system import screen  # noqa: E402

STAGE = place.stage()
GROUND = being.Ground([[tuple(spot)] for spot in STAGE.spots], STAGE.kinds, [place.DEVICES.index(next(d for d in place.DEVICES if d.id == id)) for id in STAGE.ids])
BOARD = STAGE.spots[[i for i, kind in enumerate(STAGE.kinds) if kind == "keyboard"]]
failed = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)
    if not ok:
        failed.append(name)


def one(seed=1, trust=.8):
    found = being.Being(GROUND, seed, trust=trust)
    found.thirst = 1e9
    return found


def live(being_, seconds, now, keys=lambda t: (), each=None, rate=60):
    """Let it live on, with the names of the keys that are pressed in each step."""
    for i in range(round(seconds * rate)):
        now += 1 / rate
        for name in keys(now):
            being_.key(place.key(STAGE, name))
        being_.step(now)
        if each:
            each(now)
    return now


def typist(rate, dice, names="ASDFJKLEIO"):
    next_ = [None]

    def keys(now):
        next_[0] = now + dice.uniform(0, 1 / rate) if next_[0] is None and rate else next_[0]
        if not rate or now < next_[0]:
            return []
        next_[0] += dice.uniform(.5, 1.5) / rate
        return [str(dice.choice(list(names)))]
    return keys


def leap():
    for weight, up, whole in ((1., .5217, .7905), (3.27, .2885, .4371)):
        leg = GROUND.leap((0, 0, 0), (400, 0, 300), 0, weight)
        times = np.linspace(0, leg.long, 2001)
        high = [leg.at(t)[2] for t in times]
        check("leap", abs(leg.long - whole) < .002 and abs(times[int(np.argmax(high))] - up) < .002 and math.dist(leg.at(leg.long), (400, 0, 300)) < 1 and abs(max(high) - 408.33) < .1,
              f"weight {weight}: {leg.long:.3f} s, highest {max(high):.1f} mm after {times[int(np.argmax(high))]:.3f} s")


def dark():
    found = one(5)
    now = live(found, 2, 0.)
    found.lamp = int(GROUND.under[np.argmin(np.linalg.norm(GROUND.points[GROUND.under] - (-600, -100, -45), axis=1))])
    found.region, found.place, found.legs, found.act, found.until = GROUND.home[found.lamp], GROUND.points[found.lamp].copy(), [], "idle", now + 1
    now = live(found, .9, now)
    before, seen, landed = found.light().sum(), [], []
    found.go(int(GROUND.high[np.argmin(np.linalg.norm(GROUND.points[GROUND.high] - (-280, -200, 300), axis=1))]), "stroll")

    def each(now):
        if found.flying:
            seen.append((np.linalg.norm(GROUND.points - found.place, axis=1).min(), found.light().sum() / before))
            landed.clear()
        elif seen and len(landed) < 12:
            landed.append(found.light().sum() / before)
    live(found, 5, now, each=each)
    far = [light for away, light in seen if away > 150]
    check("dark", far and max(far) < .1 and landed and max(landed) > 1, f"{len(far) / 60:.2f} s of {len(seen) / 60:.2f} s in the air far from all lights, with at most {max(far or [9]):.3f} of the light; landing {max(landed or [0]):.2f}")


def walk():
    fastest, still = 0., []
    for seed in range(8):
        found, last, stood = one(seed), [None], [0]
        now = live(found, 5, 0.)

        def each(now):
            nonlocal fastest
            if last[0] is not None:
                gone = math.dist(found.place, last[0]) * 60
                stood[0] += gone < 5
                if not found.flying and not last[1]:
                    fastest = max(fastest, gone)
            last[:] = [found.place.copy(), found.flying]
        for _ in range(6):
            found.since = now
            now = live(found, 10, now, each=each)
        still.append(stood[0] / 3600)
    check("walk", fastest <= 781 and .2 < min(still) and max(still) < .8, f"at most {fastest:.0f} mm/s, still for {min(still):.0%} to {max(still):.0%} of the time")


def hide():
    hidden, calm = 0, 0
    for seed in range(20):
        dice, found = np.random.default_rng(seed), one(seed, trust=.5)
        now = live(found, 20, 0., typist(1., dice))
        now = live(found, 2, now, typist(14., dice))
        reached = []
        live(found, 3, now, each=lambda now: reached.append(found.act in ("hide", "peek") and found.place[2] < -30))
        hidden += any(reached)
        found, acts = one(seed, trust=.5), set()
        live(found, 60, 0., typist(4., dice), each=lambda now: acts.add(found.act))
        calm += "flee" not in acts
    check("hide", hidden == 20 and calm == 20, f"hidden {hidden} of 20, calm at 4 keys a second {calm} of 20")


def beside():
    for trust, low, high in ((.92, 45, 110), (.12, 150, 1e3)):
        good, eyes = 0, 0
        for seed in range(20):
            found, seen = one(seed, trust=trust), []
            now = live(found, 2, 0.)
            for i, name in enumerate("ASDFJKLEIO"):
                now = live(found, .3, now, lambda t, name=name, first=now: [name] if t - first < 1 / 60 + 1e-9 else [])
            pressed = np.array([place.key(STAGE, name) for name in "ASDFJKLEIO"])

            def each(now):
                if found.act == "sit" and not found.legs:
                    seen.append(np.linalg.norm(pressed - found.place, axis=1).min())
                    if found.lids > .9:
                        light = found.light()
                        white = np.flatnonzero((light.min(axis=1) > .3) & (np.array(STAGE.kinds) == "keyboard"))
                        spots = STAGE.spots[white]
                        nonlocal eyes
                        eyes += len(white) == 2 and abs(math.dist(*spots) - 38.1) < 1.5 and abs(spots[0][1] - spots[1][1]) < 1
                        looked.append(len(white))
            looked = []
            live(found, 30, now, each=each)
            good += bool(seen) and low <= seen[-1] <= high
        check("beside", good >= 18 and eyes > 0, f"trust {trust}: {good} of 20 sit where they should; eyes right in {eyes} pictures")


def bang():
    acts = {}
    for trust in (.12, .92):
        found = one(3, trust=trust)
        now = live(found, 8, 0.)
        found.hear(.05)
        now = live(found, 1, now)
        found.since = now
        found.hear(.9)
        wide = found.squash
        live(found, .1, now)
        acts[trust] = found.act, wide
    check("bang", acts[.12][0] in ("flee", "hide") and acts[.92][0] not in ("flee", "hide") and acts[.92][1] >= .8, f"shy: {acts[.12][0]}, at home: {acts[.92][0]}, wider by {acts[.92][1]}")


def pointer():
    high = STAGE.spots[GROUND.high]
    left, right = high[:, 0].min(), high[:, 0].max()
    places, right_ones = [left, (left + right) / 2, right], []
    for n, share in enumerate((0., .5, 1.)):
        found = one(4)
        now = live(found, 3, 0.)
        for i in range(24):  # the hand moves about there
            found.hand(share + .01 * math.sin(i), .2)
            now = live(found, .25, now)
        right_ones.append(int(np.argmin([abs(found.place[0] - x) for x in places])) == n and found.place[2] > 40)
    check("pointer", all(right_ones), f"left, middle, right: {right_ones}")


def picture(green):
    monitor = screen.Monitor(0, 0, 1920, 1080, 597, 336)
    columns, rows = monitor.grid
    colors = np.full((rows, columns, 4), 90, np.uint8)
    if green:
        colors[rows // 3:rows * 2 // 3, columns * 4 // 5:] = (40, 220, 30, 0)
    return screen.Seen((monitor,), (colors.tobytes(),), 0., 1)


def drink():
    seen = {}
    for green in (True, False):
        player, engine = place.playing({"pattern": "being", "nature": 3})
        now, asked, place_ = 0., [], []
        for i in range(60 * 45):
            now += 1 / 60
            player.frames(now, 0., pointer=lambda: None, screen=lambda: picture(green))
            show = next(iter(engine._made.values()))[1]
            asked.append(show.being.act)
            if show.being.act == "drink":
                place_.append(show.being.place.copy())
        body = show.being.worn
        seen[green] = place_, body
    places, body = seen[True]
    check("drink", places and places[0][0] > 0 and places[0][2] > 40 and body is not None and body[1] > body[0] and not seen[False][0] and seen[False][1] is None,
          f"drank at {np.round(places[0]) if places else None}, wears {None if body is None else np.round(body, 2)}; from gray: {len(seen[False][0])}")


def sleep():
    found = one(6)
    now = live(found, 90, 0.)
    act = found.act
    now = live(found, 810, now, rate=20)
    frames = []
    live(found, 10, now, each=lambda now: frames.append(being.cover(found.light()).tobytes()))
    check("sleep", act == "sleep" and len(set(frames)) == 1 and not any(frames[0]), f"after 90 s: {act}; after 15 minutes {len(set(frames))} picture(s), the brightest {np.frombuffer(frames[0], np.float32).max():.3f}")


def evening(seed):
    """Two minutes at the keys: quiet, writing and now and then hammering. [(when, key), ...], and when the hammering ended."""
    dice, found, ends, now = np.random.default_rng(seed), [], [], 8.
    while now < 115:
        rate, long = (15., 2.) if dice.random() < .35 else (0., dice.uniform(5, 12)) if dice.random() < .5 else (3.5, dice.uniform(6, 14))
        found += [(now + t, str(dice.choice(list("ASDFJKLEIO")))) for t in np.sort(dice.uniform(0, long, int(rate * long)))]
        now += long
        if rate > 10:
            ends.append(now)
            now += dice.uniform(6, 10)
    return found, ends


def alive():
    right, hands = 0, place.key(STAGE, "G")
    evenings = [evening(seed) for seed in range(100, 200)]
    evenings = [e for e in evenings if e[1]][:40]
    for n in range(20):
        (mine, ends), (others, _) = evenings[2 * n], evenings[2 * n + 1]
        scores = []
        for keys in (mine, others):
            found, far, left = one(n, trust=.6), [], list(keys)

            def pressed(now):
                names = []
                while left and left[0][0] <= now:
                    names.append(left.pop(0)[1])
                return names
            live(found, 120, 0., pressed, each=lambda now: far.append(math.dist(found.place, hands) + 300 * (found.place[2] < -30)))
            scores.append(np.mean([np.mean(far[int(60 * e):int(60 * (e + 2))]) - np.mean(far[max(int(60 * (e - 4)), 0):int(60 * (e - 1.7))]) for e in ends]))
        right += scores[0] > scores[1]
    check("alive", right >= 15, f"the rule tells which one belongs to the keys {right} times of 20")


def grows():
    a, b = being.trust(8 * 3600, 0), being.trust(8 * 3600 + 20 * 240, 20)
    day, found, real = kept.today(), {}, kept.today
    kept.on = True
    try:
        for age in (20, 21):
            kept.forget()
            kept.keep_being({"born": day - age, "calm": 21 * 3600., "frights": 0, "color": None, "likes": {}, "second": 0})
            player, engine = place.playing({"pattern": "being"})
            player.frames(0., 0., pointer=lambda: None, screen=lambda: None)
            show = next(iter(engine._made.values()))[1]
            found[age] = show.being.trust, show.second is not None
    finally:
        kept.on, kept.today = False, real
        kept.forget()
    check("grows", abs(a - .65) < .001 and abs(a - b) < 1e-9 and abs(found[21][0] - .907) < .001 and found[21][1] and not found[20][1], f"8 hours: {a:.3f}, with 20 frights and 80 minutes more {b:.3f}; days: {found}")


def memory():
    path = secrets.folder() / kept.BEING
    life = {"born": kept.today() - 5, "calm": 7200., "frights": 3, "color": [.1, .5, .2], "likes": {(2, -2, 3): 50.}, "second": 0}

    def shown(real=True):
        player, engine = place.playing({"pattern": "being"})
        engine.real = real
        player.frames(0., 0., pointer=lambda: None, screen=lambda: None)
        return player, next(iter(engine._made.values()))[1]

    kept.on = False
    player, show = shown()
    for i in range(1300):
        player.frames(i * .5, 0., pointer=lambda: None, screen=lambda: None)
    none = not path.exists()
    kept.keep_being(life)
    unread = shown()[1].life["frights"] == 0
    kept.on = True
    engine_only = place.playing({"pattern": "sync"})[1]  # as the window draws: an engine that is not `real`
    from v4.engine import native
    small = native.Engine(engine_only.devices)
    small.render({"pattern": "being"}, 0.)
    window = next(iter(small._made.values()))[1].life["frights"] == 0
    player, show = shown()
    read = show.life == life and abs(show.being.birth[1][1] - .5) < 1e-6
    for i in range(1300):
        player.frames(i * .5, 0., pointer=lambda: None, screen=lambda: None)
    again, mode = kept.being(), stat.S_IMODE(path.stat().st_mode) if os.name == "posix" else 0o600
    grown = again["calm"] > 7200 and again["born"] == life["born"]
    check("memory", none and unread and window and read and grown and mode == 0o600, f"off: file {not none}, read {not unread}; in the window read {not window}; again {read}; {again['calm']:.0f} s of calm; {mode:o}")
    whole, bad = json.loads(path.read_text()), []
    for wrong in (b"", b"{", b"[1]", b"\xff\xfe\0", json.dumps({**whole, "calm": "much"}).encode(), json.dumps({**whole, "calm": 1e300}).encode(), json.dumps({**whole, "color": [9, 9, 9]}).encode(),
                  json.dumps({**whole, "likes": [[1, 2], "x", [1, 2, 3, None]]}).encode(), json.dumps({**whole, "born": -5, "second": 1e9}).encode(), json.dumps({**whole, "likes": {"a": 1}, "color": "red"}).encode()):
        path.write_bytes(wrong)
        try:
            player, show = shown()
            player.frames(.1, 0., pointer=lambda: None, screen=lambda: None)
            show._keep(1.)
        except Exception as error:
            bad.append(repr(error))
    check("memory", not bad, f"damaged in ten ways: {bad or 'no error'}")
    kept.keep_being(life)
    player, show = shown()
    kept.forget()
    for i in range(1300):
        player.frames(i * .5, 0., pointer=lambda: None, screen=lambda: None)
    after = kept.being()
    left = [p.name for p in secrets.folder().iterdir() if "being" in p.name]
    check("memory", after["frights"] < 3 and after["born"] == kept.today() and left in ([], [kept.BEING]), f"forgotten while it played: born {after['born'] - kept.today()} days ago, files {left}")
    kept.on = False
    kept.forget()


def minute(seconds=60., layers=({"pattern": "being"},), wild=True):
    """The frames of a minute with hammering and bangs."""
    from v4.engine import native
    player, engine = place.playing(*layers)
    dice, found = np.random.default_rng(2), []
    hands_ = {rate: typist(rate, dice) for rate in (15., 3., 0.)}
    for i in range(round(seconds * 60)):
        now = i / 60
        rate = 15. if wild and now % 12 < 2 else 3. if now % 12 < 6 else 0.
        for name in hands_[rate](now):
            player.touch(tuple(place.key(STAGE, name)))
        if wild:
            engine.music(native.Music(level=.95 if 9 < now % 13 < 9.3 else .02))
        found.append(player.frames(now, 0., pointer=lambda now=now: (.5 + .4 * math.sin(now / 3), .5), screen=lambda: picture(True)))
    return found


def areas():
    frames = minute(seconds=60)
    worst = {}
    for device in (place.DESK, place.RING):
        spots, borders, off, most, tops = STAGE.spots[[i for i, id in enumerate(STAGE.ids) if id == device.id]], [], [], 0, []
        for frame in frames[::6]:
            sent = np.frombuffer(frame[device.id], np.uint8).reshape(-1, 3)
            shown = np.array(banlanx.fitted([tuple(int(v) for v in c) for c in sent], place_most, borders))
            most = max(most, 1 + int((np.diff(shown, axis=0) != 0).any(axis=1).sum()))
            light = lambda c: pictures.linear(c / 255.)  # noqa: E731
            a, b = place.wall(light(sent), spots), place.wall(light(shown), spots)
            tops.append(a.max())
            off.append(np.abs(a - b).max())
        lit = np.array(tops) > .02
        worst[device.id] = most, float(np.mean(np.array(off)[lit] / np.array(tops)[lit]))
    check("areas", all(most <= 13 and share < .06 for most, share in worst.values()), str({k: (m, f"{s:.1%}") for k, (m, s) in worst.items()}))


place_most = 13


def flash():
    import engine_check
    frames = [np.concatenate([np.frombuffer(f[d.id], np.uint8).reshape(-1, 3) for d in place.DEVICES]) for f in minute()]
    most = max(max(engine_check.flashes(np.array(frames)[:, some], 60)) for some in (slice(None), slice(-189, -102), slice(-102, None)))
    check("flash", most <= 3, f"at most {most} flashes in a second")


def rests():
    player, engine = place.playing({"pattern": "being"})
    wanted, now = 0, 0.
    for i in range(600 * 20):
        now = i / 20
        player.frames(now, 0., pointer=lambda: (.5, .5), screen=lambda: picture(now % 50 < 25))
        wanted += player.looking
    player.arrange(place.data({"pattern": "sync"}), place.DEVICES, place.LEADS)
    player.frames(now + 1, 0.)
    check("rests", not player.engines["desk"]._made and not player.looking and wanted / 12000 < .1, f"asks for the screen {wanted / 12000:.2%} of the time; with another profile {len(player.engines['desk']._made)} of it")


def any_():
    from dataclasses import replace

    from v4.engine import native
    mouse = replace(place.MAT, id="t:mouse", kind="mouse", width=60., height=110.)
    for name, devices in (("mouse", [mouse]), ("keyboard", [place.KEYS]), ("strip", [place.DESK]), ("two keyboards", [place.KEYS, replace(place.KEYS, id="t:second")]), ("mousepad", [place.MAT]),
                          ("one light on a strip", [replace(place.DESK, id="t:short", columns=1, leds=place.DESK.leds[:1])])):
        engine, lit, wrong = native.Engine(devices), 0., ""
        try:
            for i in range(900):
                if i % 7 == 0 and devices[0].kind == "keyboard":
                    engine.touch(*place.key(STAGE, "J")[:2], i / 30)
                engine.hands(0., i / 30)
                frame = engine.render({"pattern": "being"}, i / 30)
                lit = max(lit, max(max(colors) for colors in frame.values()))
        except Exception as error:
            wrong = repr(error)
        check("any", not wrong and lit > 40, f"{name}: the brightest {lit} {wrong}")
    player = place.playing({"pattern": "being"})[0]
    player.arrange(place.data({"pattern": "being"}), place.DEVICES, place.LEADS, net="desk")
    show, inside, begun = None, 0, time.process_time()
    for i in range(300):
        frame = player.frames(i / 30, 0., pointer=lambda: None, screen=lambda: None)
        show = next(iter(player.engines["desk"]._made.values()))[1]
        inside += show.being.lamp < len(STAGE.ids) or "/net" not in show.stage.ids[show.being.lamp]
    check("any", inside == 300 and "/net" in frame and (time.process_time() - begun) / 300 < .02, f"with a mesh of {len(frame['/net']) // 3} nodes: {(time.process_time() - begun) / 300 * 1e3:.1f} ms a picture")


def white():
    frames = minute(30., ({"pattern": "being", "colors": [0xFFFFFF] * 3},), wild=False)
    lit = np.concatenate([np.frombuffer(f[d.id], np.uint8).reshape(-1, 3) for f in frames[::10] for d in (place.DESK, place.RING)])
    count, far = chair.off_white(lit / 255.)
    check("white", count > 50 and far < .005, f"{far:.4f} off, {count} lights in {len(frames) // 10} pictures")


def time_():
    for company, most in ((1, 1.5), (2, 3.)):
        player, engine = place.playing({"pattern": "being", "company": company})
        player.frames(0., 0., pointer=lambda: None, screen=lambda: None)
        show = next(iter(engine._made.values()))[1]
        spent = []
        for i in range(1, 1500):
            begun = time.process_time_ns()
            show.colors(i / 60, False)
            spent.append(time.process_time_ns() - begun)
        check("time", np.mean(spent) / 1e6 < most, f"{len(show._all())}: {np.mean(spent) / 1e6:.2f} ms")


PARTS = {f.__name__.rstrip("_"): f for f in (leap, dark, walk, hide, beside, bang, pointer, drink, sleep, alive, grows, memory, areas, flash, rests, any_, white, time_)}
if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        PARTS[name]()
    print("FAILED: " + ", ".join(dict.fromkeys(failed)) if failed else "all passed")
    sys.exit(bool(failed))
