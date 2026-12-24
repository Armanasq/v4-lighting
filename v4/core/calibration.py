"""What was measured on the user's own devices, and how to measure it again: plain data for the window and the service.

THE FILE, calibration.json, private and outside of the app's folder as core/secrets.py says, one entry for each constant that the engine uses:

    {"version": 1, "devices": {"04d9:a31c": {"constants": {
        "round": {"value": 9.842, "unit": "s", "error": 0.004, "how": "23 taps", "when": 1798120000.0, "holds": {"effect": "0301"}}}}}}

`error` is one standard deviation, or None. `when` is time.time(). `holds` says under which conditions the value is right.

    round      seconds that a light takes for one round of a rainbow of its own            the service follows it (not yet)
    phase      when it was red, on time.monotonic(). Holds until it is unplugged, its effect is set anew, or the computer restarts or sleeps
    green, blue  where in the round these come, 0 to 1 from red
    delay      ms that a light is later than its driver says; the engine sends it that much earlier
    candela    how bright the light is straight ahead, all white. The room uses it as data["rooms"][...]["lumens"], see apply()

FOR THE WINDOW. `lights` is frame["lights"] of ipc.Live, as the service publishes it. Call everything on the window's own thread; nothing
here waits, touches a device, or writes to one.

    listed(lights)            [Item], what can be calibrated now, in the order to show
    start(id, lights)         a Session, or ValueError with a text for the user
    reset(id)                 forgets what was measured. undone by restore(what it returned)

An Item is a dict:
    id        "round/04d9:a31c", for start() and reset(). The part before / is round, delay, candela or strip
    kind      "taps", "slider", "numbers", or "link": measured elsewhere, `to` says where; it has no start() and no reset()
    device    its id;  title, does: texts, what it is and what the user does
    minutes   about how long;  writes: to the permanent memory of a device, 0 for all that there are now
    state     "never", "good", "due" (still used, but no longer exact) or "invalid" (no longer used). A link has ""
    reason    why it is due or invalid, or what the user must do first, else ""
    until     time.time() until when it is good, or None if it does not run out
    result    [text], what was found, the most important first
    constants [{"name", "value", "unit", "error", "how", "when"}] for a table of details
    to        only for a link: "strip", the page of the desk where the strip `device` gets its length, start and end

A Session goes from step to step until `done`:
    step      {"kind": "tap", "color": "red", "ink": 0xFF3030, "have": 3, "of": 10, "number": 1, "count": 4, "text"}
              {"kind": "slider", "low": -300, "high": 500, "value": 0, "unit": "ms", "text"}
              {"kind": "numbers", "fields": [{"name", "label", "unit", "low", "high", "value"}], "text"}
    tap()             for "tap": NOW is the moment. Call it on the press, not the release, before anything else is drawn. It returns whether
                      the press was counted. What the page needs, as the user looks at the light and not at the page (his first try failed
                      for want of these): take the keyboard when it opens, count any key, flash large on each counted press and show
                      "3 of 10" large, and say so when the keys go to another program
    answer(value)     for "slider": each new position, shown on the lights at once; for "numbers": {name: number}, ValueError if one is missing
    finish()          for "slider": keep this position
    keep()            call it about once a second while the session is open. The lights go back to normal 3 s after the last call
    cancel()          ends it. For "tap" every color that was finished stays saved, so that closing the page early costs little
    done, good        whether it is over, and whether something was found and saved
    result            [text] once it is done, for "tap" after each color: what was found, or why it was not clear
    apply(data, devices)  if `edits` is true, then call this in an edit of looks.json, so that Undo works. `devices`: [scene.Device]. It gives the
                          room the brightness, if there is a room and the device is in it
"""
import copy
import json
import math
import statistics
import time
from pathlib import Path

import numpy as np

from . import ipc, room, secrets

NAME, VERSION = "calibration.json", 1
FIRST, AGAIN = (("red", 10), ("green", 5), ("blue", 5), ("red", 3)), (("red", 6),)
INKS = {"red": 0xFF3030, "green": 0x20D040, "blue": 0x5080FF}
SEEN = 1 / 20      # of a round: a difference that can be seen
LEAST = .03        # seconds: nobody taps better than this, whatever a few taps say
BOUNCE = .25       # seconds within which a second press is none
RUNS = 12          # as many times of tapping are kept
DELAY = -300, 500  # ms
REQUEST = "calibrate"  # to the service, see Session.keep()
RAINBOW = "It does not run its own rainbow now. Choose a profile in which all lights go through a rainbow together"
CONSTANTS = {"round": "s", "phase": "s", "green": "of a round", "blue": "of a round", "delay": "ms", "candela": "cd"}


class Unclear(ValueError):
    pass


# The file

def _number(value, low=-1e12, high=1e12):
    return type(value) in (int, float) and low <= value <= high


def _constant(name, raw):
    if name not in CONSTANTS or not isinstance(raw, dict) or not _number(raw.get("value")) or not _number(raw.get("when")):
        return None
    if name == "round" and raw["value"] <= 0 or name == "delay" and not DELAY[0] <= raw["value"] <= DELAY[1] or name == "candela" and not 0 < raw["value"] <= 20000:
        return None
    return {"value": raw["value"], "unit": CONSTANTS[name], "error": raw["error"] if _number(raw.get("error"), 0) else None, "how": str(raw.get("how", ""))[:200],
            "when": raw["when"], "holds": raw["holds"] if isinstance(raw.get("holds"), dict) else {}}


def _run(raw):
    """One time of tapping: {"clock", "groups": [[color, [time, ...]], ...]}, or None."""
    if isinstance(raw, dict) and isinstance(raw.get("clock"), dict) and isinstance(raw.get("groups"), list) and raw["groups"] and all(
            isinstance(g, list) and len(g) == 2 and g[0] in INKS and isinstance(g[1], list) and 1 <= len(g[1]) <= 100 and all(map(_number, g[1]))
            for g in raw["groups"]):
        return {"clock": raw["clock"], "groups": raw["groups"]}
    return None


def load():
    """{device id: {"constants", "runs"}}, without whatever is damaged. Never raises."""
    raw, found = secrets.read(NAME), {}
    raw = raw.get("devices") if raw.get("version") == VERSION else {}
    for id, entry in raw.items() if isinstance(raw, dict) else ():
        if isinstance(entry, dict):
            constants, runs = entry.get("constants"), entry.get("runs")
            good = {name: _constant(name, value) for name, value in constants.items()} if isinstance(constants, dict) else {}
            found[id] = {"constants": {name: value for name, value in good.items() if value},
                         "runs": list(filter(None, map(_run, runs)))[-RUNS:] if isinstance(runs, list) else []}
    return found


def change(id, edit):
    """Change what is known of one device, also when another process does so. Returns how it was before, for restore()."""
    with ipc.held("Calibration"):
        data = load()
        before = copy.deepcopy(data.get(id))
        entry = data.setdefault(id, {"constants": {}, "runs": []})
        edit(entry)
        if not entry["constants"] and not entry["runs"]:
            del data[id]
        _save(data)
    return id, before


def _save(data):
    secrets.write(NAME, {"version": VERSION, "devices": data})


def stamp():
    """Changes whenever the file does."""
    return secrets.stamp(NAME)


def restore(old):
    id, before = old
    with ipc.held("Calibration"):
        data = load()
        data.pop(id, None)
        _save({**data, **({id: before} if before else {})})


def disturb(id):
    """For a driver: it has just written to this light, so its round may have started anew."""
    def forget(entry):
        for clocks in [run["clock"] for run in entry["runs"][-1:]] + [c["holds"] for name, c in entry["constants"].items() if name == "phase"]:
            clocks["disturbed"] = True
    if id in load():
        change(id, forget)


def value(data, id, name):
    """A constant of load(), or None."""
    found = data.get(id, {}).get("constants", {}).get(name)
    return found and found["value"]


# The clock of a light that runs a rainbow of its own

def clock(told):
    """`told` is what the light says: {"effect", "since", "number"}, see base.Light.clock. With what else starts its round anew or stops our
    time: another start of the computer, and sleep."""
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        boot = ""
    slept = time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic() if hasattr(time, "CLOCK_BOOTTIME") else 0.
    return {**told, "boot": boot, "slept": slept}


def broken(then, now):
    """Why the phase from `then` says nothing about `now`, or ""."""
    if then.get("boot") != now["boot"]:
        return "The computer was restarted"
    if then.get("number") != now["number"] or not _number(then.get("since")) or abs(then["since"] - now["since"]) > 2:
        return "It was unplugged"
    if not _number(then.get("slept")) or abs(then["slept"] - now["slept"]) > 1:
        return "The computer was asleep"
    return "" if then.get("effect") == now["effect"] and not then.get("disturbed") else "Its effect was changed"


def speed(effect):
    """The part of an effect's code that the time of a round depends on: not its brightness."""
    return effect[:4]


class Fit:
    """What taps say about the round of a light. `runs`: [[(color, [seconds, ...]), ...], ...] in the order of time. Within a run nothing
    has disturbed the clock of the light. Every run and color has a place of its own, and all share one round: time = round * number + place.
    So a habit of pressing early or late moves a place and not the round."""
    def __init__(self, runs):
        self.rows, self.round, self.places, self.dropped = [], None, {}, 0  # rows: (place, number of the round, time)
        for i, groups in enumerate(runs):
            self.run = i, 0
            for color, times in groups:
                self._add(color, times)

    def _add(self, color, times):
        if self.round is None:
            gaps = np.diff(times)
            if len(gaps) < 3:
                raise Unclear("too few taps")
            gaps = [gap for gap in gaps if gap > .4 * statistics.median(gaps)]  # without double presses
            self.round = statistics.median(gap for gap in gaps if gap < 1.5 * min(gaps))  # and without missed rounds
        elif (self.run, color) in self.places and self.error(times[0], color) > self.round / 6:
            self.run = self.run[0], self.run[1] + 1  # nobody can say how many rounds have passed: only the round goes on
        key, start, last = (self.run, color), len(self.rows), times[0]
        number = round((times[0] - self.places.get(key, times[0])) / self.round)
        for at in times:
            steps = round((at - last) / self.round)  # from the press before, where the error of the round is smallest
            if at == times[0] or steps:
                number, last = number + steps, at
                self.rows.append((key, number, at))
        self.dropped += len(times) - (len(self.rows) - start)
        self._solve()
        far = [row for row in self.rows[start:] if abs(row[2] - self.places[key] - row[1] * self.round) > self.round / 6]
        if len(self.rows) - start - len(far) < .6 * len(times):
            raise Unclear("the taps do not fit an even round")
        if far:
            self.rows, self.dropped = [row for row in self.rows if row not in far], self.dropped + len(far)
            self._solve()

    def _solve(self):
        keys = list(dict.fromkeys(row[0] for row in self.rows))
        starts = {key: next(row[2] for row in self.rows if row[0] == key) for key in keys}  # so that no large numbers are subtracted
        matrix = np.array([[number, *(key == other for other in keys)] for key, number, _ in self.rows], float)
        times = np.array([at - starts[key] for key, _, at in self.rows])
        found = np.linalg.lstsq(matrix, times, rcond=None)[0]
        self.round, self.places = float(found[0]), {key: starts[key] + float(place) for key, place in zip(keys, found[1:])}
        spare = len(times) - len(found)
        self.scatter = max(LEAST, float(np.sqrt(((times - matrix @ found) ** 2).sum() / spare))) if spare > 1 else .1
        self.spread, self.order = np.linalg.pinv(matrix.T @ matrix) * self.scatter ** 2, keys

    def error(self, at, color="red"):
        """How far off the forecast for a color may be at this time, in seconds (one standard deviation)."""
        key, row = (self.run, color), np.zeros(len(self.spread))
        row[0], row[1 + self.order.index(key)] = (at - self.places[key]) / self.round, 1
        return float(np.sqrt(row @ self.spread @ row))

    @property
    def red(self):
        """When it was red, in the newest run."""
        return self.places[self.run, "red"]

    def lasts(self, share):
        """Seconds after the last tap until the error is this share of a round."""
        last, step = self.rows[-1][2], 0.
        for power in range(24, -1, -1):
            if self.error(last + step + 2 ** power) < share * self.round:
                step += 2 ** power
        return step

    def share(self, color):
        """Where in the round, from red, this color comes: 0 to 1. None if it was never tapped together with red."""
        run = next((run for run, other in reversed(self.order) if other == color and (run, "red") in self.places), None)
        return run and (self.places[run, color] - self.places[run, "red"]) / self.round % 1


def told(seconds):
    return f"{seconds:.0f} s" if seconds < 120 else f"{seconds / 60:.0f} minutes" if seconds < 7200 else f"{seconds / 3600:.0f} hours" if seconds < 172800 else f"{seconds / 86400:.0f} days"


# What can be calibrated

def _rounds(id, light, entry, now):
    """The Item for the rainbow that a light runs by itself."""
    known = entry["constants"]
    item = {"kind": "taps", "title": "The mouse's own rainbow" if light["kind"] == "mouse" else "Its own rainbow", "writes": 0,
            "does": "Press a button each time the light is at its reddest, then its greenest and its bluest", "minutes": 4}
    if not light.get("clock"):
        return {**item, "state": "invalid" if "round" in known else "never", "reason": RAINBOW}
    here, length, phase = clock(light["clock"]), known.get("round"), known.get("phase")
    if not length or length["holds"].get("effect") != speed(here["effect"]):
        return {**item, "state": "never"}
    item.update(does="Press a button 6 times when the light is at its reddest", minutes=1,
                result=[f"One round takes {length['value']:.3f} s" + (f", give or take {1000 * length['error']:.1f} ms" if length["error"] else "")])
    why = broken(phase["holds"], here) if phase else "It was not finished"
    if why:
        return {**item, "state": "invalid", "reason": f"{why}, so where in its round it is must be tapped again"}
    until = phase["when"] + phase["holds"].get("lasts", 0)
    if now > until:
        return {**item, "state": "due", "until": until, "reason": "By now it can be seen that the lights drift apart"}
    return {**item, "state": "good", "until": until}


def _delay(id, light, entry, now):
    known = entry["constants"].get("delay")
    return {"kind": "slider", "title": "In time with the others", "minutes": 1, "writes": 0, "state": "good" if known else "never",
            "does": "All lights go on and off together, slowly. Move the slider until this one does it at the same moment as the others",
            "result": [f"Sent {abs(known['value']):.0f} ms {'earlier' if known['value'] >= 0 else 'later'} than its driver would"] if known else []}


def _candela(id, light, entry, now):
    known = entry["constants"].get("candela")
    return {"kind": "numbers", "title": "How bright it is", "minutes": 2, "writes": 0, "state": "good" if known else "never",
            "does": "In a dark room, with this light all white, measure the lux in front of it with a light meter or a phone",
            "result": [bright(known["value"])] if known else []}


def bright(candela):
    return f"{candela:.2g} candela, which is {candela / .25:.2g} lux half a metre in front of it"


def listed(lights, now=None):
    data, now, found = load(), time.time() if now is None else now, []
    for id, light in lights.items():
        entry = data.get(id, {"constants": {}, "runs": []})
        if light.get("steady"):  # a light that every change wears out must not blink or turn white for this
            kinds = {"round": _rounds}
        elif light["kind"] == "strip":  # its brightness would need the light of one metre
            kinds = {"delay": _delay}
        else:
            kinds = {"delay": _delay, "candela": _candela}
        for kind, make in kinds.items():
            item = {"id": f"{kind}/{id}", "device": id, "reason": "", "until": None, "result": [], **make(id, light, entry, now)}
            names = ("round", "phase", "green", "blue") if kind == "round" else (kind,)
            item["constants"] = [{"name": name, **{key: entry["constants"][name][key] for key in ("value", "unit", "error", "how", "when")}}
                                 for name in names if name in entry["constants"] and name != "phase"]
            found.append(item)
        if light["kind"] == "strip":
            found.append({"id": f"strip/{id}", "kind": "link", "to": "strip", "device": id, "title": "Length, start and end", "minutes": 3, "writes": 0,
                          "does": "On the desk, say where the strip starts and ends", "state": "", "reason": "", "until": None, "result": [], "constants": []})
    return found


def reset(id):
    kind, _, device = id.partition("/")

    def forget(entry):
        for name in ("round", "phase", "green", "blue") if kind == "round" else (kind,):
            entry["constants"].pop(name, None)
        if kind == "round":
            entry["runs"] = []
    return change(device, forget)


def start(id, lights):
    kind, _, device = id.partition("/")
    light = lights.get(device)
    if not light or kind not in SESSIONS:
        raise ValueError("This light is not there any more")
    return SESSIONS[kind](device, light)


class Session:
    edits = False

    def __init__(self, device, light):
        self.device, self.light, self.done, self.good, self.result = device, light, False, False, []

    def keep(self):
        """Nothing to show on the lights."""

    def cancel(self):
        self.done = True

    def apply(self, data, devices):
        """Nothing in looks.json."""

    def _over(self, good, *lines):
        self.done, self.good, self.result = True, good, list(lines)


class Taps(Session):
    """`clock` is there for a check."""
    def __init__(self, device, light, clock=time.monotonic):
        super().__init__(device, light)
        if not light.get("clock"):
            raise ValueError(RAINBOW)
        self.time, self.began, self.last, self.groups = clock, globals()["clock"](light["clock"]), -1e9, []
        self.kept = []  # the finished ones that fit
        effect = speed(self.began["effect"])
        self.before = [run for run in load().get(device, {}).get("runs", []) if speed(str(run["clock"].get("effect"))) == effect]
        tapped = {color for run in self.before for color, _ in run["groups"]}
        self.plan = AGAIN + tuple(part for part in FIRST if part[0] not in tapped) if self.before else FIRST
        self.groups.append([self.plan[0][0], []])

    @property
    def step(self):
        color, count = self.plan[len(self.groups) - 1]
        return {"kind": "tap", "color": color, "ink": INKS[color], "have": len(self.groups[-1][1]), "of": count, "number": len(self.groups), "count": len(self.plan),
                "text": f"Look at the light. Press each time it is at its most {color}. Missed one? Just go on"}

    def tap(self, at=None):
        at = float(self.time() if at is None else at)
        if self.done or at - self.last < BOUNCE:
            return False
        self.last = at
        self.groups[-1][1].append(at)
        if len(self.groups[-1][1]) == self.plan[len(self.groups) - 1][1]:
            self._keep()
            if len(self.groups) == len(self.plan):
                self.done = True
            else:
                self.groups.append([self.plan[len(self.groups)][0], []])
        return True

    def _keep(self):
        """After every color, so that closing the page early loses no more than the last one."""
        runs = copy.deepcopy(self.before)
        if runs and not broken(runs[-1]["clock"], self.began):
            runs[-1]["groups"] += self.kept + self.groups[-1:]
        else:
            runs.append({"clock": self.began, "groups": self.kept + self.groups[-1:]})
        runs = runs[-RUNS:]
        try:
            self.fit = fit = Fit([run["groups"] for run in runs])
        except Unclear as error:
            self.result = [f"Not clear: {error}. The taps at {self.groups[-1][0]} were not kept", *self.result]
            return
        self.kept.append(self.groups[-1])
        good, now, error = fit.lasts(SEEN), time.time(), float(fit.spread[0, 0] ** .5)
        same = {"when": now, "how": f"{len(fit.rows)} taps"}
        found = {"round": {"value": fit.round, "error": error, "holds": {"effect": speed(self.began["effect"])}, **same},
                 "phase": {"value": fit.red, "error": fit.error(fit.red), "holds": {**self.began, "lasts": good}, **same}}
        shares = {color: fit.share(color) for color in ("green", "blue")}
        found.update({color: {"value": share, "error": fit.scatter / 2 / fit.round, "holds": found["round"]["holds"], **same}
                      for color, share in shares.items() if share is not None})

        def keep(entry):
            entry["runs"] = runs
            entry["constants"].update({name: _constant(name, value) for name, value in found.items()})
        change(self.device, keep)
        order = "" if None in shares.values() else "red, green, blue" if shares["green"] < shares["blue"] else "red, blue, green"
        self.good, self.result = True, [
            f"One round takes {fit.round:.3f} s, give or take {1000 * error:.1f} ms",
            *([f"Its colors come in the order {order}: green after {shares['green']:.2f} of a round, blue after {shares['blue']:.2f}"] if order else []),
            f"The lights stay together for about {told(good)}. Tap again then, 6 times, and it holds much longer",
            f"{len(fit.rows)} taps used, {fit.dropped} left out. They scatter by {1000 * fit.scatter:.0f} ms"]


class Slider(Session):
    def __init__(self, device, light):
        super().__init__(device, light)
        self.value = value(load(), device, "delay") or 0
        self.keep()

    @property
    def step(self):
        return {"kind": "slider", "low": DELAY[0], "high": DELAY[1], "value": self.value, "unit": "ms",
                "text": "Later than the others? Move it to the right. Earlier? To the left"}

    def answer(self, number):
        if not _number(number, *DELAY):
            raise ValueError(f"From {DELAY[0]} to {DELAY[1]} ms")
        self.value = round(number)
        self.keep()

    def keep(self):
        if not self.done:
            ipc.leave(REQUEST, json.dumps({"device": self.device, "delay": self.value}))

    def finish(self):
        new = {"value": self.value, "error": None, "how": "by eye, next to the other lights", "when": time.time()}
        change(self.device, lambda entry: entry["constants"].update(delay=_constant("delay", new)))
        self._over(True, f"Sent {abs(self.value)} ms {'earlier' if self.value >= 0 else 'later'} than its driver would")


class Numbers(Session):
    edits = True

    @property
    def step(self):
        return {"kind": "numbers", "text": "Make this light all white at full brightness and the room dark. Hold the meter straight in front of its middle, facing it",
                "fields": [{"name": "lux", "label": "The meter shows", "unit": "lux", "low": .01, "high": 100000, "value": None},
                           {"name": "cm", "label": "Distance from the light", "unit": "cm", "low": 20, "high": 300, "value": 50},
                           {"name": "dark", "label": "With this light off it shows", "unit": "lux", "low": 0, "high": 100000, "value": 0}]}

    def answer(self, numbers):
        for field in self.step["fields"]:
            if not _number(numbers.get(field["name"]), field["low"], field["high"]):
                raise ValueError(f"{field['label']}: from {field['low']} to {field['high']} {field['unit']}")
        light = numbers["lux"] - numbers["dark"]
        if light <= 0:
            raise ValueError("With the light on, the meter must show more than with it off")
        self.value = light * (numbers["cm"] / 100) ** 2
        new = {"value": self.value, "error": None, "how": f"{numbers['lux']:g} lux at {numbers['cm']:g} cm, {numbers['dark']:g} without it", "when": time.time()}
        change(self.device, lambda entry: entry["constants"].update(candela=_constant("candela", new)))
        self._over(True, bright(self.value))

    def apply(self, data, devices):
        here, spot = room.now(data), room.spots(data, devices).get(self.device)
        if self.good and here and spot:  # as many lumens as give this candela with the spread that the room assumes, see engine/room_light.py
            solid = 4 * math.pi if spot.spread >= 180 else 2 * math.pi / (1 + math.log(.5) / math.log(math.cos(math.radians(spot.spread) / 2)))
            here["lumens"][self.device] = round(min(20000., self.value * solid), 1)


SESSIONS = {"round": Taps, "delay": Slider, "candela": Numbers}
