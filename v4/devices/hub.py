"""All lights together: finds them, draws on each from a thread of its own, and starts over with one that fails.

    hub = Hub(options)             # {backend: what the user has set for it}, and "untried": see untried.py
    hub.draw({id: bytes, ...})     # the newest frame of each device; returns at once. Also what they stand for: Light.look
    hub.rest(True)                 # hands them back until hub.rest(False), such as while the computer sleeps
    hub.close()                    # hands every device back

A device that is missing from a frame is left alone until it is in one again. Every backend looks for its devices on
its own thread too, so one that hangs holds up nothing. When several backends see one device, the first in the list
gets it. ponytail: a device plugged in later goes to whichever backend sees it first.
"""
import errno
import importlib
import logging
import math
import re
import sys
import threading
import time
from collections import defaultdict, deque

from .base import NotReady
from .products import products
from .untried import beside

BACKENDS = (("backends.chroma", "backends.steelseries", "backends.msi_mouse", "backends.lamparray_windows", "backends.hid") if sys.platform == "win32" else
            ("backends.razer", "backends.steelseries", "backends.msi_mouse", "backends.openrazer",
             "backends.lamparray", "backends.hid", "backends.kernel", "backends.bus", "backends.serial")) + ("network",)
ALONE = {"chroma", "msi_mouse", "steelseries", "hid", "bus", "serial", "untried", "moving"}  # what the user sets for these can start them again without the others, see adopt()
CHOSEN = {"razer", "hid", "kernel", "bus", "lamparray", "lamparray_windows"}  # these ask which untried products the user has switched on
# Their devices may forget in the computer's sleep what they were told, and nothing repeats it. The others repeat it each second, or notice that
# their connection is gone, or must not be told again: the mouse stores it.
FORGET = {"hid", "kernel", "bus"}
LOOK = 3        # seconds between looking for devices
FIRST = 5       # seconds that a backend waits for the ones before it, the first time
TRIES = 3       # so often a light that wears out with every change may fail, one time after another; then it is left alone
WELL = 60       # seconds that a light has to work until its failures are forgotten. 100 frames were 3 s, and one that fails after 4 was opened anew all day
REST = 6, 60    # seconds until a light that failed twice is tried again: the first time, and at most
PLUGGED = {"keyboard", "keypad", "mouse", "mousepad", "headset", "headset stand", "gamepad", "laptop"}  # what has no supply of its own
HANG = 1        # seconds after which a light that is still busy counts as not responding, or the time for 5 of its frames
SMOOTH = 30     # frames per second at least, for the window, also if all lights are slower
QUICK = .02     # lights that need less than this finish their frames together
_finding = defaultdict(threading.Lock)  # backends keep a connection, so never look twice at once, not even for two hubs


def _load():
    """The backends that exist, best first."""
    found = {}
    for name in BACKENDS:
        try:
            found[name.rpartition(".")[2]] = importlib.import_module("." + name, __package__).find
        except (ImportError, AttributeError) as error:
            logging.info("No support for %s: %s", name, error)
    return found


def _same(first, second):
    """Whether two backends name the same device, when at least one of them can't tell its USB id."""
    def words(device):
        return re.findall(r"[a-z0-9]+", re.sub(r"\brazer\b", "", device.name.lower()))
    return words(first) == words(second) and not all(re.match(r"[0-9a-f]{4}:[0-9a-f]{4}", d.id) for d in (first, second))


class Worker(threading.Thread):
    """Draws on one light. It alone uses the light from now on."""
    def __init__(self, hub, light, by):
        super().__init__(name=light.device.id, daemon=True)
        self.hub, self.light, self.by, self.id, self.facts = hub, light, by, light.device.id, light.facts()
        self.battery = any(product.get("battery") for product in products().get(self.id[:9], ()))
        self.fed = fed(light, by) and not self.battery
        self.beside = ""  # what else could light it now, see untried.beside()
        self.leaving = False  # it is handed back and opened anew, with other options or after a sleep
        self.jobs, self.busy, self.took, self.drawn, self.first, self.end = deque(), 0., 0., 0, None, 0.

    def run(self):
        lost = None
        try:
            self._work(self.light, self.hub)
        except Exception as error:
            lost = error
        release(self.light)
        if lost:  # only now may it be opened again: earlier, that would take our last color for its own and keep that
            self.hub.lost(self, lost)
        elif self.leaving:
            self.hub.left(self)

    def _work(self, light, hub):
        seen, start = 0, 0.
        while True:
            with hub.changed:
                while not (hub.closing or self.leaving or self.jobs or hub.count != seen and self.id in hub.frames):
                    hub.changed.wait()
                if hub.closing or self.leaving:
                    return
                jobs, self.jobs = self.jobs, deque()
            for job in jobs:
                self.busy = time.monotonic()
                job(light)
                self.busy = 0.
            # Wait until this light may have a frame, and so that it finishes together with the slower ones.
            # One as fast as the frames come begins a little early, or it would miss every other one. One that wears out counts for itself.
            wait = max(start + (.8 if light.fps >= hub.fps or light.one_color else 1) / light.fps - time.monotonic(), hub.slowest() - self.took if self.took < QUICK else 0)
            if wait > 0:
                time.sleep(wait)
            with hub.changed:
                seen, frame, light.look = hub.count, hub.frames.get(self.id), hub.looks.get(self.id)
            if frame is None or hub.closing or len(frame) != light.device.rows * light.device.columns * 3:
                continue  # another size: it was drawn for this light before it came back with more or fewer LEDs
            self.busy = start = time.monotonic()
            sent = light.give(frame) is not False
            self.end, self.busy = time.monotonic(), 0.
            self.took += ((self.end - start) - self.took) * (.2 if self.drawn else 1)
            self.drawn += sent
            self.first = self.first or self.end

    def state(self):
        if self.busy and time.monotonic() - self.busy > max(HANG, 5 / self.light.fps):
            return "Not responding"
        return getattr(self.light, "state", None) or "Lit"


def fed(light, by):
    """Whether it lives on the power of this computer, as far as the kind of thing tells. Not a strip, a monitor or a speaker: they have a supply of their own."""
    kinds = {light.device.kind, *(product["kind"] for product in products().get(light.device.id[:9], ()))}
    return light.feed == "maker" and by != "network" and (by == "steelseries" or bool(kinds & PLUGGED))  # steelseries: a laptop, also its strip at the back


def _slept():
    """Seconds that this computer has slept since it was started."""
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic() if hasattr(time, "CLOCK_BOOTTIME") else 0.


def release(light):
    try:
        try:
            if light.one_color and light.still and light.still.sent:
                light.still.goes()
        finally:
            light.release()
    except Exception as error:
        logging.info("%s was not handed back: %r", light.device.name, error)


def give_back():
    """What a service that was killed had under its control, also if no light is to be lit now."""
    name = "lamparray_windows" if sys.platform == "win32" else "lamparray"
    try:
        module = importlib.import_module(".backends." + name, __package__)
        with _finding[name]:
            module.give_back()
    except Exception as error:
        logging.info("Nothing was given back: %r", error)


def chosen(lights, what="untried"):
    """The ids of the untried products that the user switched on (untried.py), or of the lights that they let show "moving" pictures (wear.py).
    Anyone may have edited the file."""
    said = lights.get(what)
    on = said.get("on") if isinstance(said, dict) else None
    return sorted({id for id in on if isinstance(id, str)}) if isinstance(on, list) else []


class Hub:
    def __init__(self, options=None, backends=None, resting=False):
        self.options, self.finds = options or {}, backends or _load()  # {name: find}, best first
        self.changed = threading.Condition()
        self.frames, self.looks, self.count, self.closing, self.resting = {}, {}, 0, False, resting
        self.workers, self.problems = {}, {}
        self.failed = {}  # {id: (backend, times, when it may be tried again)}
        self.why = {name: {} for name in self.finds}  # {backend: {id: why it does not light this one}}
        self.stopped = {}  # {id: what lights() says about a light that is left alone}
        self.twins = {}   # {id: the id under which another backend already lights it}
        self.looked = {name: threading.Event() for name in self.finds}
        self.wake = {name: threading.Event() for name in self.finds}
        for name in self.finds:
            threading.Thread(target=self._look, args=(name,), name=f"find {name}", daemon=True).start()

    # What the service uses

    @property
    def devices(self):
        with self.changed:
            return [worker.light.device for worker in self.workers.values() if not worker.light.unlit]

    @property
    def fps(self):
        with self.changed:
            return max([SMOOTH, *(worker.light.fps for worker in self.workers.values())])

    def lead(self, id):
        worker = self.workers.get(id)
        return worker.light.lead if worker else 0.

    def one_color(self, id):
        worker = self.workers.get(id)
        return bool(worker and worker.light.one_color)

    def draw(self, frames, looks=None):
        with self.changed:
            unlit = {id: b"" for id, worker in self.workers.items() if worker.light.unlit}  # they have things to do all the same
            self.frames, self.looks, self.count = {**frames, **unlit}, looks or {}, self.count + 1
            self.changed.notify_all()

    def adopt(self, options):
        """Take over what the user has set without touching the lights that it is not about: a Bluetooth light that is connected again
        can lose what the user allowed for its connection. False if that needs a new hub, as the drivers must share the devices anew."""
        changed = {name for name in self.finds.keys() | {"untried"} if self.options.get(name) != options.get(name)}
        old, new = set(chosen(self.options)), set(chosen(options))
        with self.changed:
            taken = any(w.id[:9] in new - old for w in self.workers.values())  # another backend may have it
        if not changed <= ALONE or taken:
            return False
        before, self.options = self.options, options
        with self.changed:
            moving = chosen(options, "moving")
            for worker in self.workers.values():
                worker.light.careful(worker.id in moving)
                if worker.by in changed:
                    said = options.get(worker.by) or {}
                    if worker.light.tune and said.get("on") == (before.get(worker.by) or {}).get("on"):
                        worker.jobs.append(lambda light, said=said: light.tune(said))
                    elif not worker.light.same(said):
                        worker.leaving = True
                if worker.by in CHOSEN and worker.id[:9] in old - new:
                    worker.leaving = True
            for id in [id for id in self.failed if id[:9] in old ^ new]:  # the user asks for it anew, or not any more
                self.failed.pop(id), self.stopped.pop(id, None)
            self.changed.notify_all()
        for name in (changed | (CHOSEN if old != new else set())) & self.wake.keys():
            self.wake[name].set()
        return True

    def ask(self, id, job):
        """Run job(light) on the light's own thread, between two frames. False if there is no such light."""
        with self.changed:
            worker = self.workers.get(id)
            if worker:
                worker.jobs.append(job)
                self.changed.notify_all()
            return bool(worker)

    def again(self):
        """Try each light that can't be reached at once, instead of when its pause ends."""
        with self.changed:
            for worker in self.workers.values():
                getattr(worker.light, "hasten", lambda: None)()

    def lights(self):
        """How each light is doing, as plain data. "effect" is the name of its own effect that it shows instead of frames, or "".
        "clock": see Light. "steady": it gets one still picture, "because" of that, so nothing may blink there. "keeps", "effects": see Light.
        "battery": whether it runs on one. "fed": whether it lives on the power of this computer, see fed(). "beside": which other program
        runs that could light it too, in words, or "". "power": what to tell the user if it is dimmed for what feeds it, see power.py.
        "unlit": see Light."""
        with self.changed:
            workers = list(self.workers.values())
            stopped = dict(self.stopped)
        return stopped | {w.id: self._about(w) for w in workers}

    @staticmethod
    def _about(w):
        return {"name": w.light.device.name, "kind": w.light.device.kind, "by": w.by, "state": w.state(),
                "fps": w.light.fps, "map": w.light.map, "proof": w.light.proof,
                "effect": getattr(w.light, "effect", ""), "clock": w.light.clock, "steady": w.light.one_color, "because": w.light.because, "keeps": w.light.keeps,
                "power": w.light.supply.says() if w.light.supply else "", "fed": w.fed, "battery": w.battery, "beside": w.beside, "effects": w.light.effects, "unlit": w.light.unlit}

    def dark(self):
        """{id: one sentence} of what is connected and not lit, from the first backend that has something to say about it."""
        with self.changed:
            told = {id: str(problem) for name in reversed(self.finds) for id, problem in self.why[name].items()}
            return {id: why for id, why in told.items() if id not in self.workers and id not in self.stopped}

    def facts(self):
        """What the devices say about themselves. Private: serial numbers are shown but never logged."""
        with self.changed:
            return {worker.id: worker.facts for worker in self.workers.values()}

    def status(self):
        """(whether something is lit, one line for the user, the setup job that solves the problem or None)"""
        with self.changed:
            names = [worker.light.device.name for worker in self.workers.values() if not worker.light.unlit]
            problems = [self.problems[name] for name in self.finds if name in self.problems] + [f"{light['name']}: {light['state']}" for light in self.stopped.values()]
        problem = next((p for p in problems if getattr(p, "fix", None)), None) or (problems[0] if problems and not names else None)
        if self.resting:
            return bool(names), "The lights rest while the computer sleeps", None
        if problem:
            return bool(names), str(problem), getattr(problem, "fix", None)
        if names:
            return True, " + ".join(names[:2]) + (f" + {len(names) - 2} more" if len(names) > 2 else ""), None
        looking = not all(event.is_set() for event in self.looked.values())
        return False, "Connecting..." if looking else "No lights that V4 Lighting can use are connected", None

    def rest(self, on, seconds=4):
        """Give back what goes on burning in the computer's sleep, and open nothing until rest(False). What keeps its colors by itself stays as it is:
        giving that back would cost a change each time. Returns when they have let go, or after so many seconds."""
        begin = time.monotonic()
        with self.changed:
            self.resting = on
            workers = [worker for worker in self.workers.values() if on and not worker.light.one_color]
            for worker in workers:
                worker.leaving = True
            self.changed.notify_all()
        for worker in workers:
            worker.join(max(0, begin + seconds - time.monotonic()))
        for event in self.wake.values() if not on else ():
            event.set()

    def close(self):
        with self.changed:
            self.closing = True
            self.changed.notify_all()
            workers = list(self.workers.values())
        for event in self.wake.values():
            event.set()
        begin = time.monotonic()
        for worker in workers:
            worker.join(max(0, begin + worker.light.closing - time.monotonic()))
            if worker.is_alive():
                logging.warning("%s did not let go in time", worker.light.device.name)

    # What the threads use

    def slowest(self):
        with self.changed:
            return max((worker.took for worker in self.workers.values() if worker.took < QUICK), default=0.)

    def lost(self, worker, error):
        with self.changed:
            self.workers.pop(worker.id, None)
            changed = getattr(worker.light, "gone", False)  # by the user, see network/light.py. That is no failure, and nothing to rest after
            before = self.failed[worker.id][1] if worker.id in self.failed else 0
            steady = worker.light.one_color  # it draws seldom, so once is enough to show that it works. Being unplugged is no failure
            well = worker.drawn >= 1 or getattr(error, "errno", None) == errno.ENODEV if steady else worker.first and time.monotonic() - worker.first >= WELL
            times = before if changed else 1 if well else before + 1
            rest = 0 if changed or times == 1 else min(REST[0] * 2 ** (times - 2), REST[1])
            if steady and times >= TRIES:  # each try may wear it out
                rest = math.inf
                self.stopped[worker.id] = {**self._about(worker), "clock": None, "stopped": True, "state": f"Left alone: it failed {times} times. Switch the lights off and on to try again"}
            self.failed[worker.id] = worker.by, times, time.monotonic() + rest
        logging.warning("Lost %s: %r", worker.light.device.name, error)
        self.wake[worker.by].set()

    def left(self, worker):
        with self.changed:
            self.workers.pop(worker.id, None)
            times = self.failed[worker.id][1] if worker.id in self.failed else 0  # no failure, but its backend gets it back before others
            self.failed[worker.id] = worker.by, times, time.monotonic()
        self.wake[worker.by].set()

    def _known(self, by):
        """The devices that this backend should not open: lit already, or resting after a failure. For other backends
        the rest is longer, so that a device that comes back goes to the one that had it."""
        now = time.monotonic()
        with self.changed:
            resting = {id for id, (name, _, until) in self.failed.items() if now < until + (0 if name == by else 3 * LOOK)}
            # What a hub that closed did not get back in time is still in use there.
            busy = {thread.id for thread in threading.enumerate() if isinstance(thread, Worker) and thread.hub is not self}
            return set(self.workers) | busy | resting | {id for id, other in self.twins.items() if other in self.workers}

    def _said(self, by):
        """What the user has set for this backend, and the products that he chose if it asks for them."""
        options = self.options
        return {**(options.get(by) or {}), **({"untried": chosen(options)} if by in CHOSEN else {})}

    def _give_back(self, by):
        """Hand back the lights of a backend that must not be lit any more, such as one that another program lights now. The next look
        says why, as the backend then refuses to open it."""
        with self.changed:
            workers = [worker for worker in self.workers.values() if worker.by == by and not worker.leaving]
        for worker in workers:
            before, worker.beside = worker.beside, beside(worker.id)
            why = worker.light.refused()
            again = getattr(worker.light, "again", None)
            closed = before and not worker.beside  # the other program: what it left on the light is not ours
            if closed and again and not why:
                self.ask(worker.id, lambda light: light.again())
            elif why or closed:  # a light that can't just send again is given back and found anew
                if why:
                    logging.warning("%s is given back: %s", worker.light.device.name, why)
                with self.changed:
                    worker.leaving = True
                    self.changed.notify_all()

    def _look(self, by):
        first, slept = time.monotonic() + FIRST, _slept()
        for name in self.finds:
            if name == by:
                break
            self.looked[name].wait(max(0, first - time.monotonic()))
        while not self.closing:
            self.wake[by].clear()
            if self.resting:
                self.wake[by].wait(LOOK)
                continue
            if by in FORGET and _slept() > slept + 1:  # before the last look, so also what was opened at that moment
                slept = _slept()
                with self.changed:
                    for worker in self.workers.values():
                        worker.leaving |= worker.by == by
                    self.changed.notify_all()
            with _finding[by]:  # until each light has a thread or is let go: another hub may look right after
                if self.closing:  # while this one waited
                    return
                lights, problem, options, why = [], None, self._said(by), {}
                try:
                    self._give_back(by)
                    lights = self.finds[by](self._known(by), {**options, "why": why})
                except NotReady as error:
                    problem = error
                except Exception as error:
                    logging.debug("%s", by, exc_info=True)
                    problem = NotReady(f"The lights did not respond ({type(error).__name__})")
                changed = options != self._said(by) or self.resting  # in the meantime
                for light in lights:
                    release(light) if changed else self._add(light, by)
            if changed:
                continue
            if problem and str(problem) != str(self.problems.get(by)):
                logging.warning("%s: %s", by, problem)
            with self.changed:
                self.why[by] = why
                self.problems.pop(by, None)
                if problem:
                    self.problems[by] = problem
            self.looked[by].set()
            self.wake[by].wait(LOOK)

    def _add(self, light, by):
        try:
            device, worker = light.device, Worker(self, light, by)
            light.careful(device.id in chosen(self.options, "moving"))
        except Exception as error:  # it left just now, and may be back at the next look
            logging.info("%s could not say what it is: %r", light.device.name, error)
            return release(light)
        with self.changed:
            twin = next((w.id for w in self.workers.values() if w.by != by and _same(w.light.device, device)), None)
            if twin:
                self.twins[device.id] = twin
            wanted = not (self.closing or self.resting or twin or device.id in self.workers)
            if wanted:
                order = list(self.finds)
                self.workers = dict(sorted([*self.workers.items(), (device.id, worker)], key=lambda item: order.index(item[1].by)))
                self.frames = {id: frame for id, frame in self.frames.items() if id != device.id}  # it may have another size than before
                logging.info("Found %s through %s, %dx%d", device.name, by, device.rows, device.columns)
                worker.start()
        if not wanted:
            release(light)
