#!/usr/bin/env python3
"""Check that all lights follow a mouse that runs a rainbow of its own (core/calibration.py, engine/player.py, service/loop.py): with a
made-up mouse whose clock is off by an unknown amount and drifts, a made-up person who taps and corrects by eye, and simulated lights.
No device is touched, and no file of the user.

    python3 tests/following_check.py          about 50 seconds

Pass criteria, written before the first run. The known answer is the made-up mouse: its round is 3.693 s, off by up to 2 %, and changes evenly by
up to 0.02 % within the hour; green comes at 0.337 and blue at 0.547 of it. The person taps 10, 5, 5, 3, 6 and 6 times like the owner on 24 December
2026: scatter 0.15 s, and before each color a new habit of being early or late, 0.15 s. By eye he is off by 0.06 s (one standard deviation, all three).
 honest    400 people: the error stated for the round and for the moment of red, each divided into the true one, spreads between 0.8 and 1.25
 hour      200 people for an hour without a correction: at the time that the program says, at most 1/10 of a round apart in 90 of 100.
           What it is after the hour is only told: it is why the correction exists
 eye       the same with a person who looks every 2 minutes and corrects when he sees 1/20 of a round: from the third correction on at most
           1/10 of a round apart for 95 % of the time, for 90 of 100 people; no more corrections in the second half hour than in the
           first (median); and in 99 of 100 the round found is right within 5 times its stated error
 restart   the start of the round is lost, the round is not: one correction, and they are at most 0.18 s (three errors) apart in 98 of 100, and
           5 minutes later at most 1/10 of a round in 95 of 100
 course    when the mouse is red, green and blue, every light is within 12 of 255 of pure red, green and blue, also with the palette the other way
           round; a light that is 0.2 s late gets it 0.2 s before; halfway between red and green it is yellow
 smooth    at 60 frames a second, following makes no larger jump in a frame than the same look makes by itself, without following, at the speed
           of the mouse's fastest part: at the start, at a step of 0.4 s, at the end. The first limit, 30 of 255, was a wrong guess: 71 was
           measured, but the look by itself makes 48 at its usual 11 s, as colors are mixed in equal steps of lightness. Arman approved this
           change on 24 December 2026
 start     the app's own start of the rainbow, with the real driver of the mouse and a pretended root program: after "start" one write, the
           others keep to the round measured before, as if it was red at that moment, and "assumed" is said in the frame and on the page.
           The pretended mouse in truth began 0.3 s later: the lights are 0.05 to 0.11 of a round apart, and one correction makes it at most
           0.05 and no longer assumed. The app started anew: the same without a write. Plugged in again, asleep in between, or another effect
           on the mouse: nothing follows, and nothing says so. Never measured: the lights go their own pace also after a start
 service   the real service with simulated lights: it follows within 1/20 of a round, says so in its frames, and takes "earlier" at once;
           one correction puts right a mouse that was plugged in again; it goes its own pace of 11 s after a write to the mouse, with following
           switched off, and with a look that is no rainbow; the mouse is never written to
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

TMP = Path(tempfile.mkdtemp(prefix="v4follow-"))
os.environ.update(XDG_RUNTIME_DIR=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), XDG_CACHE_HOME=str(TMP / "cache"), QT_QPA_PLATFORM="offscreen",
                  LOCALAPPDATA=str(TMP / "config"))  # LOCALAPPDATA: the user's own files on Windows
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from v4.core import calibration as cal, scene, settings  # noqa: E402
from v4.engine import native  # noqa: E402
from v4.engine.leader import Leader  # noqa: E402

chance, bad = np.random.default_rng(1224), []
PLAN = ("red", 10), ("green", 5), ("blue", 5), ("red", 3), ("red", 6), ("red", 6)
GAPS = 1, 1, 1, 1, 45, 150  # seconds before each, as the owner had them
PLACES = {"red": 0, "green": .337, "blue": .547}
ROUND, ERROR = 3.693, .06
RAINBOW = [0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF]


def check(name, ok, detail=""):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


class Made:
    """The made-up mouse. turns(t) is how many rounds have gone by; at(n) the time of round n."""
    def __init__(self):
        self.round, self.slope, self.start = ROUND * chance.uniform(.98, 1.02), chance.uniform(-2e-4, 2e-4) / 3600, 1000 + chance.uniform(0, 4)

    def turns(self, t):
        t = t - self.start
        return (t - self.slope * t * t / 2) / self.round

    def at(self, n):
        t = n * self.round
        return self.start + t + self.slope * t * t / 2

    def tapped(self):
        groups, now = [], self.start
        for (color, count), gap in zip(PLAN, GAPS):
            habit, first = chance.normal(0, .15), np.ceil(self.turns(now + gap) - PLACES[color])
            times = [float(self.at(n + PLACES[color]) + habit + chance.normal(0, .15)) for n in first + np.arange(count)]
            now = times[-1]
            groups.append([color, times])
        return groups

    def apart(self, fit, t):
        """Rounds between what the lights show and the mouse, -.5 to .5."""
        return ((t - fit.red) / fit.round - self.turns(t) + .5) % 1 - .5


def people():
    errors, moments = [], []
    for _ in range(400):
        mouse = Made()
        mouse.slope = 0.
        fit = cal.Fit([mouse.tapped()])
        errors.append((fit.round - mouse.round) / fit._error(round=1))
        moments.append(((fit.red - mouse.start + mouse.round / 2) % mouse.round - mouse.round / 2) / fit.error(fit.red))
    check("honest", all(.8 <= np.std(found) <= 1.25 for found in (errors, moments)), f"round {np.std(errors):.2f}, red {np.std(moments):.2f}")

    alone, ends, shares, halves, right, said, few, since = [], [], [], [], 0, [], 0, []
    for _ in range(200):
        mouse = Made()
        groups = mouse.tapped()
        fit = cal.Fit([groups])
        begin = groups[-1][1][-1]
        said.append((fit.lasts(cal.SEEN), 1000 * fit._error(round=1)))
        alone.append(abs(mouse.apart(fit, begin + said[-1][0])))
        ends.append(abs(mouse.apart(fit, begin + 3600)))
        corrected, times = [], []
        for t in np.arange(begin + 5, begin + 3605, 5):
            if len(corrected) >= 3:
                times.append(abs(mouse.apart(fit, t)))
            if round(t - begin) % 120 == 5 and abs(mouse.apart(fit, t) * mouse.round + chance.normal(0, ERROR)) > cal.SEEN * mouse.round:
                red = t + fit.round * -((mouse.turns(t) + .5) % 1 - .5) + chance.normal(0, ERROR)
                groups.append(["eye", [float(red)]])
                fit = cal.Fit([groups])
                corrected.append(t - begin)
        shares.append(np.mean(np.array(times or [0]) <= .1))
        few += len(corrected) < 3
        if corrected:
            since.append(np.mean([abs(mouse.apart(cal.Fit([[g for g in groups if g[0] != "eye" or g[1][0] <= t]]), t)) <= .1 for t in np.arange(begin + corrected[0] + 5, begin + 3600, 60)]))
        halves.append((sum(t < 1800 for t in corrected), sum(t >= 1800 for t in corrected)))
        right += abs(fit.round - mouse.round * (1 + mouse.slope * 3600)) <= 5 * np.hypot(fit._error(round=1), 0)
    check("hour", np.mean(np.array(alone) <= .1) >= .9, f"{np.mean(np.array(alone) <= .1):.0%} within 1/10 at the time said, which is {np.median([s[0] for s in said]) / 60:.1f} minutes "
          f"(usually); round known to {np.median([s[1] for s in said]):.1f} ms; after an hour {np.median(ends):.2f} of a round apart (0.25 is chance)")
    many = np.median(halves, axis=0)
    check("eye", np.mean(np.array(shares) >= .95) >= .9 and many[1] <= many[0] and right >= 198,
          f"{np.mean(np.array(shares) >= .95):.0%} of the people are within 1/10 for 95 % of the time; corrections {many[0]:.0f}, then {many[1]:.0f}; round right for {right} of 200. "
          f"{few} needed fewer than 3; from the first correction on, all together {np.mean(since):.1%} of the time within 1/10")

    now, later = [], []
    for _ in range(200):
        mouse = Made()
        groups = mouse.tapped() + [["eye", [float(mouse.at(400 + 80 * i) + chance.normal(0, ERROR))]] for i in range(2)]
        mouse.start += 5000 + chance.uniform(0, 4)
        t = mouse.start + 60
        fit = cal.Fit([groups, [["eye", [float(mouse.at(np.round(mouse.turns(t))) + chance.normal(0, ERROR))]]]])
        now.append(abs(mouse.apart(fit, t)) * mouse.round)
        later.append(abs(mouse.apart(fit, t + 300)))
    check("restart", np.mean(np.array(now) <= 3 * ERROR) >= .98 and np.mean(np.array(later) <= .1) >= .95,
          f"{np.mean(np.array(now) <= 3 * ERROR):.0%} within 0.18 s at once, {np.mean(np.array(later) <= .1):.0%} within 1/10 after 5 minutes")


def color(frame):
    return np.array(list(frame[:3]), float)


def drawing():
    keyboard, pad = scene.BLACKWIDOW_V4, scene.GOLIATHUS
    engine, far, yellow = native.Engine([keyboard, pad], early={pad.id: .2}), 0., []
    leader = Leader()
    leader.set(100., ROUND, 99., PLACES["green"], PLACES["blue"])
    look = {"pattern": "sync", "seconds": 11, "colors": RAINBOW}
    key = keyboard.leds[0].row * keyboard.columns + keyboard.leds[0].column
    for look in (look, {**look, "colors": RAINBOW[::-1], "reverse": 1}):
        engine.render(look, 100., leader=leader)
        engine.render(look, 100.5, leader=leader)
        engine.render(look, 101., leader=leader)
        for number in range(3, 9):
            for name, place in PLACES.items():
                moment = 99. + (number + place) * ROUND
                true = np.array([255. * (name == part) for part in PLACES])
                early = engine.render(look, moment - .2, leader=leader)[pad.id]
                far = max(far, abs(color(early) - true).max(), abs(color(engine.render(look, moment, leader=leader)[keyboard.id][3 * key:]) - true).max())
                if name == "red":
                    yellow.append(color(engine.render(look, moment + PLACES["green"] / 2 * ROUND, leader=leader)[keyboard.id][3 * key:]))
    check("course", far <= 12 and all(abs(y - [255, 255, 0]).max() <= 12 for y in yellow), f"at most {far:.0f} off; between red and green {yellow[0]}")

    engine, leader, most, before, usual = native.Engine([keyboard]), None, 0., None, 0.
    for i in range(1200):
        now = 200 + i / 60
        if i == 300:
            leader = Leader()
            leader.set(now, ROUND, 199.3, PLACES["green"], PLACES["blue"])
        if i in (600, 700):
            leader.set(now, ROUND, 199.3 + (.4 if i == 600 else 0), PLACES["green"], PLACES["blue"])
        if leader:
            leader.tick(now)
        here = color(engine.render({"pattern": "sync", "colors": RAINBOW, "seconds": 11}, now, leader=leader if i < 1000 else None)[keyboard.id][3 * key:])
        if before is not None:
            step = abs(here - before).max()
            most, usual = max(most, step), max(usual, step if 400 < i < 590 else 0)
        before = here
    green, blue = PLACES["green"], PLACES["blue"]
    fastest = 3 * ROUND * min(green, blue - green, 1 - blue)  # the seconds of a round that goes all the way as the fastest third of the mouse's
    engine = native.Engine([keyboard])
    own = [color(engine.render({"pattern": "sync", "colors": RAINBOW, "seconds": fastest}, 200 + i / 60)[keyboard.id][3 * key:]) for i in range(1200)]
    limit = max(abs(b - a).max() for a, b in zip(own, own[1:]))
    check("smooth", most <= limit and usual > 0, f"at most {most:.0f} of 255 in a frame, {usual:.0f} while it just follows; by itself at a round of {fastest:.2f} s it makes {limit:.0f}")


class Stage:
    """The real service with a simulated keyboard and what `find` gives as the mouse."""
    def __init__(self, find):
        from v4.devices import hub
        from v4.devices.base import Light
        from v4.service import loop
        settings.FOLDER = TMP / "app"
        settings.FOLDER.mkdir(exist_ok=True)
        loop.Store.__init__.__defaults__ = (settings.FOLDER,)

        class Keyboard(Light):
            feed = "maker"
            device, frames = scene.BLACKWIDOW_V4, []

            def draw(self, frame):
                self.frames.append((time.monotonic(), frame))

            def release(self):
                pass
        self.keyboard = Keyboard()
        self.keyboard.frames = []
        hub._load = lambda: {"mouse": find, "beside": lambda known, options: [] if self.keyboard.device.id in known else [self.keyboard]}
        loop.Player.listen = lambda self, wanted: None
        loop.inputs.idle_reader = lambda: lambda: 0.
        loop.focus.watch = lambda: (lambda: "", None)
        self.service, self.published, self.leader = loop.Service(), [], Leader()
        publish = self.service.live.publish
        self.service.live.publish = lambda frame: (self.published.append(frame), publish(frame))
        self.service.live.watched = lambda: True  # as while a window is open: else it is told once a second

    def run(self, seconds, session=None):
        end, told = time.monotonic() + seconds, 0.
        while time.monotonic() < end:
            if session and time.monotonic() - told > 1:
                told = time.monotonic()
                session.keep()
            time.sleep(max(.001, min(self.service.step(), .02)))

    def apart(self, red):
        """Rounds that the keyboard is off a mouse that was red then: by which moment of the last second fits its colors best."""
        self.leader.set(0., ROUND, red, PLACES["green"], PLACES["blue"])
        led = scene.BLACKWIDOW_V4.leds[0]
        key = 3 * (led.row * scene.BLACKWIDOW_V4.columns + led.column)
        frames = [(at, color(frame[key:])) for at, frame in self.keyboard.frames if at > time.monotonic() - 1.2]
        offsets = np.arange(-.5, .5, .005)

        def shown(at):
            hue = self.leader.turn(tuple(RAINBOW), at) * 6
            return np.array([255 * min(1, max(0, abs((hue - shift + 3) % 6 - 3) * sign + add)) for shift, sign, add in ((0, -1, 2), (2, -1, 2), (4, -1, 2))])
        return float(offsets[np.argmin([sum(abs(shown(at + offset * ROUND) - c).sum() for at, c in frames) for offset in offsets])])

    def pace(self):
        """Whether it goes its own way."""
        return self.published[-1]["follows"] is None


def tapped(start, scatter=.05):
    return [[name, [float(start + (n + place) * ROUND + chance.normal(0, scatter)) for n in range(first, first + 6)]] for name, place, first in (("red", 0, 0), ("green", .337, 6), ("blue", .547, 11))]


def serving():
    from v4.devices import shapes
    from v4.devices.base import Light

    class Mouse(Light):
        feed = "maker"
        one_color, effect = True, "neon"

        def __init__(self, device):
            self.device, self.frames = device, []
            self.clock = {"effect": "0301ff", "since": time.monotonic() - 100, "number": "13"}

        def draw(self, frame):
            self.frames.append((time.monotonic(), frame))

        def release(self):
            pass
    mouse = Mouse(shapes.matrix("04d9:a31c", "Mouse", "mouse", 1, 1))
    stage = Stage(lambda known, options: [] if mouse.device.id in known else [mouse])
    service, published, run, apart, pace = stage.service, stage.published, stage.run, stage.apart, stage.pace
    start = time.monotonic() - 60.  # when the made-up mouse was red

    try:
        run(1.5)
        lights = service.hub.lights()
        before = pace()
        id, began = mouse.device.id, cal.clock(mouse.clock)
        fit = cal.learn(id, began, tapped(start), [])
        run(2.5)
        follows, off = published[-1]["follows"], apart(start)

        session = cal.start(f"eye/{id}", lights)
        run(.2, session)
        session.answer(400)
        run(2, session)
        early = apart(start)
        session.answer(-400)
        session.answer(50)
        session.answer(-50)
        run(2, session)
        session.finish()
        run(1.5)
        back, state = apart(start), {i["id"]: i for i in cal.listed(service.hub.lights())}[f"eye/{id}"]["state"]

        mouse.clock = {**mouse.clock, "since": time.monotonic(), "number": "14"}
        start = time.monotonic() - 1.3
        run(.5)
        lost, lights = pace(), service.hub.lights()
        reason = {i["id"]: i for i in cal.listed(lights)}[f"eye/{id}"]
        session = cal.start(f"eye/{id}", lights)
        run(1.6, session)
        while abs(apart(start)) > .02 and abs(session.moved) < 4000:
            session.answer(round(-1000 * ROUND * apart(start)))
            run(1.8, session)
        session.finish()
        run(1.5)
        again, entry = apart(start), cal.load()[id]
        check("service", before and follows and follows["name"] == "Mouse" and abs(follows["seconds"] - ROUND) < .02 and abs(off) <= .05 and .06 <= early - off <= .16 and abs(back) <= .05
              and state == "good" and lost and reason["state"] == "invalid" and "unplugged" in reason["reason"] and abs(again) <= .05 and abs(entry["constants"]["round"]["value"] - fit.round) < .02,
              f"{follows}; apart {off:+.3f}, with 400 ms earlier {early:+.3f}, back {back:+.3f}; {reason['reason'][:18]!r}, then {again:+.3f} after {session.moved} ms")

        still = {frame for _, frame in mouse.frames}
        states = {}
        cal.lead(id, False)
        run(.4)
        states["switched off"] = pace()
        cal.lead(id, True)
        run(.4)
        states["on again"] = not pace()
        cal.disturb(id)
        run(.4)
        states["written to"] = pace()
        cal.change(id, lambda now: now.update(entry))
        run(.4)
        states["as before"] = not pace()
        look = service.store.data["looks"][0]
        keep = json.loads(json.dumps(service.data))
        for item in service.data["looks"]:
            item["layers"] = [{"pattern": "sync", "colors": [0xFF0000, 0x0000FF], "seconds": 11}]
        service.arrange(service.devices)
        run(.4)
        states["no rainbow"] = pace()
        service.data.update(keep)
        check("own pace", all(states.values()) and len(still) == 1, f"{states}; the mouse was sent {len(still)} color, look {look['name']}")
    finally:
        service.release()


def starting():
    from v4.devices.backends import msi_mouse
    from v4.system import setup
    late, state = .3, {"color": "006cb3", "effect": "08ff00", "writes": 0, "red": None}

    def ask(*arguments):
        if arguments[0] == "set":
            state.update(color=arguments[1], effect=arguments[2], writes=state["writes"] + 1, red=time.monotonic() + late)
        return 0, {"color": state["color"], "effect": state["effect"], "release": "3.06", "left": 5, "wait": 0}
    usb = TMP / "usb"
    folder = usb / "1-8"
    (folder / "power").mkdir(parents=True)

    def plug(number, seconds=50.):
        """`seconds` ago; the kernel counts on, so this is written again before each start of the app."""
        state["power"] = time.monotonic() - seconds
        for name, text in (("idVendor", "04d9"), ("idProduct", "a31c"), ("devnum", number), ("power/connected_duration", f"{1000 * seconds:.0f}")):
            (folder / name).write_text(text)
    plug("21")
    msi_mouse.ask, setup.USB, setup.done = ask, usb, lambda job: True
    id, item = setup.MOUSE_ID, lambda: {i["id"]: i for i in cal.listed(stage.service.hub.lights())}.get(f"eye/{setup.MOUSE_ID}", {})
    cal.reset(f"round/{id}")
    stage = Stage(msi_mouse.find)
    try:
        def there():
            for _ in range(80):
                stage.run(.1)
                if id in stage.service.hub.lights():
                    return
        there()
        stage.run(1)
        waiting = state["writes"], stage.service.hub.lights()[id]["state"]
        cal.rouse(id)
        stage.run(1.5)
        unknown = state["writes"], state["effect"], stage.pace()
        state.update(effect="08ff00")
        cal.learn(id, {"effect": "0301ff", "since": 1., "number": "3", "disturbed": True}, tapped(100., 0), [])  # without errors of the hand, which move blue by .026 of a round: only the start is meant here
        stage.service.release()
        stage.service.connected = None
        plug("21", time.monotonic() - state["power"])
        there()
        stage.run(1)
        before = state["writes"], stage.pace(), item()
        cal.rouse(id)
        stage.run(2.5)
        assumed = state["writes"], (stage.published[-1]["follows"] or {}).get("assumed"), item().get("state"), item().get("reason", "")[:27], stage.apart(state["red"])

        stage.service.release()  # the app is started anew
        plug("21", time.monotonic() - state["power"])
        stage = Stage(msi_mouse.find)
        there()
        stage.run(2.5)
        anew = state["writes"], (stage.published[-1]["follows"] or {}).get("assumed"), stage.apart(state["red"])
        session = cal.start(f"eye/{id}", stage.service.hub.lights())
        session.answer(-300)
        stage.run(2, session)
        session.finish()
        stage.run(1.5)
        seen = state["writes"], stage.published[-1]["follows"]["assumed"], item()["state"], stage.apart(state["red"])

        ends = {}
        real = time.clock_gettime
        time.clock_gettime = lambda which: real(which) + 60 * (which == time.CLOCK_BOOTTIME)
        stage.run(.4)
        ends["asleep"] = stage.pace(), item()["state"]
        time.clock_gettime = real
        stage.run(.4)
        ends["back"] = not stage.pace(), "invalid"
        effect = state["effect"]
        stage.service.hub.ask(id, lambda light: light.write(("00ff00", "08ff00")))
        stage.run(.6)
        ends["steady"] = stage.pace(), "invalid" if not item() else item()["state"]
        state.update(effect=effect, writes=2)
        stage.service.release()
        plug("22", 3.)
        there()
        stage.run(1)
        ends["plugged in again"] = stage.pace(), item()["state"]
        check("start", waiting[0] == 0 and waiting[1].startswith("Follows in ") and unknown == (1, "0301ff", True) and before == (1, True, {}) and assumed[:3] == (2, True, "due")
              and all(.05 <= abs(found) <= .11 for found in (assumed[4], anew[2])) and anew[:2] == (2, True) and seen[:3] == (2, False, "good") and abs(seen[3]) <= .05
              and all(end == (True, "invalid") for end in ends.values()),
              f"waiting {waiting}, never measured {unknown}, assumed {assumed}, started anew {anew}, corrected {seen}, {ends}")
    finally:
        stage.service.release()


try:
    for part in (people, drawing, serving, starting):
        if part is starting and sys.platform == "win32":
            print("SKIP  start: it pretends to be the root program that starts the rainbow on Linux")
            continue
        part()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Following check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
sys.exit(bool(bad))
