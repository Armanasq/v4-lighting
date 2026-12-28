"""Writes everything the app knows about Razer models that nobody here has tried, from OpenRazer's source, read as text.

    python3 tests/support/make_razer.py OPENRAZER_SOURCE OPENRGB_SOURCE [--check]

Three places get the same models: products/makers/razer.json, and the tables in native/v4hid.c and system/setup-root.sh (between
their marks). --check writes nothing and says whether they are up to date. A model is only in if each statement about it in OpenRazer's driver is one of those below, letter
for letter. Otherwise it is left out, and the reason is printed. Nothing is guessed.

OpenRazer sends to its older keyboards over interface 1, which reports keys too, and this app opens nothing that does. OpenRGB
reaches many of them over interface 2. Where OpenRGB's reports are the same as OpenRazer's, byte for byte, both are the source.

What a mouse or keyboard keeps itself, such as its resolution, comes from the same source: gear(), below. Three statements must agree: the driver
makes a file for it, each function behind that file has a case for the model, and the service lists it. docs/research/coverage/razer.json says under
"settings" which models have what, and why the others that OpenRazer knows are left without. A mouse that the app does not light, as it has no
lights or OpenRazer has no frame of colors for it, is in the lists too if it has settings: "unlit", with 0 rows, and nothing but its version and
those settings ever goes to it.

The rest of what OpenRGB lights with the same two kinds of frames comes from OpenRGB alone (alone(), below): keyboards and laptops where the
two differ in the transaction or in a size, and models for which OpenRazer has no frame. They get exactly what OpenRGB sends.
"""
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from make_catalog import hardware

V4 = Path(__file__).resolve().parents[2] / "v4"
JSON, DRIVER, RULES, COVERAGE = (V4 / name for name in (
    "devices/products/makers/razer.json", "native/v4hid.c", "system/setup-root.sh", "../docs/research/coverage/razer.json"))
CALL = r"request = razer_%s; request\.transaction_id\.id = (0x\w\w); (want_response = false; )?break;"
ROW = r"\(%sstart_col, stop_col, \(unsigned char\*\)&buf\[offset\]%s\)"
FRAMES = {"extended": "chroma_extended_matrix_set_custom_frame" + ROW % ("row_id, ", ""),
          "extended exact": "chroma_extended_matrix_set_custom_frame2" + ROW % ("row_id, ", ", 0"),
          "standard": "chroma_standard_matrix_set_custom_frame" + ROW % ("row_id, ", ""),
          "one row": "chroma_misc_one_row_set_custom_frame" + ROW % ("", "")}
SHOWS = {"extended": r"chroma_extended_matrix_effect_custom_frame\(\)", "standard": r"chroma_standard_matrix_effect_custom_frame\(NOSTORE\)"}
SHOWN = {"extended": "extended", "extended exact": "extended", "standard": "standard", "one row": "standard"}  # what goes with what
STORE = r"(?:VARSTORE|razer_get_active_varstore\(device\))"  # this driver sends NOSTORE (0) in its place
BACKS = {"extended": rf"chroma_extended_matrix_effect_spectrum\({STORE}, (\w+)\)", "mouse": rf"chroma_mouse_extended_matrix_effect_spectrum\({STORE}, (\w+)\)",
         "standard": r"chroma_standard_matrix_effect_spectrum\(\)()", "extended ": r"naga_trinity_effect_spectrum\(\)()"}
PLACES = (r"\*report_index = (0x\w+); \*response_index = \1; \*wait = (\w+); break;",
          r"()(?:index = (?P<index>0x\w+); )?return razer_get_usb_response\(hdev, index, request, index, response, (\w+)\);(?: break;)?",
          r"return razer_get_usb_response\(hdev, (0x\w+), request, \1, response, (\w+)\);(?: break;)?")
ZONES = "logo", "scroll", "left", "right", "backlight"  # the order in which backends/openrazer.py hands them back
# OpenRazer switches these to "driver mode" before they get colors, a command that this driver never sends. OpenRazer says that
# all its accessories but four need it "just to function". OpenRGB (a4d6ce27, RazerController.cpp) sends it to only three, and
# lights the others below without it; the Goliathus Extended (0c02) here works without it too.
WITHOUT_MODE = {0x007E, 0x0215, 0x0517, 0x0518, 0x0C00, 0x0C01, 0x0C02, 0x0C04, 0x0C05, 0x0C06, 0x0C08, 0x0F08, 0x0F09, 0x0F0D, 0x0F13, 0x0F1A, 0x0F1D,
                0x0F20, 0x0F21, 0x0F28, 0x0F2B}
# The DeathAdder V2 stops until it is unplugged, or starts anew, when it gets an effect of its own such as Static or Off; live colors work. At least
# five owners, Windows and Linux: OpenRGB issues 2890, 3496 and 3596. No other model was reported. So it gets no effect to hand it back.
NO_EFFECT = {0x0084}


OPENRGB_FRAMES = {"RAZER_MATRIX_TYPE_STANDARD": ("standard", 4), "RAZER_MATRIX_TYPE_EXTENDED": ("extended", 5)}  # and the bytes before the colors


class Left(Exception):
    """Why a model is left out."""


class Source:
    """One of OpenRazer's drivers."""
    def __init__(self, folder, name):
        self.folder, self.name = folder, f"driver/{name}.c"
        text = (folder / self.name).read_text()  # without comments, every line in its place
        self.text = re.sub(r'("(?:\\.|[^"\\\n])*")|/\*.*?\*/|//[^\n]*', lambda m: m[1] or re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)
        header = (folder / f"driver/{name}.h").read_text()
        self.ids = {int(value, 16): key for key, value in re.findall(r"#define\s+(USB_DEVICE_ID_RAZER_\w+)\s+(0x\w+)", header)}
        self.numbers = {key: int(value) for key, value in re.findall(r"#define\s+(RAZER_\w+_WAIT_US)\s+(\d+)\s*$", header, re.M)}

    def function(self, name):
        """(its body, where that starts)"""
        found = re.findall(rf"^[\w *]*\b{name}\([^;{{]*\)\n\{{", self.text, re.M)
        if len(found) != 1:
            raise SystemExit(f"{self.name}: {len(found)} functions {name}")
        start = self.text.index(found[0]) + len(found[0])
        return self.text[start:self.text.index("\n}", start)], start

    @lru_cache(maxsize=None)
    def switch(self, name, number=None):
        """{case: (its statements, up to the break or return, and its line)} of the one switch in a function, or of that number among those about the model."""
        body, offset = self.function(name)
        if number is None and len(re.findall(r"\bswitch\b", body)) != 1:
            raise SystemExit(f"{self.name}: {name} has not one switch")
        begins = [hit.end() for hit in re.finditer(r"\bswitch ?\((?:device->usb_pid|dev->usb_pid|usb_dev->descriptor\.idProduct)\) \{" if number is not None else r"\bswitch\b[^{]*\{", body)]
        at = last = begins[number or 0]
        depth, labels, statements, found, ended = 0, [], [], {}, False
        while depth or body[at] != "}":
            sign = body[at]
            depth += (sign in "{(") - (sign in "})")
            if not depth and sign in ":;":
                words = " ".join(body[last:at + 1].split())
                last = at + 1
                if sign == ":":
                    case = re.fullmatch(r"case (\w+):|(default):", words)
                    if not case:
                        raise SystemExit(f"{self.name}: {name} has the label {words}")
                    if ended:
                        labels, statements, ended = [], [], False
                    labels.append((case[1] or case[2], len(statements), self.text.count("\n", 0, offset + at) + 1))
                else:
                    statements.append(words)
                    ended = words == "break;" or ended
                    for label, first, line in labels:
                        found.setdefault(label, (statements, first, line))
            at += 1
        return {label: (" ".join(statements[first:]), line) for label, (statements, first, line) in found.items()}

    def case(self, name, id, number=None):
        """What a function does for one model: (statements, line), or that of its default."""
        cases = self.switch(name, number)
        return cases.get(self.ids[id]) or cases["default"]


def match(patterns, words, what):
    """(name of the one pattern that is all there is, the match)"""
    found = [(name.strip(), hit) for name, pattern in patterns.items() if (hit := re.fullmatch(CALL % pattern, words))]
    if len(found) != 1:
        raise Left(f"{what}: {words[:110]}")
    return found[0]


def interface_two(folder):
    """{id: (kind of frame, its length byte, transaction, rows, columns, where that stands)} of what OpenRGB lights over interface 2."""
    folder /= "Controllers/RazerController"
    devices, detect = "RazerDevices.cpp", "RazerControllerDetect.cpp"
    texts = {name: (folder / name).read_text() for name in (devices, detect, "RazerDevices.h")}
    ids = {name: int(value, 16) for name, value in re.findall(r"#define\s+(RAZER_\w+_PID)\s+(0x\w+)", texts["RazerDevices.h"])}
    found = {}

    def line(name, hit):
        return texts[name].count("\n", 0, hit.start()) + 1
    for hit in re.finditer(r"^REGISTER_HID_DETECTOR_IPU\(.*RAZER_VID, *(\w+), *0x02, *0x01, *0x02\);", texts[detect], re.M):
        row = re.search(rf'\n    {hit[1]},\n    \w+,\n    (\w+),\n    (0x\w\w),\n    \w+,\n    (\d+),\n    (\d+),', texts[devices])
        kind, before = OPENRGB_FRAMES.get(row[1], (row[1], 0))
        found[ids[hit[1]]] = (kind, before + 3 * int(row[4]), row[2].lower(), int(row[3]), int(row[4]),
                              f"OpenRGB, RazerController/{detect}, line {line(detect, hit)} (interface 2), {devices}, line {line(devices, row) + 1} (the same reports)")
    return found


RGB_KINDS = {"KEYBOARD": "keyboard", "LAPTOP": "laptop", "KEYPAD": "keypad", "MOUSE": "mouse", "HEADSET": "headset", "LEDSTRIP": "strip", "MICROPHONE": "microphone"}
MODE = {0x0068, 0x00A4, 0x0F07, 0x0F26}  # OpenRGB or OpenRazer changes the device mode of these before a frame. This driver never does.

# OpenRGB's detector takes any interface with page 0C, usage 1. Its issues say which one that is on real ones.
TOLD = {0x0F52: (0, "OpenRGB issue 5171: the log of a real one, [1532:0F52 U=0001 P=0x000C I=0] (interface)"),
        0x0F1B: (0, "OpenRGB issue 1923: the descriptor and the maker's own frames of a real one, on interface 0, its only one with lights (interface)")}


def alone(folder, taken, pauses):
    """([(id, its name, kind, the entry "protocol", source), ...], {id: why not}) of what OpenRGB lights and `taken` doesn't have."""
    folder /= "Controllers/RazerController"
    devices, detect, code = "RazerDevices.cpp", "RazerControllerDetect.cpp", "RazerController/RazerController.cpp"
    table, detectors = (folder / devices).read_text(), (folder / detect).read_text()
    ids = {name: int(value, 16) for name, value in re.findall(r"#define\s+(RAZER_\w+_PID)\s+(0x\w+)", (folder / "RazerDevices.h").read_text())}
    lines, found, left = {}, [], {}
    for line, text in enumerate(detectors.splitlines(), 1):
        if hit := re.match(r'REGISTER_HID_DETECTOR_?(\w*)\( *"([^"]+)", *(?:/\*.*?\*/)?\s*(\w+), *RAZER_VID, *(\w+), *([^)]*?) *\);', text):
            lines.setdefault(hit[4], []).append((line, *hit.groups()))
    for pid, hits in lines.items():
        id, (line, way, name, function, _, numbers) = ids[pid], hits[0]
        row = re.search(rf"\n    {pid},\n    DEVICE_TYPE_(\w+),\n    (\w+),\n    (0x\w\w),\n    RAZER_LED_ID_(\w+),\n    (\d+),\n    (\d+),", table)
        if id in taken:
            continue
        kind, before = OPENRGB_FRAMES.get(row[2], (None, 0)) if row else (None, 0)
        linear = bool(row) and row[2] == "RAZER_MATRIX_TYPE_LINEAR"  # one report for all, as OpenRazer's ONE_ROW
        interface = int(numbers.split(",")[0], 16) if way.startswith("I") else TOLD.get(id, (None,))[0]
        why = ("other reports than those of this driver" if not kind and not linear or function != "DetectRazerControllers" else
               "a frame needs a change of the device mode" if id in MODE else
               "OpenRGB does not say which interface" if interface is None else
               "OpenRGB sends it reports with the number 7" if row[1] == "SPEAKER" else
               "an interface that can report keys" if interface == 1 or (interface == 0 and row[1] in ("KEYBOARD", "LAPTOP", "KEYPAD")) else
               "two detectors" if len(hits) > 1 or int(row[5]) > 9 or int(row[6]) > 25 else "")
        if why:
            left[f"1532:{id:04x}"] = why
            continue
        rows, columns, transaction, extended = int(row[5]), int(row[6]), row[3].lower(), kind == "extended"
        found.append((id, name, RGB_KINDS.get(row[1], "accessory"), {
            "interface": interface, "rows": rows, "columns": columns, "frame": "one row" if linear else kind + " exact", "back": kind or "standard",
            "lights": [{"BACKLIGHT": 5, "ZERO": 0}[row[4]] if extended else 0], "transactions": dict.fromkeys(("version", "frame", "show", "back"), transaction),
            "pause": max(1000, pauses.get(id, 31000 if "Wireless" in name else 0)), "checksum": True},
            [f"OpenRGB a4d6ce27, RazerController/{detect}, line {line} ({'detector' if id in TOLD else 'interface'}), {devices}, line {table.count(chr(10), 0, row.start()) + 2} (rows, columns, transaction, light)",
             f"OpenRGB a4d6ce27, RazerController/{code}, lines 207-258 (order, 1 ms between reports), 795-832 (frames), 933-952 (to show them), 974-992 (hand back)", *TOLD.get(id, ())[1:]]))
    return found, left


def model(source, id, attribute, lights, second):
    """The entry "protocol" of one model, the lines of the driver where it comes from, and a second source or None."""
    get, write = "razer_attr_read_firmware_version", "razer_attr_write_matrix_"
    (rows, columns), methods, lines = attribute("MATRIX_DIMS"), attribute("METHODS"), {}

    def case(name, what):
        words, lines[what] = source.case(name, id)
        return words

    words = case(write + "custom_frame", "frame")
    if "razer_set_device_mode" in words:
        raise Left("a frame needs a change of the device mode")
    if "razer_send_argb_msg" in words:
        raise Left("its frames are 320 bytes long, on another interface than the rest")
    frame, first = match(FRAMES, words, "frame")
    show, after = match(SHOWS, case(write + "effect_custom", "show"), "show")
    if show != SHOWN[frame] or bool(first[2]) != bool(after[2]) or rows > 9 or columns > 25 or (frame == "one row" and rows > 1):
        raise Left(f"{show} after {frame}, {rows} x {columns}")
    if source.name.endswith("accessory_driver.c") and id not in WITHOUT_MODE:
        probe = source.function("razer_accessory_probe")[0]
        exempt = re.search(r"((?:case \w+:\s*)+)break;\s*default:\s*err = razer_set_device_mode\(dev, 0x03, 0x00\);", probe)
        if source.ids[id] not in re.findall(r"case (\w+):", exempt[1]):
            raise Left('OpenRazer: "Needs to be in Driver mode just to function"')
    # Handed back as backends/openrazer.py does it: one effect for all lights, or else one for each of them.
    if "set_spectrum_effect" in methods:
        backs = [match(BACKS, case(write + "effect_spectrum", "hand back"), "hand back")]
    else:
        zones = [zone for zone in ZONES if f"set_{zone}_spectrum" in methods]
        if not zones:
            raise Left("OpenRazer has no effect to hand its lights back")
        backs = [match(BACKS, case(write + "effect_spectrum_common", "hand back"), "hand back")] * len(zones)
    back, hit = backs[0]
    names = {"led_id": [lights[f"{zone}"] for zone in ZONES if f"set_{zone}_spectrum" in methods], "": [0]}
    leds = names.get(hit[1]) or [lights[hit[1]]]
    if len(leds) != len(backs) and hit[1]:
        raise Left(f"hand back: {hit[0][:110]}")
    if source.name.endswith("kbd_driver.c"):
        version = re.findall(r"request = razer_chroma_standard_get_firmware_version\(\);\s*request\.transaction_id\.id = (0x\w\w);\s*err", source.function(get)[0])
        lines["version"] = source.text.count("\n", 0, source.function(get)[1])  # where its name is, one above its {
    else:
        version = re.findall(r"^request\.transaction_id\.id = (0x\w\w); break;$", case(get, "version"))
    if len(version) != 1:
        raise Left("OpenRazer does not ask for its version")
    words = case("razer_get_report_params" if source.name.endswith("kbd_driver.c") else "razer_get_report", "interface and pause")
    place = next(filter(None, (re.fullmatch(pattern, words) for pattern in PLACES)), None)
    if not place:
        raise Left(f"interface and pause: {words[:110]}")
    if id in NO_EFFECT:
        back = "none"
    interface, other = int(place.groupdict().get("index") or place[1] or "0", 0), None
    if source.name.endswith("kbd_driver.c") and interface == 1:
        *theirs, other = second.get(id) or [None]
        ours = [frame, {"standard": 0x46, "extended": 0x47}.get(frame), first[1].lower(), rows, columns]
        if not other:
            raise Left("its colors go over interface 1, which reports keys too, and OpenRGB doesn't know it")
        if theirs != ours or first[1] != after[1]:
            raise Left(f"its colors go over interface 1, which reports keys too. OpenRGB uses interface 2, with other reports: {theirs}, not {ours}")
        interface = 2
    return {"interface": interface, "rows": rows, "columns": columns, "frame": frame, "back": back, "lights": leds,
            "transactions": {"version": version[0].lower(), "frame": first[1].lower(), "show": after[1].lower(), "back": hit[hit.re.groups - 1].lower()},
            "pause": source.numbers[place[place.re.groups]], "checksum": not first[2]}, lines, other


def about(folder):
    """(the version of OpenRazer, {id: its row in others.json of those that OpenRazer knows})"""
    return (re.search(r'version="([\d.]+)"', (folder / "daemon/setup.py").read_text())[1],
            {row[0]: row for row in json.loads((V4 / "devices/products/others.json").read_text())["devices"] if any(key.startswith("openrazer") for key in row[4])})


def read(folder, rgb):
    """([product, ...], {id: why it is left out}) of all models of OpenRazer that have a frame."""
    sources = [Source(folder, f"razer{name}_driver") for name in ("kbd", "mouse", "accessory")]
    release, others = about(folder)
    numbers = {name: int(value, 16) for name, value in re.findall(r"#define (\w+_LED)\s+(0x\w+)", (folder / "driver/razercommon.h").read_text())}
    mouse = sources[1]  # the zones, by the name in OpenRazer's service and by the constant
    lights = {**numbers, **{zone: numbers[light] for zone, light in re.findall(
        r"razer_attr_write_(\w+)_matrix_effect_spectrum\([^{]*\{\s*return razer_attr_write_matrix_effect_spectrum_common\(dev, attr, buf, count, (\w+)\);", mouse.text)}}
    products, left, without, second, charge = [], {}, 0, interface_two(rgb), {}
    for path, name, attribute in hardware(folder):
        id = attribute("USB_PID")
        charge[id] = "get_battery" in attribute("METHODS")
        if not attribute("HAS_MATRIX"):
            without += 1
            continue
        number = f"1532:{id:04x}"
        kind = next(method[16:] for method in attribute("METHODS") if method.startswith("get_device_type_"))
        try:
            source, = [s for s in sources if s.ids.get(id) in s.switch("razer_attr_write_matrix_custom_frame")]
            protocol, lines, other = model(source, id, attribute, lights, second)
        except Left as reason:
            left[number] = str(reason)
            continue
        where = ", ".join(f"{line} ({what})" for what, line in lines.items())
        products.append({"id": number, "name": others[number][1], "kind": others[number][3] if kind != "accessory" or others[number][3] != "mouse" else "accessory",
                         "family": "razer", "proof": "written", **({"battery": True} if charge[id] else {}), "protocol": protocol,
                         "sources": [f"OpenRazer {release}, {source.name}, lines {where}", f"OpenRazer {release}, {path.relative_to(folder)}, class {name} (rows, columns)",
                                     *([other] if other else [])]})
    pauses = {}
    for source in sources:  # what OpenRazer leaves after a report to a model for which it has no frame, such as a wireless mouse
        for id in source.ids:
            words = source.case("razer_get_report_params" if source.name.endswith("kbd_driver.c") else "razer_get_report", id)[0]
            if place := next(filter(None, (re.fullmatch(pattern, words) for pattern in PLACES)), None):
                pauses[id] = source.numbers[place[place.re.groups]]
    more, why = alone(rgb, {int(product["id"][5:], 16) for product in products}, pauses)
    wireless = {name.split(" (")[0] for _, name, *_ in more if "Wireless" in name}
    for id, name, kind, protocol, source in more:
        number = f"1532:{id:04x}"
        left.pop(number, None)
        theirs = others.get(number) or [number, name, "Razer", kind]
        battery = {"battery": True} if charge.get(id, name.split(" (")[0] in wireless) else {}  # OpenRGB says it only by the name
        products.append({"id": number, "name": theirs[1], "kind": theirs[3], "family": "razer", "proof": "written", **battery, "protocol": protocol, "sources": source})
    return sorted(products, key=lambda product: product["id"]), left, without, {number: reason for number, reason in why.items() if number not in left}


def c_row(product):
    p, name = product["protocol"], lambda *words: "_".join(words).upper().replace(" ", "_")
    t = p["transactions"]
    if product.get("unlit"):  # with 0 rows and 0 lights the driver sends nothing but the version and what GEAR has
        return (f"    {{0x{product['id'][5:].upper()}, {p['interface']}, EXTENDED, 0, 0, 0, 0x{t['version'][2:].upper()}, BACK_EXTENDED, {{0x00}}, 0, 0, {p['pause']}, 0, 0, 0}}, "
                f"/* {product['name'].removeprefix('Razer ')}: no lights */")
    return (f"    {{0x{product['id'][5:].upper()}, {p['interface']}, {name(p['frame'])}, {', '.join('0x' + t[key][2:].upper() for key in ('frame', 'show', 'back', 'version'))}, "
            f"{name('back', p['back'])}, {{{', '.join(f'0x{light:02X}' for light in p['lights'])}}}, {len(p['lights'])}, {int(not p['checksum'])}, {p['pause']}, "
            f"{p['rows']}, {p['columns']}, 0}}, /* {product['name'].removeprefix('Razer ')} */")


# {our name: (OpenRazer's file, what its service calls to read it, and to change it)}, in the order of `enum gear_name` in v4hid.c
SETTINGS = {"dpi": ("dpi", "get_dpi_xy", "set_dpi_xy"), "stages": ("dpi_stages", "get_dpi_stages", "set_dpi_stages"), "rate": ("poll_rate", "get_poll_rate", "set_poll_rate"),
            "sleep": ("device_idle_time", "get_idle_time", "set_idle_time"), "low battery": ("charge_low_threshold", "get_low_battery_threshold", "set_low_battery_threshold"),
            "wheel free": ("scroll_mode", "get_scroll_mode", "set_scroll_mode"), "wheel faster": ("scroll_acceleration", "get_scroll_acceleration", "set_scroll_acceleration"),
            "wheel smart": ("scroll_smart_reel", "get_scroll_smart_reel", "set_scroll_smart_reel"), "battery": ("charge_level", "get_battery", None), "charging": ("charge_status", "is_charging", None)}
ID = r"request\.transaction_id\.id = (0x\w\w);"
RATES = 125, 500, 1000  # that its service offers for a model that lists none
NO_CHARGING = 'return sysfs_emit(buf, "0\\n"); break;'  # "Wireless mice that don't support is_charging. Use AA batteries"
# How the driver writes a resolution of one byte for each direction, and reads one (two bytes: across, along).
BYTE_WRITE = (r"(?:fallthrough; )*if\(count == 1\) \{ dpi_x_byte = buf\[0\]; dpi_y_byte = buf\[0\]; \} else if \(count == 2\) \{ dpi_x_byte = buf\[0\]; dpi_y_byte = buf\[1\]; \} "
              r"else \{ dev_warn\([^;]*\); return -EINVAL; \} request = razer_chroma_misc_set_dpi_xy_byte\(dpi_x_byte, dpi_y_byte\); request\.transaction_id\.id = (0x\w\w); ")
BYTE_READ = r"if \(((?:device->usb_pid == \w+ \|\|\s*)*device->usb_pid == \w+)\) \{[^\n]*\n\s*dpi_x = response\.arguments\[0\];\s*dpi_y = response\.arguments\[1\];"
# How its service makes that byte of a resolution and back, in these words. to_byte() and from_byte() in v4hid.c are these.
PAUSE_MOST = 300000  # us. A change is up to four pauses: the one still due, then read, write and read back. See D3 in tests/native/razer_check.c
BYTE_SERVICE = ("if dpi_x > 6750: dpi_x = 6750 elif dpi_x < 100: dpi_x = 100", "dpi_x_scaled = int(round(dpi_x / 6750 * 255, 2)) dpi_y_scaled = int(round(dpi_y / 6750 * 255, 2))",
                "dpi_bytes = struct.pack('>BB', dpi_x_scaled, dpi_y_scaled)", "dpi_x = int(round(dpi_x / 255 * 6750, 2)) dpi_y = int(round(dpi_y / 255 * 6750, 2))")


def gear(source, id, attribute, interface):
    """({name: (transaction of the write or 0, of the read, of a second write or 0, the largest resolution or the codes of its rates, which other
    message it is in v4hid.c or "")}, {name: why not}) of what one model has besides lights. `interface`: where this driver talks to it."""
    key, methods, mouse, rows, without = source.ids[id], attribute("METHODS"), source.name.endswith("mouse_driver.c"), {}, {}
    probe = source.switch("razer_mouse_probe", 1) if mouse else source.switch("razer_kbd_probe", 0)
    made = re.findall(r"&dev_attr_(\w+)\)", probe.get(key, ("",))[0])
    place = source.case("razer_get_report" if mouse else "razer_get_report_params", id)[0]
    place = next(filter(None, (re.fullmatch(pattern, place) for pattern in PLACES)), None)

    def one(way, file, call="", number=0):
        """The transaction in what a function does for this model, which has to be the message `call`, if one is given, and nothing else."""
        name = f"razer_attr_{way}_{file}"
        if "switch" in (body := source.function(name)[0]):
            words = source.switch(name, number).get(key, ("",))[0]
            hit = re.fullmatch(rf"(?:fallthrough; )*{call}{ID} (?:break;|err = .*)", words)
        else:
            hit = re.search(ID, body) if body.count("transaction_id.id") == 1 and not call else None
            words = "one for all models"
        if not hit:
            raise Left(f"OpenRazer's driver has no case for it, or another one: {words[:80]}" if words != NO_CHARGING else "it runs on batteries that are not charged in it")
        return hit[1].lower()

    for name, (file, get, set_) in SETTINGS.items():
        byte = name == "dpi" and "get_dpi_xy_byte" in methods
        if byte:
            get, set_ = get + "_byte", set_ + "_byte"
        there = get in methods and (not set_ or set_ in methods)
        if not there and file not in made:
            continue
        try:
            if not there:
                raise Left("OpenRazer's driver makes a file for it, and its service does not list it")
            if file not in made:
                raise Left("OpenRazer's service lists it, and its driver makes no file for it")
            if not place or int(place.groupdict().get("index") or place[1] or "0", 0) != interface:
                raise Left("OpenRazer reaches it over another interface than this driver")
            write, again, most, variant = 0, 0, 0, ""
            if name == "rate":
                rates, old = attribute("POLL_RATES") or RATES, r"request = razer_chroma_misc_%s_polling_rate\(%s\); "
                newer = "polling_rate2" in source.switch(f"razer_attr_write_{file}", 0).get(key, ("",))[0]
                variant = "new" * newer
                new = r"request = razer_chroma_misc_%s_polling_rate2\(%s\); "
                write = one("write", file, new % ("set", "polling_rate, 0x00") if newer else old % ("set", "polling_rate"))
                read = one("read", file, new % ("get", "") if newer else old % ("get", ""))
                if mouse and key in source.switch(f"razer_attr_write_{file}", 1):
                    again = one("write", file, new % ("set", "polling_rate, 0x01"), 1)
                if not {*rates} <= {8000 >> i for i in range(7)} or not newer and not {*rates} <= {*RATES}:
                    raise Left(f"rates that its message does not have: {rates}")
                most = sum((8000 if newer else 1000) // rate for rate in rates)
            elif byte:
                listed = re.search(BYTE_READ, source.function(f"razer_attr_read_{file}")[0])
                if not listed or key not in re.findall(r"USB_DEVICE_ID_RAZER_\w+", listed[1]):
                    raise Left("OpenRazer asks and writes one byte for each direction, but reads the answer as two numbers of two bytes, so what it holds can't be told")
                read = one("read", file, r"request = razer_chroma_misc_get_dpi_xy_byte\(\); ")
                hit = re.match(BYTE_WRITE, source.switch(f"razer_attr_write_{file}", 0).get(key, ("",))[0])
                service = " ".join((source.folder / "daemon/openrazer_daemon/dbus_services/dbus_methods/nagahex.py").read_text().split())
                if not hit or not all(words in service for words in BYTE_SERVICE):
                    raise Left("its resolution of one byte goes there in another way")
                write, variant = hit[1].lower(), "byte"
            else:
                # The first switch there chooses a storage byte, which razer_chroma_misc_set_dpi_xy() then does not use: it always sends VARSTORE
                if name == "dpi" and not re.fullmatch(r"(?:fallthrough; )*varstore = (?:NO|VAR)STORE; break;", source.case(f"razer_attr_write_{file}", id, 0)[0]):
                    raise Left("its resolution goes there in another way")
                kept = name == "dpi" and "get_dpi_xy(VARSTORE)" in source.switch(f"razer_attr_read_{file}", 0).get(key, ("",))[0]
                variant = "kept" * kept
                read = one("read", file, r"request = razer_chroma_misc_get_dpi_xy\(%s\); " % ("VARSTORE" if kept else "NOSTORE") if name == "dpi" else "")
                write = one("write", file, number=int(name == "dpi")) if set_ else 0
            if name in ("dpi", "stages"):
                most = attribute("DPI_MAX")
                if type(most) is not int or not 100 < most <= (6750 if byte else 50000):
                    raise Left(f"its largest resolution is not known: {most}")
            rows[name] = write, read, again, most, variant
        except Left as reason:
            without[name] = str(reason)
    return rows, without


def unlit(source, id):
    """(the entry "protocol" of a mouse that this app does not light, the lines of the driver where it comes from)"""
    words, line = source.case("razer_get_report", id)
    place = next(filter(None, (re.fullmatch(pattern, words) for pattern in PLACES)), None)
    words, at = source.case("razer_attr_read_firmware_version", id)
    version = re.fullmatch(r"request\.transaction_id\.id = (0x\w\w); break;", words)
    if not place or not version:
        raise Left("OpenRazer does not ask for its version over USB, so this app can't tell that it answers")
    pause = source.numbers[place[place.re.groups]]
    if pause > PAUSE_MOST:
        raise Left("its receiver wants 0.4 s after each report, so one change of a setting would block for more than the 1.2 s that a call of the driver may take")
    return ({"interface": int(place.groupdict().get("index") or place[1] or "0", 0), "rows": 0, "columns": 0, "transactions": {"version": version[1].lower()},
             "pause": pause}, f"{line} (interface and pause), {at} (version)")


def all_gear(folder, products, left):
    """({id: rows of gear()}, {reason: {id: [names]}}, [the products of those that have settings and no lights that this app sets]) of all mice and
    keyboards that OpenRazer knows."""
    sources = [Source(folder, f"razer{name}_driver") for name in ("kbd", "mouse")]
    interfaces = {int(product["id"][5:], 16): product["protocol"]["interface"] for product in products}
    more = {int(product["id"][5:], 16) for product in json.loads((V4 / "devices/products/makers/razer_more.json").read_text(encoding="utf-8"))["products"]}
    release, others = about(folder)
    found, without, dark = {}, {}, []
    for path, class_, attribute in hardware(folder):
        id = attribute("USB_PID")
        source = next((s for s in sources if id in s.ids), None)
        names = [name for name, (_, get, _) in SETTINGS.items() if get in attribute("METHODS")] + ["dpi"] * ("get_dpi_xy_byte" in attribute("METHODS"))
        if not names or not source:
            continue
        number = f"1532:{id:04x}"
        if id in interfaces:
            rows, reasons = gear(source, id, attribute, interfaces[id])
        elif id not in more and source is sources[1]:
            try:
                protocol, lines = unlit(source, id)
                rows, reasons = gear(source, id, attribute, protocol["interface"])
            except Left as reason:
                rows, reasons = {}, dict.fromkeys(names, str(reason))
            if rows:
                dark.append({"id": number, "name": others[number][1], "kind": others[number][3], "family": "razer", "proof": "written", "unlit": True,
                             **({"battery": True} if "get_battery" in attribute("METHODS") else {}), "protocol": protocol,
                             "sources": [f"OpenRazer {release}, {source.name}, lines {lines}", f"OpenRazer {release}, {path.relative_to(folder)}, class {class_} (its settings)"]})
        else:
            rows, reasons = {}, dict.fromkeys(names, "another driver of this app lights it, over other messages" if id in more else
                                              "this app does not light it: " + left.get(number, "OpenRazer has no frame of colors for it"))
        found.update({id: rows} if rows else {})
        for name, reason in reasons.items():
            without.setdefault(reason, {}).setdefault(number, []).append(name)
    return found, without, sorted(dark, key=lambda product: product["id"])


def gear_rows(id, rows, name):
    """The lines for GEAR in v4hid.c."""
    lines = [f"    {{0x{id:04X}, {one.upper().replace(' ', '_')}{'_' + variant.upper() if variant else ''}, {', '.join('0x' + str(t)[2:].upper() if t else '0' for t in (write, read, again))}, "
             f"{f'0x{most:02X}' if one == 'rate' else most}}}," for one, (write, read, again, most, variant) in rows.items()]
    return [lines[0] + f" /* {name.removeprefix('Razer ')} */", *lines[1:]]


def between(text, lines, comment, what=""):
    """The text with these lines between its two marks."""
    first, last = f"{comment}make_razer.py writes {what}from here", f"{comment}{what}to here"
    head, rest = text.split(first)
    note, rest = rest.split("\n", 1)
    return f"{head}{first}{note}\n" + "".join(line + "\n" for line in lines) + last + rest.split(last)[1]


def files(products, found, without, dark):
    """{path: what has to be in it}"""
    before = json.loads(JSON.read_text(encoding="utf-8"))
    tested = [product for product in before["products"] if product["proof"] == "tested"]
    written = [product for product in products if product["id"] not in {own["id"] for own in tested}] + dark
    unusual = [product["name"] for product in written if not re.fullmatch(r"[\w .,()+/&%-]+", product["name"])]
    if unusual:
        raise SystemExit(f"these names could end the text around them: {unusual}")
    text = json.dumps({**before, "products": tested}, indent=1, ensure_ascii=False).removesuffix("\n ]\n}")
    text += "".join(",\n  " + json.dumps(product, ensure_ascii=False) for product in written) + "\n ]\n}\n"
    names = {int(product["id"][5:], 16): product["name"] for product in written}
    rows = [line for id in sorted(names.keys() & found.keys()) for line in gear_rows(id, found[id], names[id])]
    lists = {"with": {name: sorted(f"1532:{id:04x}" for id, rows in found.items() if name in rows) for name in SETTINGS}, "without": dict(sorted(without.items()))}
    coverage = json.dumps({**json.loads(COVERAGE.read_text(encoding="utf-8")), "settings": lists}, indent=1, ensure_ascii=False) + "\n"
    return {JSON: text, DRIVER: between(between(DRIVER.read_text(), map(c_row, written), "    // "), rows, "    // ", "gear "), COVERAGE: coverage,
            RULES: between(RULES.read_text(), (f"1532 {p['id'][5:]} 0{p['protocol']['interface']} razer-{p['id'][5:]:<11} {p['name']}" for p in written), "# ")}, written


def main(folder, rgb, *options):
    products, left, without, only = read(folder, rgb)
    found, without_gear, dark = all_gear(folder, products, left)
    texts, written = files(products, found, without_gear, dark)
    old = ["/".join(path.parts[-2:]) for path, text in texts.items() if path.read_text(encoding="utf-8") != text]
    print(len(written) - len(dark), "models,", dict(Counter(product["protocol"]["frame"] for product in written if not product.get("unlit"))), "and", without,
          "without frames in OpenRazer, of which", len(dark), "have settings")
    print("settings:", dict(Counter(name for rows in found.values() for name in rows)))
    for number, reason in sorted(left.items()):
        print("left out", number, reason)
    for number, reason in sorted(only.items()):
        print("only in OpenRGB, and not taken", number, reason)
    if options == ("--check",):
        print("not up to date: " + ", ".join(old) if old else "all four files are up to date")
        return bool(old)
    for path, text in texts.items():
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main(*(Path(argument).resolve() for argument in sys.argv[1:3]), *sys.argv[3:]))
