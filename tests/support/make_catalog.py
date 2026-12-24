#!/usr/bin/env python3
"""Writes v4/devices/products/others.json: which USB devices OpenRGB and OpenRazer know. Run by hand when they have a new version.

    python3 -I tests/support/make_catalog.py OPENRGB_FOLDER OPENRAZER_FOLDER [OPENRAZER_COMMIT]

The commit is needed if the folder is not a clone.

It is here and not in the app because only a developer runs it, with the sources of both projects at hand. It reads them
as text and runs nothing of them. Only facts are taken: ids, names, kinds and where the lights are reached. No code.
A value that can't be read stops it, so that nothing is guessed. tests/catalog_check.py counts the result in other ways.
"""
import ast
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from functools import lru_cache, partial
from pathlib import Path

OUTPUT = Path(__file__).resolve().parents[2] / "v4/devices/products/others.json"
KINDS = {"LEDSTRIP": "strip", "MOUSEMAT": "mousepad", "HEADSET_STAND": "headset stand"}  # others keep OpenRGB's word
# For devices whose kind OpenRGB only learns from the device itself: words in the name, the first that fits.
WORDS = (("mousepad", r"mouse ?(pad|mat)|powerplay mat|corsair mm\d|bloody mp"), ("receiver", r"receiver|dongle"), ("headset stand", r"st100"), ("headset", r"headset"),
         ("speaker", r"speaker"), ("motherboard", r"motherboard"), ("laptop", r"lenovo legion"), ("strip", r"light ?bar|strip"),
         ("keyboard", r"keyboard|corsair (k\d|strafe)"),
         ("mouse", r"mouse|corsair (m\d|scimitar|sabre|glaive|harpoon|nightsword|ironclaw)|bloody w\d"))
# Numbers that many products share, so that having one says little: from the USB id list, and Linux's hid-ids.h for 04d8:00df.
SHARED = {"1a86:7523": "a CH340 serial converter", "04d8:00df": "an MCP2200 serial converter", "0483:5750": "a chip of STMicroelectronics",
          "05ac:024f": "an Apple keyboard", "05ac:0256": "an Apple keyboard",
          **dict.fromkeys(("0bda:9201", "0bda:9209", "0bda:9210", "0bda:9220"), "a Realtek chip for SSD cases")}
# Names start with the maker, but not these: they start with a chip, a product, or a maker of two words.
MAKERS = {"Lian": "Lian Li", "Cooler": "Cooler Master", "Turtle": "Turtle Beach", "Red": "Red Square", "Attack": "Attack Shark",
          "Dark": "Dark Project", "Fractal": "Fractal Design", "Dream": "Dream Cheeky", "Raspberry": "Raspberry Pi", "Das": "Das Keyboard",
          "Asus": "ASUS", "CLEVO": "Clevo", "SRGBMods": "SRGBmods", "AcerNitroHidKeyboardController": "Acer",
          **dict.fromkeys(("Anne", "BlinkyTape", "HID", "JPU", "N5312A", "Np93", "Prism8", "RTL9201", "RTL9209", "RTL9210", "RTL9220"), "")}


# OpenRGB

def bare(text):
    """C++ without comments and with whole lines."""
    text = text.replace("\r", "").replace("\\\n", " ")
    return re.sub(r'("(?:\\.|[^"\\\n])*")|/\*.*?\*/|//[^\n]*', lambda match: match[1] or " ", text, flags=re.S)


def branch(text, system):
    """What is left after #if for one system. Everything else that a condition may ask for counts as not defined."""
    lines, open_ = [], []  # open_: [whether these lines count, whether one of the branches did]
    for line in text.split("\n"):
        match = re.match(r"\s*#\s*(ifdef|ifndef|if|elif|else|endif)\b(.*)", line)
        if not match:
            if all(counts for counts, _ in open_):
                lines.append(line)
            continue
        word, condition = match.groups()
        true = (system in re.findall(r"\w+", condition)) != (word == "ifndef" or "!" in condition)
        if word.startswith("if"):
            open_.append([true, true])
        elif word == "endif":
            open_.pop()
        else:
            open_[-1] = [(word == "else" or true) and not open_[-1][1], open_[-1][1] or true]
    return "\n".join(lines)


class OpenRGB:
    def __init__(self, folder):
        self.texts = {path: bare(path.read_text(errors="replace")) for path in sorted((folder / "Controllers").rglob("*"))
                      if path.suffix in (".cpp", ".h")}
        self.named, self.functions, self.classes = defaultdict(list), defaultdict(list), defaultdict(set)
        for path, text in self.texts.items():
            self.named[path.name].append(path)
            if path.suffix == ".cpp":
                for match in re.finditer(r"^[\w:<>*& ]+?\b(\w+)\s*\([^;{}]*\)\s*\{", text, re.M):
                    if match[1] not in ("if", "for", "while", "switch"):
                        self.functions[match[1]].append((path, text[match.end():text.find("\n}", match.end())]))
                for name in re.findall(r"^(RGBController_\w+)::\1\s*\(", text, re.M):
                    self.classes[name].add(path)

    @lru_cache(maxsize=None)
    def reach(self, path):
        """The file and all that it includes, in the order of including."""
        found, todo = [], [path]
        while todo:
            path = todo.pop(0)
            if path in found:
                continue
            found.append(path)
            for name in re.findall(r'#\s*include\s*"([^"]+)"', self.texts[path]):
                same = self.named.get(Path(name).name, [])
                todo += [other for other in same if other.parent == path.parent] or same
        return found

    @lru_cache(maxsize=None)
    def value(self, word, path):
        """What a word in the source stands for: a number, a text, or None for "any"."""
        if word.startswith('"'):
            return word[1:-1]
        if re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", word):
            return int(word, 16 if word[1:2] in "xX" and len(word) > 1 else 8 if word.startswith("0") else 10)
        if re.fullmatch(r"HID_\w+_ANY", word):
            return None
        if word.startswith("HID_API_BUS_"):
            return word[12:].lower()
        found = {match.strip().strip("()").strip() for near in self.reach(path)
                 for match in re.findall(rf"(?:#\s*define\s+{word}\s+|\b{word}\s*=\s*)([^\n,;}}/]+)", self.texts[near])}
        values = {self.value(one, path) for one in found}
        if len(values) != 1:
            raise SystemExit(f"{path.name}: {word} is {values or 'not explained'}")
        return values.pop()

    @lru_cache(maxsize=None)
    def lights(self, function):
        """The files of the RGBController classes that a detector makes, itself or through others in its file."""
        done, files, todo = set(), set(), list(self.functions[function])
        while todo:
            path, text = todo.pop()
            if (path, text) in done:
                continue
            done.add((path, text))
            files |= {file for made in re.findall(r"new\s+(RGBController_\w+)", text) for file in self.classes[made]}
            todo += [(other, body) for word in set(re.findall(r"\b(\w+)\s*\(", text)) if word in self.functions
                     for other, body in self.functions[word] if other == path]
        return files

    def kind(self, files, name, path=None, product=""):
        """A table that names the product id, then the classes if they agree, then words in the name. Otherwise ""."""
        found = {word for file in path.parent.rglob("*.cpp") for word in
                 re.findall(rf"\b{product}\s*,\s*DEVICE_TYPE_(\w+)", self.texts[file])} if product else set()
        if len(found) != 1:
            found = {word for file in files for line in re.findall(r"^\s*(?:this->)?type\s*=[^;]*;", self.texts[file], re.M)
                     for word in re.findall(r"DEVICE_TYPE_(\w+)", line)}
        if len(found) == 1 and found != {"UNKNOWN"}:
            word = found.pop()
            return KINDS.get(word, word.lower())
        return next((kind for kind, words in WORDS if re.search(words, name, re.I)), "")

    def draws(self, files):
        """Whether there is a "Direct" mode, the only one that V4 Lighting uses. Yes if the classes were not found."""
        near = {other.with_suffix(".cpp") for file in files for other in self.reach(file) if other.name.startswith("RGBController_")}
        near |= {other for file in files for other in file.parent.glob("*.cpp") if not other.name.startswith("RGBController_")}
        return not files or any('"Direct"' in self.texts.get(file, "") for file in near)

    def devices(self):
        """(id, name, kind, how it is reached, whether it can be drawn on, computers it is limited to)"""
        found, rules = {}, []
        for path, text in self.texts.items():
            if "REGISTER_" not in text:
                continue
            for system in ("__linux__", "_WIN32"):
                for match in re.finditer(r"^\s*REGISTER_(HID(?:_WRAPPED)?|USB_SERIAL|WOOTING)_DETECTOR_?(\w*)\s*\((.*?)\)\s*;",
                                         branch(text, system), re.M):
                    found[(path, *match.groups())] = None  # a dict keeps the order
            for name, vendor, product in re.findall(r'REGISTER_CUSTOM_UDEV_RULE\(\w+,\s*"([^"]+)".*?idVendor\}==\\"(\w{4})\\"[^\n]*?'
                                                    r'idProduct\}==\\"(\w{4})\\"', text):
                rules.append((path, name, f"{vendor}:{product}".lower()))
            pairs = re.findall(r"idVendor\s*==\s*(\w+)\s*&&\s*\w+\.idProduct\s*==\s*(\w+)", text)
            names = re.findall(r'^REGISTER_DETECTOR\(\s*"([^"]+)"', text, re.M)
            if len(pairs) == len(names) == 1:
                rules.append((path, names[0], "{:04x}:{:04x}".format(*(self.value(word, path) for word in pairs[0]))))
        self.registrations = len(found)
        for path, family, form, arguments in found:
            words = [word.strip() for word in re.findall(r'"(?:\\.|[^"])*"|[^,]+', arguments) if word.strip()]
            if family == "WOOTING":
                words.insert(1, "DetectWootingControllers")
            if form.endswith("ONLY"):
                self.standard = [self.value(word, path) for word in words[2:]]  # any device with this usage page
                continue
            name, vendor, product, *places = (self.value(word, path) for word in (words[0], *words[2:]))
            limits = {letter: value for letter, value in zip(form.replace("_", ""), places)}
            place = "serial" if family == "USB_SERIAL" else limits["B"] if "B" in limits else "/".join(
                "*" if limits.get(letter) is None else f"{limits[letter]:x}" for letter in "IPU") if limits else ""
            files = self.lights(words[1])
            models = {model for file, text in self.functions.get(words[1], ()) if "Laptop" in words[1]
                      for model in re.findall(r'"Micro-Star International Co., Ltd\.",\s*"([^"]+)"', self.texts[file])}
            for number in [None] if product is None else [product | bit for bit in range(3)] if family == "WOOTING" else [product]:
                yield (f"{vendor:04x}:{'*' if number is None else format(number, '04x')}", name,
                       self.kind(files, name, path, words[3]), place, self.draws(files), sorted(models))
        for path, name, number in rules:
            files = {file for file in path.parent.rglob("RGBController_*.cpp")}
            yield number, name, self.kind(files, name), "rule", self.draws(files), []


# OpenRazer

def hardware(folder):
    """(file, class, function that reads an attribute of it) for each device in OpenRazer's service"""
    for path in sorted((folder / "daemon/openrazer_daemon/hardware").glob("*.py")):
        classes = {node.name: node for node in ast.parse(path.read_text()).body if isinstance(node, ast.ClassDef)}

        def attribute(name, key):
            node = classes.get(name)
            if not node:
                return None
            for line in node.body:
                if isinstance(line, ast.Assign) and line.targets[0].id == key:
                    return read(line.value)
            return next((value for base in node.bases if (value := attribute(base.id, key)) is not None), None)

        def read(node):
            if isinstance(node, ast.BinOp):
                return read(node.left) + read(node.right)
            return attribute(node.value.id, node.attr) if isinstance(node, ast.Attribute) else ast.literal_eval(node)

        for name in classes:
            if attribute(name, "USB_PID") is not None:  # otherwise a base of others
                yield path, name, partial(attribute, name)


def openrazer(folder):
    """(id, name, kind, "" or how little it can do)"""
    names = {number.lower(): name for name, number in
             re.findall(r"^\| *(.*?) *\| *(1532:[0-9A-Fa-f]{4}) *\|", (folder / "README.md").read_text(), re.M)}
    lighting, drawn = set(), set()  # functions that do something with lights, and those that backends/openrazer.py can use
    colors = {"setStatic", "setLogoStatic", "setScrollStatic", "setBacklightStatic"}
    for path in (folder / "daemon/openrazer_daemon/dbus_services/dbus_methods").glob("*.py"):
        for part, method, function in re.findall(r"^@endpoint\('([\w.]+)', '(\w+)'.*?\)\n(?:@.*\n)*def (\w+)", path.read_text(), re.M):
            if part.startswith("razer.device.lighting"):
                lighting.add(function)
                if method in colors and not part.endswith("bw2013"):
                    drawn.add(function)
    for *_, attribute in hardware(folder):
        number, methods = f"{attribute('USB_VID'):04x}:{attribute('USB_PID'):04x}", set(attribute("METHODS"))
        kind = next(method[16:] for method in methods if method.startswith("get_device_type_"))
        able = "" if attribute("HAS_MATRIX") or methods & drawn else "effects" if {
            method for method in methods & lighting if method.startswith(("set", "bw_set"))} else "dark"
        yield number, names.get(number, ""), {"mousemat": "mousepad", "core": "accessory"}.get(kind, kind), able


def version(folder):
    run = subprocess.run(["git", "-C", folder, "log", "-1", "--format=%H %cs"], capture_output=True, text=True)
    return run.stdout.strip() if run.returncode == 0 and (folder / ".git").exists() else ""


def main(rgb, razer, commit=""):
    source, rows = OpenRGB(rgb), {}
    raw, listed = [*source.devices()], set()
    for number, name, kind, place, draws, models in raw:
        maker = number, name.split()[0]
        if place == "rule" and maker in listed:
            continue  # a rule for a device that is registered as well
        if place != "rule":
            listed.add(maker)
        row = rows.setdefault((number, name), [number, name, "", kind, {}])
        places = row[4].setdefault("openrgb" if draws else "openrgb effects", [])
        places += [place] if place not in places + ["", "rule"] else []
        if models:
            row[4]["models"] = models
    known = defaultdict(list)
    for (number, _), row in rows.items():
        known[number].append(row)
    for number, name, kind, able in openrazer(razer):
        same = known.pop(number, [])
        by = {key: [value for row in same for value in row[4].get(key, [])] for row in same for key in row[4]}
        by["openrazer" + (able and " " + able)] = []
        name = name or same[0][1]
        if re.match("Razer (Blade|Book)", name):
            kind = "laptop"  # OpenRazer calls them keyboards, and all that is not in its own list of kinds an accessory
        elif kind == "accessory" and same:
            kind = same[0][3] or kind
        known[number] = [[number, name, "Razer", kind, by]]
    final = sorted((row for rows in known.values() for row in rows), key=lambda row: row[:2])
    for row in final:
        if row[0] in SHARED:
            row[4]["shared"] = SHARED[row[0]]
        first = row[1].split(" ")[0]
        row[2] = row[2] or MAKERS.get(first, first)
        row[4] = {key: " ".join(value) if key.startswith("open") else value for key, value in row[4].items()}
    about = {"about": "Written by tests/support/make_catalog.py. Facts only: ids, names, kinds.",
             "openrgb": {"version": version(rgb), "from": "https://gitlab.com/CalcProgrammer1/OpenRGB", "registrations": source.registrations},
             "openrazer": {"version": re.search(r'version="([\d.]+)"', (razer / "daemon/setup.py").read_text())[1] + " " + (commit or version(razer)),
                           "from": "https://github.com/openrazer/openrazer"}}
    lines = ",\n".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in final)
    OUTPUT.write_text(json.dumps(about, indent=1)[:-2] + ',\n "devices": [\n' + lines + "\n]}\n", encoding="utf-8")
    print(len(final), "entries,", len(known), "ids,", Counter(key for row in final for key in row[4]))
    print(Counter(row[3] for row in final))


if __name__ == "__main__":
    main(*(Path(argument).resolve() for argument in sys.argv[1:3]), *sys.argv[3:])
