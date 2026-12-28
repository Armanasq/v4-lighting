"""What was measured on the user's own devices, and how to measure it again: plain data for the window and the service.

THE FILE, calibration.json, private and outside of the app's folder as core/secrets.py says, one entry for each constant that the engine uses:

    {"version": 1, "devices": {"04d9:a31c": {"constants": {
        "round": {"value": 9.842, "unit": "s", "error": 0.004, "how": "23 taps", "when": 1798120000.0, "holds": {"effect": "0301"}}}}}}

`error` is one standard deviation, or None. `when` is time.time(). `holds` says under which conditions the value is right.

    round      seconds that a light takes for one round of a rainbow of its own            the other lights keep to it, see leading()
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
    id        "round/04d9:a31c", for start() and reset(). The part before / is round, eye, delay, candela or strip
    kind      "taps", "eye", "slider", "numbers", or "link": measured elsewhere, `to` says where; it has no start() and no reset()
    device    its id;  title, does: texts, what it is and what the user does
    minutes   about how long;  writes: to the permanent memory of a device, 0 for all that there are now
    state     "never", "good", "due" (still used, but no longer exact) or "invalid" (no longer used). A link has ""
    reason    why it is due or invalid, or what the user must do first, else ""
    until     time.time() until when it is good, or None if it does not run out
    result    [text], what was found, the most important first
    constants [{"name", "value", "unit", "error", "how", "when"}] for a table of details
    leads     only for "eye": whether the others keep to it when they can. lead(device, on) changes that
              frame["follows"] is {"device", "name", "seconds", "assumed"} while they do, for "follows the mouse, 3.7 s", else None.
              "assumed": the app only thinks it knows where in its round the light is, until the user has done this once
    to        only for a link: "strip", the page of the desk where the strip `device` gets its length, start and end

A Session goes from step to step until `done`:
    step      {"kind": "tap", "color": "red", "ink": 0xFF3030, "have": 3, "of": 10, "number": 1, "count": 4, "text"}
              {"kind": "slider", "low": -300, "high": 500, "value": 0, "unit": "ms", "text"}
              {"kind": "eye", "value": 0, "steps": [50, 400], "unit": "ms", "text"}: buttons Earlier and Later, small and large, and one for
                  "together now"; the lights show each press at once
              {"kind": "numbers", "fields": [{"name", "label", "unit", "low", "high", "value"}], "text"}
    tap()             for "tap": NOW is the moment. Call it on the press, not the release, before anything else is drawn. It returns whether
                      the press was counted. What the page needs, as the user looks at the light and not at the page (his first try failed
                      for want of these): take the keyboard when it opens, count any key, flash large on each counted press and show
                      "3 of 10" large, and say so when the keys go to another program
    answer(value)     for "eye": 50 is 50 ms earlier than now, -400 is 400 ms later. For "slider": each new position, shown on the lights at once; for "numbers": {name: number}, ValueError if one is missing
    finish()          for "eye" and "slider": keep it as it is now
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
import sys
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
SEEN_KEPT = 20     # and corrections by eye, of one time
HABIT = .15        # seconds that a person may be early or late throughout one group of taps. Assumed: in the owner's six groups of 24 December 2026 it was
                   # up to .1, and those do not tell it from chance
EYE = .06          # seconds that a correction by eye is off, next to another light. Assumed
STARTED = .5       # seconds that a light may begin its rainbow before or after the driver thinks. Assumed
DRIFT = 2e-4       # seconds a second that the clock of a light may change by, for example by its warmth. Assumed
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
            isinstance(g, list) and len(g) == 2 and g[0] in (*INKS, "eye") and isinstance(g[1], list) and 1 <= len(g[1]) <= 100 and all(map(_number, g[1]))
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
                         "runs": list(filter(None, map(_run, runs)))[-RUNS:] if isinstance(runs, list) else [],
                         **({"alone": True} if entry.get("alone") is True else {})}
    return found


def change(id, edit):
    """Change what is known of one device, also when another process does so. Returns how it was before, for restore()."""
    with ipc.held("Calibration"):
        data = load()
        before = copy.deepcopy(data.get(id))
        entry = data.setdefault(id, {"constants": {}, "runs": []})
        edit(entry)
        if not any(entry.values()):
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


def started(id, told, at):
    """For a driver: it has just started this light's rainbow, at this moment. It most likely began with red, as it does when it is plugged in
    (the owner's taps of 24 December 2026: red within 0.1 s of that). Assumed until the user says by eye whether the others are early or late."""
    def edit(entry):
        entry["constants"]["phase"] = _constant("phase", {"value": at, "error": STARTED, "how": "assumed: red when the app started it", "when": time.time(),
                                                          "holds": {**clock(told), "lasts": 0, "assumed": True}})
    if "round" in load().get(id, {}).get("constants", {}):
        change(id, edit)


def value(data, id, name):
    """A constant of load(), or None."""
    found = data.get(id, {}).get("constants", {}).get(name)
    return found and found["value"]


# The clock of a light that runs a rainbow of its own

def clock(told):
    """`told` is what the light says: {"effect", "since", "number"}, see base.Light.clock. With what else starts its round anew or stops our
    time: another start of the computer, and sleep."""
    if sys.platform == "win32":
        boot, slept = _windows()
    else:
        try:
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        except OSError:
            boot = ""
        slept = time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic() if hasattr(time, "CLOCK_BOOTTIME") else 0.
    return {**told, "boot": boot, "slept": slept}


def _windows():
    """(which start of the computer this is, seconds that it has slept since)"""
    import ctypes
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters") as key:
            boot = str(winreg.QueryValueEx(key, "BootId")[0])  # counts the starts
    except OSError:
        boot = ""
    kernel, awake = ctypes.WinDLL("kernel32"), ctypes.c_ulonglong()
    kernel.GetTickCount64.restype = ctypes.c_ulonglong
    since = kernel.GetTickCount64() / 1000  # with what was slept
    return boot, since - awake.value / 1e7 if kernel.QueryUnbiasedInterruptTime(ctypes.byref(awake)) else 0.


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
    """What was tapped and seen says this about the round of a light. `runs`: [[(color, [seconds, ...]), ...], ...] in the order of time. Within
    a run nothing has disturbed the clock of the light. time = round * number + place, with one place for each run and color.
    Who taps is early or late by habit, and by another one each time he begins: that is an offset of its own for each group of taps, HABIT large.
    The color "eye" is a red that the user found by eye, see Eye. It has no habit, and what is older counts for less, as clocks drift."""
    def __init__(self, runs):
        self.rows, self.round, self.places, self.habits, self.dropped, self.groups = [], None, {}, {}, 0, 0  # rows: (place, group, number of the round, time)
        for i, groups in enumerate(runs):
            self.run = i, 0
            for color, times in groups:
                self._add(color, times)

    def _add(self, color, times):
        eye = color == "eye"
        self.groups += 1
        if self.round is None:
            gaps = np.diff(times)
            if len(gaps) < 3:
                raise Unclear("too few taps")
            gaps = [gap for gap in gaps if gap > .4 * statistics.median(gaps)]  # without double presses
            self.round = statistics.median(gap for gap in gaps if gap < 1.5 * min(gaps))  # and without missed rounds
        elif (self.run, color) in self.places:
            error = self.error(times[0], color)
            off = (times[0] - self.places[self.run, color] + self.round / 2) % self.round - self.round / 2
            if error > self.round / 6 or eye and abs(off) > max(3 * error, self.round / 6):
                self.run = self.run[0], self.run[1] + 1  # nobody can say how many rounds have passed: only the round goes on
        key, start, last = (self.run, color), len(self.rows), times[0]
        number = round((times[0] - self.places.get(key, times[0])) / self.round)
        for at in times:
            steps = round((at - last) / self.round)  # from the press before, where the error of the round is smallest
            if at == times[0] or steps:
                number, last = number + steps, at
                self.rows.append((key, self.groups, number, at))
        self.dropped += len(times) - (len(self.rows) - start)
        self._solve()
        if eye:
            return
        far = [row for row in self.rows[start:] if abs(row[3] - self.places[key] - self.habits.get(self.groups, 0) - row[2] * self.round) > self.round / 6]
        if len(self.rows) - start - len(far) < .6 * len(times):
            raise Unclear("the taps do not fit an even round")
        if far:
            self.rows, self.dropped = [row for row in self.rows if row not in far], self.dropped + len(far)
            self._solve()

    def _solve(self):
        taps, last = [row for row in self.rows if row[0][1] != "eye"], {row[0][0]: row[3] for row in self.rows}  # the end of each run
        self.order = list(dict.fromkeys(row[0] for row in self.rows))
        starts = {key: next(row[3] for row in self.rows if row[0] == key) for key in self.order}  # so that no large numbers are subtracted
        # The scatter: how far the taps are from one round, each group (without habits: each color) by itself
        part = 1 if HABIT else 0
        groups = list(dict.fromkeys(row[part] for row in taps))
        spare, self.scatter = len(taps) - 1 - len(groups), .1
        if spare > 1:
            matrix = np.array([[row[2], *(row[part] == group for group in groups)] for row in taps], float)
            times = np.array([row[3] - starts[row[0]] for row in taps])
            self.scatter = max(LEAST, float(np.sqrt(((times - matrix @ np.linalg.lstsq(matrix, times, rcond=None)[0]) ** 2).sum() / spare)))
        # All together, each in its own error; a habit is one more measurement, of 0, that is off by HABIT
        habits = list(dict.fromkeys(row[1] for row in taps)) if HABIT else []
        matrix = [[row[2], *(row[0] == key for key in self.order), *(row[1] == group for group in habits)] for row in self.rows]
        matrix += [[0] * (1 + len(self.order)) + [group == other for other in habits] for group in habits]
        errors = [math.hypot(EYE if row[0][1] == "eye" else self.scatter, DRIFT * abs(last[row[0][0]] - row[3])) for row in self.rows] + [HABIT] * len(habits)
        weight = 1 / np.array(errors)
        matrix = np.array(matrix, float) * weight[:, None]
        times = np.array([row[3] - starts[row[0]] for row in self.rows] + [0.] * len(habits)) * weight
        found = np.linalg.lstsq(matrix, times, rcond=None)[0]
        self.spread, self.round = np.linalg.pinv(matrix.T @ matrix), float(found[0])
        self.places = {key: starts[key] + float(place) for key, place in zip(self.order, found[1:])}
        self.habits = {group: float(offset) for group, offset in zip(habits, found[1 + len(self.order):])}

    def _error(self, **parts):
        row = np.zeros(len(self.spread))
        for key, part in parts.items():
            row[0 if key == "round" else 1 + self.order.index((self.run, key))] = part
        return float(np.sqrt(row @ self.spread @ row))

    @property
    def best(self):
        """What the moment of red is taken from: rather what was seen than what was tapped."""
        return "eye" if (self.run, "eye") in self.places else "red"

    def error(self, at, color=None):
        """How far off the forecast for a color may be at this time, in seconds (one standard deviation)."""
        color = color or self.best
        return math.hypot(self._error(**{"round": (at - self.places[self.run, color]) / self.round, color: 1}), DRIFT * max(0., at - self.rows[-1][3]))

    @property
    def red(self):
        """When it was red, in the newest run."""
        return self.places[self.run, self.best]

    def lasts(self, share):
        """Seconds after the last tap until the error is this share of a round."""
        last, step = self.rows[-1][3], 0.
        for power in range(24, -1, -1):
            if self.error(last + step + 2 ** power) < share * self.round:
                step += 2 ** power
        return step

    def share(self, color):
        """(where in the round, from red, this color comes: 0 to 1, and its error). None if it was never tapped together with red."""
        run = next((run for run, other in reversed(self.order) if other == color and (run, "red") in self.places), None)
        if run is None:
            return None
        row = np.zeros(len(self.spread))
        row[1 + self.order.index((run, color))], row[1 + self.order.index((run, "red"))] = 1, -1
        return (self.places[run, color] - self.places[run, "red"]) / self.round % 1, float(np.sqrt(row @ self.spread @ row)) / self.round


def learn(device, began, groups, runs):
    """Take over `groups`, what was just tapped or seen while the light's clock was `began`, after `runs`, what is known for this effect.
    Saves it with the constants that follow and returns the Fit, or raises Unclear and saves nothing."""
    runs = copy.deepcopy(runs)
    if runs and not broken(runs[-1]["clock"], began):
        runs[-1]["groups"] += groups
        seen = [group for group in runs[-1]["groups"] if group[0] == "eye"][:-SEEN_KEPT]
        runs[-1]["groups"] = [group for group in runs[-1]["groups"] if group not in seen]
    else:
        runs = [run for run in runs if sum(len(times) for _, times in run["groups"]) > 1]  # a single moment says nothing about the round
        runs.append({"clock": began, "groups": groups})
    first = next((run for run in reversed(runs) if any(color != "eye" and len(times) > 3 for color, times in run["groups"])), None)
    kept = runs[-RUNS:]
    runs = kept if first is None or any(run is first for run in kept) else [first, *kept[1:]]
    fit = Fit([run["groups"] for run in runs])
    same = {"when": time.time(), "how": f"{sum(row[0][1] != 'eye' for row in fit.rows)} taps, {sum(row[0][1] == 'eye' for row in fit.rows)} times by eye"}
    effect = {"effect": speed(began["effect"])}
    found = {"round": {"value": fit.round, "error": fit._error(round=1), "holds": effect, **same},
             "phase": {"value": fit.red, "error": fit.error(fit.red), "holds": {**began, "lasts": fit.lasts(SEEN)}, **same}}
    for color in ("green", "blue"):
        if fit.share(color):
            value, error = fit.share(color)
            found[color] = {"value": value, "error": error, "holds": effect, **same}

    def keep(entry):
        entry["runs"] = runs
        entry["constants"].update({name: _constant(name, value) for name, value in found.items()})
    change(device, keep)
    return fit


def usual(device, clock):
    """What was tapped and seen before with the effect that the light shows now, for learn()."""
    return [run for run in load().get(device, {}).get("runs", []) if speed(str(run["clock"].get("effect"))) == speed(clock["effect"])]


def leading(data, id, told, red=None):
    """How the other lights keep to the rainbow that this one runs: {"round", "red", "green", "blue"} for engine/leader.py, or None if that is
    not known, no longer right or switched off. `told`: Light.clock. `red`: a moment that the user tries instead of the known one."""
    entry = data.get(id, {"constants": {}})
    known, here = entry["constants"], clock(told)
    if "round" not in known or known["round"]["holds"].get("effect") != speed(here["effect"]):
        return None
    if red is None:
        if entry.get("alone") or "phase" not in known or broken(known["phase"]["holds"], here):
            return None
        red = known["phase"]["value"]
    return {"round": known["round"]["value"], "red": red, "green": value(data, id, "green"), "blue": value(data, id, "blue")}


def assumed(data, id):
    phase = data.get(id, {}).get("constants", {}).get("phase")
    return bool(phase and phase["holds"].get("assumed"))


def lead(id, on):
    """Whether the other lights keep to this one when they can. As it is known they do, until this says otherwise."""
    def edit(entry):
        entry["alone"] = not on
    return change(id, edit)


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
    here, length = clock(light["clock"]), known.get("round")
    if not length or length["holds"].get("effect") != speed(here["effect"]):
        return {**item, "state": "never"}
    item.update(does="Press a button 6 times when the light is at its reddest", minutes=1,
                result=[f"One round takes {length['value']:.3f} s" + (f", give or take {1000 * length['error']:.1f} ms" if length["error"] else "")])
    return {**item, "state": "good"}


def _eye(id, light, entry, now):
    """The Item for how the others keep to it."""
    phase = entry["constants"].get("phase")
    item = {"kind": "eye", "title": "The others in step with it", "does": "Say whether the other lights are early or late, until they change color together",
            "minutes": 1, "writes": 0, "leads": not entry.get("alone")}
    why = broken(phase["holds"], clock(light["clock"])) if phase else "It was not finished"
    if why:
        return {**item, "state": "invalid", "reason": f"{why}. Its round is still known, so this is enough"}
    if phase["holds"].get("assumed"):
        return {**item, "state": "due", "reason": "Where it is in its round is assumed, from when the app started it"}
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
        if light.get("unlit"):  # this app sets no light of it, so there is nothing to measure
            continue
        entry = data.get(id, {"constants": {}, "runs": []})
        if light.get("steady"):  # a light that every change wears out must not blink or turn white for this
            kinds = {"round": _rounds}
            if light.get("clock") and leading(data, id, light["clock"], 0.):
                kinds["eye"] = _eye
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
        for name in ("round", "phase", "green", "blue") if kind == "round" else ("phase",) if kind == "eye" else (kind,):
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
        self.before = usual(device, self.began)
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
        try:
            self.fit = fit = learn(self.device, self.began, copy.deepcopy([*self.kept, self.groups[-1]]), self.before)
        except Unclear as error:
            self.result = [f"Not clear: {error}. The taps at {self.groups[-1][0]} were not kept", *self.result]
            return
        self.kept.append(self.groups[-1])
        good, error, shares = fit.lasts(SEEN), fit._error(round=1), {color: fit.share(color) and fit.share(color)[0] for color in ("green", "blue")}
        order = "" if None in shares.values() else "red, green, blue" if shares["green"] < shares["blue"] else "red, blue, green"
        self.good, self.result = True, [
            f"One round takes {fit.round:.3f} s, give or take {1000 * error:.1f} ms",
            *([f"Its colors come in the order {order}: green after {shares['green']:.2f} of a round, blue after {shares['blue']:.2f}"] if order else []),
            f"The lights stay together for about {told(good)}. Then say by eye whether they are early or late",
            f"{sum(row[0][1] != 'eye' for row in fit.rows)} taps used, {fit.dropped} left out. They scatter by {1000 * fit.scatter:.0f} ms"]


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


class Eye(Session):
    """The user looks at the light and at the others, and says whether these are early or late. What he settles on is when it was red."""
    def __init__(self, device, light):
        super().__init__(device, light)
        data = load()
        self.began = clock(light["clock"]) if light.get("clock") else None
        found = self.began and leading(data, device, light["clock"], 0.)
        if not found:
            raise ValueError(f"First its round must be measured, by tapping. {'' if self.began else RAINBOW}".strip())
        phase = data[device]["constants"].get("phase")
        self.round, self.moved, self.at = found["round"], 0, None
        self.red = phase["value"] if phase and not broken(phase["holds"], self.began) else time.monotonic()
        self.keep()

    @property
    def step(self):
        return {"kind": "eye", "value": self.moved, "steps": [50, 400], "unit": "ms",
                "text": "Look at it and at another light. Do the others change color later than it? Press Earlier. Before it? Press Later. Until they change together"}

    def answer(self, ms):
        """The other lights this much earlier than now, or later if it is negative."""
        if not _number(ms, -5000, 5000):
            raise ValueError("From -5000 to 5000 ms")
        if not self.done:
            self.moved, self.red, self.at = self.moved + ms, self.red - ms / 1000, time.monotonic()
            self.keep()

    def keep(self):
        if not self.done:
            ipc.leave(REQUEST, json.dumps({"device": self.device, "red": self.red}))

    def finish(self):
        at = time.monotonic() if self.at is None else self.at  # when he saw it
        red = self.red + round((at - self.red) / self.round) * self.round
        fit = learn(self.device, self.began, [["eye", [red]]], usual(self.device, self.began))
        ipc.leave(REQUEST, "{}")  # from now on what was learned counts
        self._over(True, f"The lights keep to it for about {told(fit.lasts(SEEN))}. Then say again whether they are early or late: each time it holds longer",
                   f"One round takes {fit.round:.3f} s, give or take {1000 * fit._error(round=1):.1f} ms")

    def cancel(self):
        """What he has moved counts, also when he just closes the page."""
        if not self.done and self.at is not None:
            self.finish()
        self.done = True
        ipc.leave(REQUEST, "{}")


def rouse(id):
    """Ask for the rainbow of this light on purpose, without the wait after a change of look. That is one of the few changes a day for it."""
    ipc.leave(REQUEST, json.dumps({"device": id, "start": True}))


def tried(text):
    """What a session told the service with keep(), or {}: {"device", "delay" in ms or "red" on time.monotonic()}, or "start" from rouse()."""
    try:
        asked = json.loads(text)
        name = "delay" if "delay" in asked else "red"
        if asked.get("start") is True:
            return {"device": str(asked["device"]), "start": True}
        return {"device": str(asked["device"]), name: min(max(float(asked[name]), DELAY[0]), DELAY[1]) if name == "delay" else float(asked[name])}
    except (ValueError, KeyError, TypeError):
        return {}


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


SESSIONS = {"round": Taps, "eye": Eye, "delay": Slider, "candela": Numbers}
