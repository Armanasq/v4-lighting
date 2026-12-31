"""What is connected but not lit: who could light it, trying a driver that nobody has tried, and how many lights hang on an output.
The page gets it under the name `A`.

Nothing is sent to a device by looking at it here. Only a switch that the user moves writes to "lights" of looks.json, and the service
does the rest:

    "lights": {"untried": {"on": ["0b05:18f3", "feed:0001 Corne"]},  the user wants to try it, see devices/untried.py and catalog.agreed()
               "hid": {"outputs": {"0b05:18f3": [30, 0, 24]}}}
    "seen": ["0b05:18f3"]        the user has seen the colors. It stays on this computer, and outside of "lights", as no driver
                                 has to know it

A strip is described before it is lit: `plan` is what its user has said so far, see plan.py. Before finish() the helper has it only as a draft,
and looks.json knows nothing of it.
"""
import json
import sys
import time

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..devices import catalog, power

BLOCKED = {"1038:1146"}  # nothing may be sent to it, whatever a list says
LOOK = 2  # seconds between looking for serial ports
WAIT = 4  # seconds that it has to be lit before the question if the colors can be seen
WAYS = {catalog.OPENRAZER: "Another program that knows it", catalog.CHROMA: "A program of its maker",
        catalog.LAMPARRAY: "The open standard for lights. The device describes them itself"}
AFTER = {"own": "Switched off again, V4 Lighting gives it its own lighting back.", "white": "Switched off again, it shows soft white until it is unplugged.",
         "start": "Switched off again, it shows soft white until the computer starts again.",
         "last": "Switched off again, it keeps the last color until it is unplugged."}
SIGNS = {"keyboard": "keyboard", "mouse": "mouse", "strip": "lightbulb", "mainboard": "thing-pc"}


def more(found, name, usual):
    """What newer lists say about a connected device, see catalog.Connected."""
    return getattr(found, name, usual)


def blocked(found):
    return found.id in BLOCKED or bool(more(found, "danger", "") or more(found, "blocked", False))


def untried(found):
    """Whether the user can let this one be tried."""
    return not blocked(found) and catalog.untried(found)


def number_of(id):
    """The USB number in the id of a light or in a key."""
    return id.partition("#")[0].partition(" ")[0]


def keys(known):
    """{key: catalog.Connected}. The key is the USB number. Of two that share one, each has its name behind it if they are called differently, as
    makers of small series share numbers, and the second of one model has "#2", as in the ids of the lights."""
    called, found = {}, {}
    for c in known:
        called.setdefault(c.id, set()).add(c.name)
    for c in known:
        key = c.id if len(called[c.id]) == 1 else f"{c.id} {c.name}"
        found[next(one for one in (key, *(f"{key}#{n}" for n in range(2, len(known) + 1))) if one not in found)] = c
    return found


class Adding(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        from . import plan  # not above: it needs desk.py, which needs bridge.py, which needs this file
        self.plans, self.Plan = plan, plan.Plan
        self.behind = ""  # the strip that was just set up behind a monitor
        self.bridge, self.chosen, self.since, self.asked = bridge, "", {}, set()
        self.last = {"id": ""}  # the open device as it was, for when it is gone
        self.ports, self.looked = None, (None, 0.)  # of catalog.serial(); for which strips it was read, and when
        self.unchosen, self.free = [], []  # the strips whose port has to be chosen again, by their place in the list, and which it could be
        self.busy, self.found, self.problem, self.form, self.offers = "", None, "", {}, []  # of the network, see net()
        self.removed = None  # the light that was removed last: (name, what restore() of manage.py takes)
        self.plan = None  # the strip that is being set up, a Plan
        self.question, self.forms = None, 0  # what is asked for just now, and how many forms were opened
        bridge.serial = lambda data=None: {self._id(one): one for one in self._strips(data)}
        bridge.lamps.answered.connect(self._answered)
        bridge.gear.connect(self.changed)
        bridge.changed.connect(self.changed)
        bridge.ticked.connect(self._tick)

    def _seen(self, data=None):
        found = (data or self.bridge.store.data).get("seen")
        return found if isinstance(found, list) else []

    def _tick(self):
        """Ask only about what has been lit for a while."""
        now = time.monotonic()
        lit = {id for id, light in self.bridge._lit().items() if light["state"] == "Lit" and not light.get("unlit") and self.bridge.trying(id)} if not self.bridge.off else set()
        self.since = {id: self.since.get(id, now) for id in lit}
        asked = {self.bridge.key(id) for id, begin in self.since.items() if now - begin >= WAIT and not {*self.bridge._names(id)} & {*map(str, self._seen())}}
        if asked != self.asked:
            self.asked = asked
            self.changed.emit()
        strips = self._strips()
        if strips != self.looked[0] or now > self.looked[1] + LOOK and (strips or self.chosen == "serial"):
            self._look(strips)

    def _look(self, strips):
        """Which serial ports there are now: a strip can be unplugged and come back while the window is open."""
        before = self.ports, self.unchosen, self.free, self.bridge.strips
        self.looked = [dict(one) for one in strips], time.monotonic()
        self.ports, (self.unchosen, self.free) = catalog.serial(), catalog.serial_unchosen(strips)
        self.bridge.strips = {self._id(one): self._name(one) for one in strips if one.get("on") is True}
        self.bridge.unchosen = {self._id(strips[at]) for at in self.unchosen}
        if before != (self.ports, self.unchosen, self.free, self.bridge.strips):
            self.bridge.gear.emit()  # and that is why it is told here

    @Property("QVariantList", notify=changed)
    def waiting(self):
        """What is not lit, and what the user is trying now."""
        b, result = self.bridge, {}
        for id, c in b.entries.items():
            held = b.is_lit(id)
            if c.way == catalog.NOT_LIGHTING or held and not b.trying(id) and id != self.chosen:  # the one that is open stays
                continue
            unlit = more(c, "unlit", False)  # no light of it is set by this app, see base.Light
            lit, twins = held and not b.off and not unlit, sum(one.id == c.id and one.name == c.name for one in b.known)
            own, (warn, keeps) = untried(c), catalog.risk(c.family)
            result[id] = {
                "id": id, "name": b.name(id), "called": b.name(id), "twins": twins if own or b.trying(id) else 1, "sign": SIGNS.get(c.kind, "usb"),
                "about": " · ".join(filter(None, ("" if c.kind == catalog.UNKNOWN or c.port in (catalog.CARD, catalog.MEMORY) else c.kind.capitalize(), c.port if c.port in catalog.APART else "USB"))),
                "line": "Lit" + ". You are trying it" * b.trying(id) if lit else "You are trying it" if b.trying(id) else "Its driver was never tried" if own
                        else "Switched off" if b.switchable(id) and not b._switched_on(id) else "Stays off" if blocked(c) else "Not lit" if c.ways else "Can't be lit yet",
                "why": "" if lit or own and not b.trying(id) else b._why_not(id), "lit": lit, "try": own, "trying": b.trying(id), "switch": b.switchable(id), "on": b._switched_on(id),
                "tried": catalog.tried(c), "told": more(c, "about", ""), "warn": warn if own or b.switchable(id) else "", "keeps": keeps, "fix": b._fix() if not lit and not (unlit and held) and (b.trying(id) or b.switchable(id) and b._switched_on(id)) and id in b._fixable() else "",
                "unlit": unlit,
                "after": AFTER.get(b.after(id, c), ""), "ask": id in self.asked,
                "ways": [{"name": "V4 Lighting" if way == catalog.OWN_DRIVER else way, "used": (held and not b.off if unlit else lit) and way == catalog.OWN_DRIVER, "new": way == catalog.OWN_DRIVER and not catalog.tried(c),
                          "line": WAYS.get(way) or (("Its settings only" if unlit else "Its own driver") + ("" if catalog.tried(c) else ". Nobody has tried it on a real one yet"))} for way in c.ways],
                "outputs": self._outputs(id, c), "most": (more(c, "outputs", None) or (0, 0))[1] if own else 0}
        if self.chosen in result:
            self.last = result[self.chosen]
        elif self.chosen and self.last["id"] == self.chosen and self.chosen not in b.entries:  # its place is not given to another one, which could be switched on by mistake
            result[self.chosen] = {**self.last, "line": "Unplugged", "why": "It was unplugged. Plug it in again and all goes on as before.", "lit": False, "try": False, "trying": False,
                                   "switch": False, "warn": "", "told": "", "fix": "", "ask": False, "ways": [], "outputs": [], "twins": 1, "unlit": False}
        return list(result.values())

    def _outputs(self, id, found):
        count = (more(found, "outputs", None) or (0, 0))[0] if untried(found) or self.bridge.trying(id) else 0
        said = self.bridge.store.data.get("lights", {}).get("hid", {}).get("outputs")  # anyone may have edited the file
        said = said.get(id) if isinstance(said, dict) else None
        return [*(n if type(n) is int else 0 for n in (said if isinstance(said, list) else [])), *[0] * count][:count]

    @Property(str, notify=changed)
    def at(self):
        """The one that is open, or the first: the id of a device, "network" or "serial"."""
        ids = [one["id"] for one in self.waiting]
        return self.chosen if self.chosen in (*ids, "network", "serial") else ids[0] if ids else "serial" if self.unchosen else "network"

    @Slot()
    def enter(self):
        """The page is opened. From now on the first device stays the open one, also when it is unplugged."""
        if self.chosen not in (*self.bridge.entries, "network", "serial"):
            self.chosen = ""
        self.chosen, self.removed = self.at, None
        self.changed.emit()

    @Slot(str)
    def open(self, id):
        self.chosen = id
        if id == "serial":
            self._look(self._strips())
        self.changed.emit()

    @Slot(str, bool)
    def attempt(self, id, on):
        """Try the driver of a device that nobody has tried, or stop that."""
        found = self.bridge.entries.get(id)
        if not on:
            self.bridge.switchOn(id, False)
        elif found and untried(found) and not self.bridge.trying(id):
            name = self.bridge._names(id)[-1]
            if not self.bridge.agreed.get(id, id):
                self.bridge.say("It isn't there any more. Plug it in and search again")
                return

            def change(data):
                data.setdefault("lights", {}).setdefault("untried", {})["on"] = [*self.bridge.tried(data), name]
            self.bridge._edit(f"Try {self.bridge.name(id)}", change)

    @Slot(str, bool)
    def answer(self, id, yes):
        """Whether the user sees the colors."""
        if not yes:
            self.bridge.switchOn(id, False)
            self.bridge.say("Switched off again. Nothing more is sent to it.", False)
        elif self.bridge._names(id)[-1] not in self._seen():
            self.bridge._edit("Remember that the colors were seen", lambda data: data.update(seen=[*self._seen(data), self.bridge._names(id)[-1]]))

    @Slot(str, int, str)
    def setOutput(self, id, at, text):
        found = self.bridge.entries[id]
        most, counts = found.outputs[1], self._outputs(id, found)
        if not text.strip().isdecimal() or int(text) > most:
            self.bridge.say(f"Enter 0 to {most} lights")
            return
        counts[at] = int(text)

        def change(data):
            hid = data.setdefault("lights", {}).setdefault("hid", {})
            hid["outputs"] = {**(hid["outputs"] if isinstance(hid.get("outputs"), dict) else {}), id: counts}
        self.bridge._edit(f"Lights on output {at + 1}", change)

    # Lights on the network and over Bluetooth. Every question goes through Lamps, as a process of its own

    @Property("QVariantMap", notify=changed)
    def net(self):
        """What the page shows: `busy` names what is asked for just now, `found` is None before the first search, `form` is the light that is about
        to be added, and `offers` are the lights of a bridge to choose from."""
        lamps = self.bridge.lamps
        return {"busy": self.busy, "searched": self.found is not None, "found": self.found or [], "problem": self.problem, "form": self.form, "offers": self.offers,
                "families": [{**one, "id": id} for id, one in lamps.families.items() if "address" in one["needs"]],
                "added": [{"id": id, "name": self.bridge.name(id), "strip": one.get("kind") == "strip", "kind": lamps.families.get(one["family"], {}).get("name", "")} for id, one in lamps.known.items()],
                "removed": self.removed[0] if self.removed and self.removed[1] else ""}

    def _ask(self, busy, **question):
        if not self.busy:
            self.busy = busy
            self.bridge.say("")
            self.question = self.bridge.lamps.ask(**question)
            self.changed.emit()

    def _leave(self):
        """The form is closed, or another one is opened: what it has asked for must not be added any more."""
        new = self.plan and self.plan.new and not self.plan.strip
        if self.busy in ("add", "choose") or self.busy == "setup" and new:
            self.bridge.lamps.take_back(self.question)
            new = new or self.busy == "add"  # it may have found the strip just before
            self.busy = ""
        if new:
            self.bridge.lamps.ask(do="cancel")
        self.form, self.offers, self.plan, self.behind = {}, [], None, ""

    def _finished(self):
        """It is set up. One behind a monitor is there for the wall, and nothing but the light of the screen brings that there by itself."""
        plan, self.plan = self.plan, None
        self.behind = plan.id if plan and plan.lies == "screen" and not self.plans.wall_lit(self.bridge, plan.id) else ""

    @Property("QVariantMap", notify=changed)
    def beyond(self):
        """What can come next for a strip behind a monitor, or {}."""
        return {"id": self.behind, "name": self.bridge.name(self.behind), "profile": self.plans.BEYOND} if self.behind in (*self.bridge.lamps.known, *self.bridge.serial()) else {}

    @Slot(bool)
    def lightWall(self, on):
        id, self.behind = self.behind, ""
        if on and id and self.plans.light_wall(self.bridge, id):
            self.bridge.say(f"{self.bridge.name(id)} shows {self.plans.BEYOND} now. Its page has the settings.", False)
        self.changed.emit()

    def _answered(self, question, answer):
        if not self.busy or question != self.question:
            return
        self.busy = ""
        if "found" in answer:
            self.found, self.problem = answer["found"], answer.get("problem", "")
        elif question["do"] == "remove":
            self.removed = (self.removed[0], answer.get("removed"))
            self._recount()
        elif question["do"] == "restore":
            self.removed = self.removed if "error" in answer else None
            self._recount()
        elif "choose" in answer:
            self.offers = [{"id": one["id"], "name": one["name"], "added": one["added"]} for one in answer["choose"]]
        elif "setup" in answer:
            self.plan = self.Plan(self.bridge, answer["setup"], True)
        elif question["do"] == "setup" and "added" in answer and not question["new"]:  # it was there before
            if self.plan and self.plan.save():
                self.bridge.say("Saved." + self.plan.dropped, False)
                self._finished()
        elif "added" in answer:
            asked, dropped = {**self.form, **question}, self.plan.dropped if self.plan else ""
            if self.plan:
                self.plan.save()
            self._finished()
            self.form, self.offers = {}, []
            new = answer["added"]
            new = [new] if isinstance(new, str) else new
            self.found = [{**one, "added": True, "ids": [*one.get("ids", ()), *new]} if (one["family"], one["address"]) == (asked["family"], asked["address"]) else one for one in self.found or []]
            apart = self.bridge.start_apart(new)
            self.bridge.say("Added. Now it can be put on the desk or in the room." + (
                f" It is called {self.bridge.name(new[0])} and " + ("has a profile of its own, so that each strip can be set by itself." if apart else "shows the profile of the desk, as your other devices do.") if len(new) == 1 else "") + dropped, False)
        self.changed.emit()

    def _recount(self):
        """What the search found can be added again once it was removed, and not once it was put back."""
        self.found = self.found and [{**one, "added": any(id in self.bridge.lamps.known for id in one["ids"])} if one.get("ids") else one for one in self.found]

    @Slot()
    def search(self):
        self._ask("search", do="search")

    @Slot(str, str, int)
    def fill(self, family, address, port):
        """Show what a light needs before it is added. This asks nobody."""
        self._leave()
        self.forms += 1
        self.form = {**self.bridge.lamps.families[family], "warn": catalog.risk(family)[0], "family": family, "address": address, "port": port, "number": self.forms}
        self.changed.emit()

    @Slot()
    def fillNothing(self):
        self._leave()
        self.changed.emit()

    @Slot(str, "QVariantMap")
    def add(self, address, more):
        """`more`: what the user has entered for this family, all of it text or on and off."""
        numbers = {key: value for key, value in more.items() if key in ("count", "rows", "universe", "length")}
        if any(not str(value).strip().isdecimal() for value in numbers.values()):
            self.bridge.say("Enter whole numbers")
        elif self.form and not address.strip() and "address" in self.form["needs"]:
            self.bridge.say("Enter its address")
        elif self.form:
            port = self.form["port"] if address == self.form["address"] else 0
            self._ask("add", do="add", setup=True, family=self.form["family"], address=address.strip(), **({"port": port} if port else {}),
                      **{**more, **{key: int(value) for key, value in numbers.items()}})
            self.form = {**self.form, "address": address.strip(), "port": port}

    @Slot("QStringList")
    def choose(self, ids):
        self._ask("choose", do="choose", family=self.form["family"], address=self.form["address"], ids=list(ids), **({"port": self.form["port"]} if self.form["port"] else {}))

    @Slot(str)
    def show(self, id):
        self._ask("test", do="test", id=id)

    # A strip is set up: before it is lit for the first time, or later from the list of what was added

    @Property("QVariantMap", notify=changed)
    def setup(self):
        return self.plan.shown(self.busy) if self.plan else {}

    @Slot(str, str)
    def tell(self, key, text):
        """One answer about the strip, see Plan.tell()."""
        if self.plan:
            self.bridge.say("")
            self.plan.tell(key, text)
            self.changed.emit()

    @Slot(str)
    def left(self, key):
        """A field of it was left."""
        if self.plan:
            self.plan.left(key)
            self.changed.emit()

    @Slot(int)
    def go(self, step):
        if self.plan:
            self.bridge.say("")
            self.plan.go(step)
            self.changed.emit()

    @Slot()
    def showColors(self):
        """Red, green and blue on the strip, in the order that is chosen by now. A new one is lit by the helper for these seconds, and only
        once it is known what feeds it."""
        plan = self.plan
        if problem := plan.missing(tested=True):
            self.bridge.say(problem)
            return
        plan.tested, plan.seen = plan.order, ""
        self._ask("test", do="test", id=plan.id, **({**plan.said(), "order": plan.order} if plan.new else {"order": plan.order}))

    @Slot()
    def showLast(self):
        """Only the last LED, by the number that was entered: nobody can count them, but anyone sees whether that is the end of the strip."""
        plan = self.plan
        if problem := plan.missing(tested=True) or (plan.shown("")["unsaved"] and "Save the new number first, then light the last LED"):
            self.bridge.say(problem)
        else:
            self._ask("last", do="test", id=plan.id, last=True, **(plan.said() if plan.new else {}))

    @Slot(str)
    def change(self, id):
        """Set up a strip of the network or of Bluetooth again."""
        self._leave()
        self.plan = self.Plan(self.bridge, self.bridge.lamps.known[id], False)
        self.changed.emit()

    @Slot()
    def finish(self):
        """All is said. Only this adds a strip."""
        plan = self.plan
        if not plan.go(len(self.plans.STEPS)):
            self.bridge.say("")
            self.changed.emit()
        elif plan.strip:
            self._save_strip(plan)
        else:
            self._ask("setup", do="setup", id=plan.id, new=plan.new, **plan.said())

    @Slot(str)
    def remove(self, id):
        if not self.busy:
            self.removed = self.bridge.name(id), None
        self._ask("remove", do="remove", id=id)

    @Slot()
    def putBack(self):
        """The light that was removed last, as it was. Undo can't do it, as it is not in looks.json."""
        if self.removed and self.removed[1]:
            self._ask("restore", do="restore", **self.removed[1])

    # Strips on a serial port. Which ports there are is read from the system; none is opened here, and none by the service before a strip is on

    def _strips(self, data=None):
        found = (data or self.bridge.store.data).get("lights", {}).get("serial", {}).get("strips")
        return [one for one in found if isinstance(one, dict)] if isinstance(found, list) else []

    def _id(self, strip):
        """The id of its light: its own, or in entries of earlier versions that of the port."""
        return str(strip.get("id") or next((one["light"] for one in (self.ports or {"ports": []})["ports"] if one["id"] == strip.get("port")), strip.get("port")))

    def _name(self, strip):
        return self.bridge.named(self._id(strip)) or str(strip.get("name") or "LED strip")

    canSerial = Property(bool, lambda self: sys.platform != "win32", constant=True)

    @Property("QVariantMap", notify=changed)
    def serial(self):
        there, strips = self.ports or {"ports": [], "speeds": []}, self._strips()
        names, used, lit = {one["id"]: one["name"] for one in there["ports"]}, {one.get("port") for one in strips}, self.bridge._lit()

        def state(strip, id):
            return lit[id]["state"] if id in lit else "" if strip.get("on") is not True else self.bridge._told(id) or ("Not lit" if strip.get("port") in names else "")
        return {"ports": [one for one in there["ports"] if one["id"] not in used], "speeds": [str(speed) for speed in there["speeds"]],
                "free": [one for one in there["ports"] if one["id"] in self.free],
                "strips": [{"name": self._name(one), "on": one.get("on") is True, "about": f"{one.get('count')} lights, {names.get(one.get('port'), 'not plugged in' if at not in self.unchosen else 'its port has to be chosen again')}",
                            "again": at in self.unchosen, "greets": one.get("greets") is True, "says": one.get("protocol") == "adalight",
                            "state": "" if at in self.unchosen else state(one, self._id(one))} for at, one in enumerate(strips)]}

    def _known(self, id):
        """Whether a light has a place, a profile or anything else of its own."""
        return f'"{id}"' in json.dumps({**self.bridge.store.data, "lights": None})

    def _choose(self, strip, port, others):
        """`strip` with this port, or None after saying what is wrong."""
        self._look(self._strips())
        problem = ("choose its port" if not port else "nothing is on that port any more" if port not in [one["id"] for one in (self.ports or {"ports": []})["ports"]]
                   else catalog.serial_problem({**strip, "port": port}))
        if problem:
            self.bridge.say(problem[0].upper() + problem[1:])
            return None
        return catalog.serial_choose(strip, port, others, self._known)

    @Slot(str, str, str, str, str, bool)
    def describeStrip(self, port, protocol, speed, count, name, greets):
        """The port and what is behind it are chosen: now the rest is asked. Nothing is saved, so nobody opens the port."""
        strip = self._choose({"on": True, "protocol": protocol, "speed": int(speed) if speed.isdecimal() else 0, "count": int(count) if count.strip().isdecimal() else 0,
                              "name": name.strip()[:60] or "LED strip", **({"greets": True} if greets and protocol == "adalight" else {})}, port, self._strips())
        if strip:
            self._leave()
            self._plan_strip(strip, None)

    def _plan_strip(self, strip, at):
        name = next((one["name"] for one in (self.ports or {"ports": []})["ports"] if one["id"] == strip.get("port")), "not plugged in")
        one = {"id": self._id(strip), "name": str(strip.get("name") or "LED strip"), "count": strip.get("count"), "length": strip.get("length") or 1000, "measured": "length" in strip,
               "supply": power.checked(strip), "chipset": strip.get("chipset"), "order": strip.get("order"), "asks": ["chipset", "supply", "order"],
               "facts": [["Port", name, "the system"], ["Speaks", str(strip.get("protocol")), "you"], ["LEDs", str(strip.get("count")), "you"]]}
        self.plan = self.Plan(self.bridge, one, at is None, strip, at)
        self.changed.emit()

    @Slot(str)
    def describe(self, id):
        """Set up a strip that is there already, from its page or its card."""
        at = next((at for at, one in enumerate(self._strips()) if self._id(one) == id), None)
        self.chosen = "network" if at is None else "serial"
        if at is not None:
            self.changeStrip(at)
        elif id in self.bridge.lamps.known:
            self.change(id)

    @Slot(int)
    def changeStrip(self, at):
        """Set up a strip on a serial port again."""
        self._leave()
        self._plan_strip(dict(self._strips()[at]), at)

    def _save_strip(self, plan):
        """Only this lets the service open the port of a new one."""
        strip = {**{key: value for key, value in plan.strip.items() if key not in ("length", "chipset", "order", *power.ANSWERS)}, **plan.said()}
        if plan.new:
            strip = self._choose({**strip, "name": plan.name}, strip["port"], self._strips())
            if not strip:
                return
            plan.id = strip["id"]

        def change(data):
            if plan.new:
                data.setdefault("lights", {}).setdefault("serial", {}).update(strips=[*self._strips(data), strip])
            else:
                entry = self._strips(data)[plan.at]
                entry.clear(), entry.update(strip)
        if plan.save(change):
            self._finished()
            self.bridge.say(("Added." if plan.new else "Saved.") + plan.dropped, False)
            self.changed.emit()

    @Slot(int, str)
    def chooseStrip(self, at, port):
        """The same strip on this port. All else stays as it is, see choose() of the driver."""
        strips = self._strips()
        strip = self._choose(strips[at], port, [one for n, one in enumerate(strips) if n != at])
        if strip:
            self.bridge._edit(f"Choose the port of {self._name(strip)}", lambda data: self._strips(data)[at].update(strip))

    @Slot(int, bool)
    def greetStrip(self, at, on):
        self.bridge._edit(f"Let {self._name(self._strips()[at])} say first that it is a light strip" if on else f"Light {self._name(self._strips()[at])} without asking",
                          lambda data: self._strips(data)[at].update(greets=on))

    @Slot(int, bool)
    def switchStrip(self, at, on):
        self.bridge._edit(f"Switch {self.serial['strips'][at]['name']} {'on' if on else 'off'}", lambda data: self._strips(data)[at].update(on=on))

    @Slot(int)
    def removeStrip(self, at):
        self.bridge._edit(f"Remove {self.serial['strips'][at]['name']}", lambda data: data["lights"]["serial"].update(strips=[one for n, one in enumerate(self._strips(data)) if n != at]))
