"""What the Profiles page shows and can do, under the name `P`: the user's profiles, and ready-made ones to take."""
import functools
import hashlib
import json
import re
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from ..core import dials, looks, pictures, regions, settings, vendor_profiles
from ..core.store import read_looks
from ..engine import native, samples
from . import keycaps, kinds, wonders

NEW = [{"pattern": "sync", "colors": [0xFFDF9E]}]


def layers_of(sample):
    return sample["look"].get("layers") or [sample["look"]]


def plain(layers):
    """The layers without their numbers and what is as usual anyway, to see which show the same."""
    result = []
    for layer in layers:
        pattern = native.patterns().get(layer["pattern"])
        usual = {name: p.default for name, p in pattern.parameters.items()} if pattern else {}
        if layer["pattern"] == "sync" and len(layer.get("colors", ())) == 1:  # one color has no pace
            usual["seconds"] = layer.get("seconds")
        result.append({key: value for key, value in layer.items() if key != "id" and usual.get(key, ...) != value})
    return result


ROOMY = "Music behind the monitor", "Music on the whole desk"   # their pictures show a desk with a monitor and strips, as a keyboard shows little or nothing of them
ORDER = "Wonders", "Screen savers", looks.AMBIENT, *ROOMY, "Screen", "Scenes", "Simulated", "Games", "Pointer", "Nature", "Strips", "Music", "Typing", "Gaming", "Vivid", "Calm", "Focus", "Seasonal", "Retro", "Classic"  # of the ready-made ones: what shows most comes first


class Profiles(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.small = bridge, {}  # small: {name of a picture: [what draws it, its time in seconds]}
        bridge.changed.connect(self.changed)

    data = property(lambda self: self.bridge.store.data)

    @Property("QVariantList", notify=changed)
    def mine(self):
        """Those of single devices come last, with whose they are."""
        single = looks.singles(self.data)
        return [{"name": l["name"], "what": f"look/{l['name']}", "category": l["category"],
                 "favorite": l["favorite"], "on": l["name"] == self.bridge.current, "about": "The list at the top and the arrows beside it leave it out" if l["name"] in single else "",
                 "note": l.get("vendor_note") or ("One of your favorites" if l["favorite"] else f"Only for {self.bridge.name(single[l['name']])}" if l["name"] in single else "Comes by itself" if "when" in l else "")}
                for l in sorted(looks.in_order(self.data), key=lambda l: l["name"] in single)]

    @Property("QVariantList", notify=changed)
    def sources(self):
        in_use = {look["category"] for look in self.data["looks"]}
        return [source for source in vendor_profiles.VENDORS if source in in_use]

    @Property("QVariantList", notify=changed)
    def ready(self):
        found, mine = [], [(look, plain(look["layers"])) for look in self.data["looks"]]
        order = self.categories
        for sample in sorted(samples.SAMPLES, key=lambda s: order.index(s["category"])):
            look = self._taken(sample, mine)
            found.append({"name": sample["name"], "what": f"sample/{sample['name']}", "category": sample["category"], "on": bool(look) and look["name"] == self.bridge.current,
                          "note": sample["category"] + (", already one of yours" if look else "") + (", uses all your lights" if sample.get("whole_desk") else ""), "about": sample.get("about", ""), "picture": self._small(layers_of(sample)) if sample["category"] in ROOMY else ""})
        return found

    # Kinds of ambient light, see engine/kinds.py

    @Property("QVariantList", notify=changed)
    def ambient(self):
        """The ready-made kinds, and after them those that the user made from one."""
        mine, wanted, known = [(look, plain(look["layers"])) for look in self.data["looks"]], [s for s in samples.SAMPLES if s["category"] == looks.AMBIENT], []
        found = []
        for sample in wanted:
            look = self._taken(sample, mine)
            known.append(look["name"] if look else "")
            found.append({"name": sample["name"], "picture": self._small(layers_of(sample)), "about": sample["about"], "own": False, "on": bool(look) and look["name"] == self.bridge.current})
        found += [{"name": look["name"], "picture": self._small(look["layers"]), "about": "Yours. Change it in the Studio, or give it another name at the right.", "own": True, "on": look["name"] == self.bridge.current}
                        for look, _ in mine if look["category"] == looks.AMBIENT and look["name"] not in known]
        ready = {self._small(layers_of(sample)) for sample in samples.SAMPLES if sample["category"] in ROOMY}
        for name in self.small.keys() - {one["picture"] for one in found} - ready:  # each has an engine of its own
            del self.small[name], self.bridge.pictures.images[name]
        return found

    def _small(self, layers):
        """The name under which QML gets the picture of these layers on a made-up desk. It is drawn when it is first looked at."""
        name = "kind" + hashlib.sha1(json.dumps(plain(layers), sort_keys=True).encode()).hexdigest()[:12]
        if name not in self.small:
            self.small[name] = [functools.partial(kinds.Small, layers, True), 0.]
            self.bridge.pictures.images[name] = functools.partial(self._draw, name)
        return name

    def _draw(self, name, steps=12):
        """The first picture, some steps after the beginning: until then a slow light is not there yet."""
        one = self.small[name]
        if isinstance(one[0], functools.partial):
            one[0] = one[0]()
        for _ in range(steps):
            one[1] += .08
            colors = one[0].shown(one[1])
        return keycaps.image(kinds.drawn(*colors))

    @Slot(str)
    def moveOn(self, name):
        """The next picture of one that the pointer rests on."""
        if name in self.small:
            self.bridge.pictures.images[name] = self._draw(name, 1)

    before = Property(str, lambda self: (looks.find(self.data, self.data["showing"].get("before")) or {"name": ""})["name"], notify=changed)
    isAmbient = Property(bool, lambda self: (looks.find(self.data, self.bridge.current) or {}).get("category") == looks.AMBIENT, notify=changed)

    @Slot()
    def back(self):
        """The profile that showed before the first kind of ambient light."""
        if self.before:
            self.bridge.show(self.before)

    @Slot()
    def own(self):
        """A copy of the kind that shows, in the same list, to change."""
        def change(data, look):
            name = looks.duplicate(data, look["name"])
            looks.find(data, name)["category"] = looks.AMBIENT
            self._show_copy(data, looks.rename(data, name, looks.free_name([one["name"] for one in data["looks"] if one["name"] != name], f"My {look['name'].removeprefix('My ')}"[:settings.NAME_LENGTH])))
        self._change(f"{self.bridge.current} as one of your own", change)

    categories = Property("QVariantList", lambda self: sorted(dict.fromkeys(s["category"] for s in samples.SAMPLES), key=lambda c: ORDER.index(c) if c in ORDER else len(ORDER)), constant=True)

    @Property(int, notify=changed)
    def number(self):
        """In D.shapes, the device that shows them in small."""
        return next((i for i, id in enumerate(self.bridge.devices) if id == self.bridge.face()), 0)

    def _taken(self, sample, mine=None):
        """The user's profile that is this sample, unchanged. `mine` spares the work if all are asked for."""
        wanted = plain(layers_of(sample))
        return next((look for look, layers in mine or [(l, plain(l["layers"])) for l in self.data["looks"]] if layers == wanted), None)

    @Property("QVariantMap", notify=changed)
    def one(self):
        """The profile that shows now."""
        look = looks.find(self.data, self.bridge.current)
        if not look:
            return {}
        group = self._group(self.data, look)
        alone = [self.bridge.name(id) for id, entry in self.data["devices"].items() if entry["mode"] == "own" and entry["look"].casefold() == look["name"].casefold() and id in self.bridge.devices]
        apps = [app for app, rule in self.data["rules"].items() if look["name"].casefold() in {str(name).casefold() for name in (rule.get("look"), *rule.get("devices", {}).values())}]
        whole = "Uses all your lights. One that you set on its own afterwards leaves it. " if look.get("whole_desk") else ""
        return {"name": look["name"], "changed": looks.changed(look), "favorite": look["favorite"], "tempo": round(look["tempo"] * 100), "first": group[0] == look["name"], "last": group[-1] == look["name"],
                "single": len(self.data["looks"]) == 1, "layers": len(look["layers"]), "wonder": wonders.told(look),
                "used": whole + (f"Shown by {', '.join(alone)} also on its own. " if alone else "") + (f"Used by {len(apps)} app rule{'s' * (len(apps) != 1)}." if apps else "")}

    @staticmethod
    def _group(data, look):
        """The names among which it can be moved, see mine()."""
        single = looks.singles(data)
        return [l["name"] for l in looks.in_order(data) if l["favorite"] == look["favorite"] and (l["name"] in single) == (look["name"] in single)]

    def _change(self, text, change, drag=None):
        """`change` gets the data and the profile that shows."""
        name = self.bridge.current
        return self.bridge._edit(text, lambda data: change(data, looks.find(data, name)), drag)

    @Slot(str)
    def take(self, name):
        """Show a ready-made profile. The first time it becomes one of the user's own."""
        sample = next(s for s in samples.SAMPLES if s["name"] == name)
        known, whole = self._taken(sample), sample.get("whole_desk") is True
        if known and (not whole or known.get("whole_desk") is True):
            self.bridge.show(known["name"])
            return

        def change(data):
            before, new = data["showing"]["look"], known["name"] if known else looks.add(data, name, layers_of(sample), sample["category"])
            if not known:
                looks.find(data, new)["tried"] = True  # another one that was only looked at makes room for it
            if whole:
                looks.find(data, new)["whole_desk"] = True
            looks.show(data, new)
            looks.tidy(data, before)
        self.bridge._edit(f"Take {name}", change)

    @Slot()
    def new(self):
        self.bridge._edit("New profile", lambda data: looks.show(data, looks.add(data, "New profile", NEW)))

    @Slot(str)
    def rename(self, name):
        self._change("Rename the profile", lambda data, look: looks.rename(data, look["name"], name))

    @Slot(bool)
    def star(self, on):
        self._change("Favorite" if on else "No favorite any more", lambda _, look: look.update(favorite=on))

    @Property("QVariantMap", notify=changed)
    def ambient_dials(self):
        """How bright and how quick the ambient light that shows is, in percent, and how much of it each place gets that has lights. {"shows": False} for other profiles."""
        look = looks.find(self.data, self.bridge.current)
        if not look or look["category"] != "Ambient" and not any(layer["pattern"] in dials.OWN for layer in look["layers"]):
            return {"shows": False}
        found, there = dials.dials(look["layers"]), self.bridge.regions_lights()
        return {"shows": True, "light": round(found["light"] * 100), "follows": any(layer["pattern"] == "screen" for layer in look["layers"]), "paced": found["speed"] is not None, "speed": round((found["speed"] or 0) * 100),
                "timed": any(layer["pattern"] not in ("screen", "sync", "map", "day", *dials.HEARS) or layer["pattern"] not in dials.HEARS and len(layer.get("colors", ())) > 1 and "signal" not in layer for layer in look["layers"] if layer["pattern"] != "map"),
                "places": [{"name": place, "label": regions.PLACES[place], "part": round(part * 100)} for place, part in found["places"].items() if there.get(("place", place))]}

    @Slot(str, float, str)
    def turn(self, what, percent, drag):
        """Brightness, speed or the share of a place, see dials()."""
        self._change("Ambient light", lambda _, look: dials.turn(look["layers"], what, min(max(percent / 100, 0), 1)), drag)

    @Slot(int, str)
    def setTempo(self, percent, drag):
        self._change("Tempo", lambda _, look: look.update(tempo=percent / 100), drag)

    @Slot()
    def reset(self):
        """Its effects and tempo as before the first change."""
        self._change(f"Reset {self.bridge.current}", lambda data, look: looks.reset(data, look["name"]))

    @Slot()
    def copy(self):
        self._change("Copy the profile", lambda data, look: self._show_copy(data, looks.duplicate(data, look["name"])))

    def _show_copy(self, data, name):
        """A copy goes to the same lights: one that left the profile stays on its own."""
        apart = data["showing"].get("apart")
        looks.show(data, name)
        data["showing"].update({"apart": apart} if apart else {})

    @Slot()
    def remove(self):
        name = self.bridge.current
        alone = [self.bridge.name(id) for id, entry in self.data["devices"].items() if entry["mode"] == "own" and entry["look"].casefold() == name.casefold() and id in self.bridge.devices]
        if self._change(f"Delete {name}", lambda data, look: looks.delete(data, look["name"])):
            self.bridge.say(f"{name} is deleted. Undo brings it back." + (f" {', '.join(alone)} now with the desk again." if alone else ""), False)

    @Slot(int)
    def move(self, by):
        """One place earlier or later, among the favorites or among the others."""
        def change(data, look):
            group = self._group(data, look)
            to = group.index(look["name"]) + by
            if 0 <= to < len(group):
                a, b = ([l["name"] for l in data["looks"]].index(name) for name in (look["name"], group[to]))
                data["looks"][a], data["looks"][b] = data["looks"][b], data["looks"][a]
        self._change("Order of the profiles", change)

    # Files

    @Property(str, notify=changed)
    def fileName(self):
        return re.sub(r"[^\w -]", "_", self.bridge.current) + ".json"

    @Slot(QUrl)
    def save(self, url):
        name = self.bridge.current
        try:
            file = looks.exported(self.data, [name])
            settings.write(url.toLocalFile(), json.dumps({**file, **pictures.carried(file["looks"])}, indent=1, ensure_ascii=False))
        except (OSError, ValueError) as error:
            self.bridge.say(f"Could not save: {getattr(error, 'strerror', None) or error}")
            return
        self.bridge.say(f"Saved {name}", trouble=False)

    @Slot()
    def refreshVendors(self):
        try:
            counts, notes = vendor_profiles.import_local(self.bridge.store)
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.bridge.say(f"Could not refresh vendor profiles: {error}")
            return
        self.bridge._apply()
        self.bridge.say(self._vendor_message(counts, notes), trouble=bool(notes))

    @staticmethod
    def _vendor_message(counts, notes):
        added, updated, kept = (len(group) for group in counts)
        message = f"Vendor profiles: {added} added, {updated} updated, {kept} edited looks kept."
        return message + (" " + " ".join(notes) if notes else "")

    @Slot(QUrl)
    def load(self, url):
        path = Path(url.toLocalFile())
        if path.suffix.casefold() == ".chromaeffects":
            try:
                counts, notes = vendor_profiles.import_chroma(self.bridge.store, path)
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.bridge.say(f"Could not load Chroma profiles: {error}")
                return
            self.bridge._apply()
            self.bridge.say(self._vendor_message(counts, notes), trouble=bool(notes))
            return
        try:
            found, problems = read_looks(path)
            missing = pictures.bring(json.loads(path.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError) as error:
            self.bridge.say(f"Could not load: {getattr(error, 'strerror', None) or error}".replace("looks", "profiles"))
            return
        if found and self.bridge._edit(f"Load {len(found)} profile{'s' * (len(found) != 1)}", lambda data: looks.show(data, looks.bring_in(data, found)[0])) and not problems:
            self.bridge.say(f"Loaded {', '.join(l['name'] for l in found[:3])}" + (f" and {len(found) - 3} more" if len(found) > 3 else ""), trouble=False)
            if missing:
                self.bridge.say("A picture of this profile is not in the file. Choose it again on the Desk page.")
        elif problems or not found:
            self.bridge.say("Damaged and left out: " + ", ".join(problems) if problems else "There are no profiles in this file.")
