#!/usr/bin/env python3
"""Checks the catalog of lighting devices: v4/devices/catalog.py, the lists in v4/devices/products, and the one of them that
support/make_catalog.py writes.

    OPENRGB_SRC=... OPENRAZER_SRC=... /usr/bin/python3 tests/catalog_check.py

It opens no device. Without the two source folders, or a C compiler, the counts say SKIP. A device of the owner's desk
that is not plugged in says SKIP too.

Pass criteria, written before the first run:
 here       What this computer has must come out as docs/HARDWARE.md and the owner say:
              1532:0287 keyboard, own driver, also OpenRazer and HID LampArray; 1532:0c02 mousepad, own driver;
              1038:113a keyboard, own driver, noted as off until switched on; 1038:1146 strip, own driver, noted as
              never tried; 04d9:a31c "MSI M99 Pro", mouse, own driver (both had none when this was first written); 5986:116f camera, 27c6:6094 fingerprint reader and
              8087:0033 Bluetooth: not a known lighting device
 lsusb      the ids are those that lsusb lists, without the root hubs
 private    while it looks, no file under /dev and none named serial or uevent is opened, and no serial number that
            /sys holds is in what it returns or prints
 lamparray  found by its descriptor on a device that no list has; not found in a mouse's descriptor
 made up    unlisted device: named by itself, not a lighting device. Nameless one: "unknown", not a guess. 04d9:a09f is
            not the M99 Pro. The keyboard in another MSI laptop has no own driver. A chip that many products share is not
            called a lamp. Two of one model are both there
 outputs   a product has "outputs" exactly if its driver can answer that nobody says how many lights hang there (ENODATA in native/, or hl_told()), and
           the two numbers are those that the driver checks
 after      a family has "after" exactly if its note says that soft white, or the last color, stays until it is unplugged
 stored     each family says in its "danger" once "Stored: no", "yes" or "not known", with who says so, and "keeps" says the same. "no" needs more than
            OpenRGB's word "Direct": the maker, a test, the firmware's code, or a message of its own for storing. Without that it is one of UNKNOWN
 lists      the checker finds nothing wrong in the lists, and finds each of 15 mistakes made on purpose, exactly once. The former field "openrgb" is one more, in a product and in shared.json
 shared     a keyboard with a number of shared.json has no way, though OpenRGB lists that number, keeps its own name and is not
            called what OpenRGB calls it; the note is the danger. One that declares HID LampArray keeps that way. The number next to
            it, which only OpenRGB lists, has no way either and says that there is no driver for it yet. The checker finds each of 7
            mistakes in shared.json, exactly once
            With QMK's usage and Vial's mark on such a number our own drivers stay away from it too. The HyperX Pulsefire Haste is in it, by
            both numbers: with OpenRGB, whose messages ours were, its pointer became far too slow or too fast for two owners (issue 4560,
            open). So is 258a:0059, whose keyboard a program stopped for good (rangoli issue 19)
 another    a mouse with the number of the M99 Pro but another release, or none, has no driver and is not called that. With two
            products of one number, each is found by its own facts, and none if both fit
 itself     a keyboard that no list has, with Vial's mark in its serial text and QMK's usage: our driver "vialrgb", and the serial text is nowhere.
            Not without the mark, not with the mark but another usage, and not if that interface has keys. A wrong "match" in a family is found
            Without the mark Keychron's own driver for their number, and VIA's for any other
 report     has the id and the descriptors, no serial number
 drivers    products/makers has exactly the devices that backends/razer.py, steelseries.py and msi_mouse.py take and those of the drivers on hid_light.h, and setup-root.sh
            allows no other. Since 25 Dec 2026 also the 8 lights that Linux drives itself (backends/kernel.py): the window has to
            know them to offer them. Their numbers are written here by hand from the kernel's own tables, ps_devices in hid-playstation.c
            and lg_g15_devices in hid-lg-g15.c. setup-root.sh must NOT open these in its list LIGHTS: only the file with their color is
 windows    from a made-up Get-PnpDevice answer: BlackWidow through Razer Chroma alone, no OpenRazer, no own driver
 count rgb  grep counts as many REGISTER_ lines as the generator used, plus those inside #ifdef ENABLE_UNTESTED. The C
            preprocessor, with OpenRGB's own macros, gives exactly the same ids and names as the file; whatever the file
            has more must be from a udev rule or the amBX
 count razer  grep finds as many USB_PID lines as the file has OpenRazer entries, and the ids are those of OpenRazer's own udev rules
 agree      for Razer ids that both projects list, the kinds agree but for differences explained here
 names      every entry has a name that is in the source, word for word; no id twice under one name
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from v4.devices import catalog, detect, products  # noqa: E402
from v4.devices.backends import razer, steelseries  # noqa: E402
from v4.system import setup  # noqa: E402

FILE = json.loads((ROOT / "v4/devices/products/others.json").read_text(encoding="utf-8"))
ROWS = FILE["devices"]
RGB, RAZER = (Path(os.environ[name]) if os.environ.get(name) else None for name in ("OPENRGB_SRC", "OPENRAZER_SRC"))
LISTED = {"openrgb", "openrgb effects"}
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail and not ok else ""))


def skip(name, why):
    print(f"SKIP  {name}: {why}")


NOT_YET = "V4 Lighting has no driver for it yet"
# This computer, first: the real thing, end to end.
opened = []
sys.addaudithook(lambda event, arguments: event == "open" and opened.append(str(arguments[0])))
here = catalog.connected()
seen = list(opened)
if sys.platform == "linux":
    own, no_way, other = catalog.OWN_DRIVER, catalog.NO_WAY, catalog.NOT_LIGHTING
    known = {
        "1532:0287": ("keyboard", own, {own, "OpenRazer", "HID LampArray"}), "1532:0c02": ("mousepad", own, {own, "OpenRazer"}),
        "1038:113a": ("keyboard", own, {own}), "1038:1146": ("strip", own, {own}), "04d9:a31c": ("mouse", own, {own}),
        "5986:116f": ("camera", other, set()), "27c6:6094": ("unknown", other, set()), "8087:0033": ("Bluetooth", other, set())}
    by_id = {device.id: device for device in here}
    for number, wanted in known.items():
        device = by_id.get(number)
        if device:
            check(f"here {number}", (device.kind, device.way, set(device.ways)) == wanted, device)
        else:
            skip(f"here {number}", "not plugged in")
    if "04d9:a31c" in by_id:
        check("here: the mouse has its name", (by_id["04d9:a31c"].name, by_id["04d9:a31c"].maker) == ("MSI M99 Pro", "MSI"))
    if "1038:1146" in by_id:
        check("here: the rear lights are noted as never tried", "never tried" in by_id["1038:1146"].note)
    if "1038:113a" in by_id:
        check("here: the laptop's keyboard is noted as off", "off until you switch it on" in by_id["1038:113a"].note)
    if shutil.which("lsusb"):
        listed = re.findall(r"ID (\w{4}:\w{4})", subprocess.run(["lsusb"], capture_output=True, text=True).stdout)
        check("lsusb", sorted(d.id for d in here if d.port not in ("Bluetooth", catalog.CARD, catalog.MEMORY)) == sorted(n for n in listed if not n.startswith("1d6b:")), listed)
    else:
        skip("lsusb", "not installed")
    output = subprocess.run([sys.executable, "-B", "-m", "v4.devices.catalog"], cwd=ROOT, capture_output=True, text=True).stdout
    bad = [path for path in seen if path.startswith("/dev/") or Path(path).name in ("serial", "uevent")]
    check("private: opens no device and no serial number", (seen or not here) and not bad, bad)  # a computer without devices has nothing to read
    serials = [text for path in catalog.USB.glob("*/serial") if len(text := path.read_text(errors="replace").strip()) > 3]
    if serials:
        check("private: shows no serial number", len(output) > 100 and not any(s in repr(here) + output for s in serials))
    else:
        skip("private: shows no serial number", "no device has one")

# Made-up computers.
MOUSE = bytes.fromhex("05010902a1010901a1000509190129031500250175019503810295017505810105010930093181060c0c0c"[:-2])
LAMPS = bytes.fromhex("05590901a1018501c0")
RAW = bytes.fromhex("0660ff0961a1010962150026ff00952075088102c0")  # the start of what QMK's raw HID declares


def computer(folder, devices, board="MS-17Q2", model="Titan GT77HX 13VI", bluetooth=(), ask=lambda: catalog.connected(), serial="PRIVATE1"):
    """A /sys with [(id, product, {interface: descriptor}, release)]."""
    for number, (id, product, interfaces, *release) in enumerate(devices, 1):
        device = folder / f"usb/1-{number}"
        device.mkdir(parents=True)
        for name, value in {"idVendor": id[:4], "idProduct": id[5:], "product": product, "serial": serial, "bcdDevice": "".join(release)}.items():
            (device / name).write_text(value + "\n")
        for interface, descriptor in interfaces.items():
            hid = device / f"1-{number}:1.{interface}/0003:{id.upper()}.000{interface}"
            hid.mkdir(parents=True)
            (hid / "report_descriptor").write_bytes(descriptor)
    for id, name, descriptor in bluetooth:
        (folder / f"hid/0005:{id.upper()}.0001/input/input7").mkdir(parents=True)
        (folder / f"hid/0005:{id.upper()}.0001/input/input7/name").write_text(name)
        (folder / f"hid/0005:{id.upper()}.0001/report_descriptor").write_bytes(descriptor)
    (folder / "board_name").write_text(board + "\n")
    (folder / "product_name").write_text(model + "\n")
    before = catalog.USB, catalog.HID, catalog.DMI
    catalog.USB, catalog.HID, catalog.DMI = folder / "usb", folder / "hid", folder
    try:
        return ask()
    finally:
        catalog.USB, catalog.HID, catalog.DMI = before


platform = sys.platform
with tempfile.TemporaryDirectory() as folder:
    sys.platform = "linux"
    found = computer(Path(folder) / "a", [
        ("fff0:0001", "Lamp\x1b[31m thing", {0: MOUSE, 1: LAMPS}), ("fff0:0002", "Plain mouse", {0: MOUSE}), ("fff0:0003", "", {}),
        ("04d9:a09f", "USB Gaming Mouse", {0: MOUSE}), ("1a86:7523", "USB Serial", {}), ("046d:ffff", "Some receiver", {0: MOUSE}),
        ("1532:0029", "Razer DeathAdder 3.5G", {}), ("258a:0036", "Mouse A", {}), ("258a:0036", "Mouse A", {}), ("1038:1161", "SteelSeries ALC", {})],
        bluetooth=[("1532:00ff", "Some Pad", MOUSE), ("fff0:0004", "Lamp", LAMPS)])
    got = {device.id: device for device in found}
    lamp, plain, empty = (got[f"fff0:000{i}"] for i in (1, 2, 3))
    check("lamparray: found by its descriptor", (lamp.way, lamp.ways) == ("HID LampArray", ("HID LampArray",)) and got["fff0:0004"].way == "HID LampArray", lamp)
    check("lamparray: not in a mouse", detect.functions(MOUSE)[0] == ["mouse"] and plain.way == catalog.NOT_LIGHTING, plain)
    check("made up: named by itself, nothing that could act on a terminal", plain.name == "Plain mouse" and "\x1b" not in lamp.name, lamp)
    check("made up: nameless stays unknown", (empty.name, empty.maker, empty.kind, empty.way) == (*["unknown"] * 3, catalog.NOT_LIGHTING), empty)
    check("made up: a09f is not the M99 Pro", "M99" not in got["04d9:a09f"].name and got["04d9:a09f"].way == catalog.NOT_LIGHTING, got["04d9:a09f"])
    check("made up: a chip in many products is no lamp", got["1a86:7523"].way == catalog.NOT_LIGHTING and "CH340" in got["1a86:7523"].note
          and got["1a86:7523"].name == "USB Serial", got["1a86:7523"])
    check("made up: unlisted Logitech", got["046d:ffff"].way == catalog.NOT_LIGHTING and "asks every Logitech" in got["046d:ffff"].note, got["046d:ffff"])
    check("made up: listed without lights", (got["1532:0029"].way, got["1532:0029"].kind) == (catalog.NOT_LIGHTING, "mouse"), got["1532:0029"])
    check("made up: two of one model", len({d.port for d in found if d.id == "258a:0036"}) == 2)
    check("made up: OpenRGB asks for the laptop's model", (got["1038:1161"].name, got["1038:1161"].way) == ("SteelSeries ALC", catalog.NO_WAY), got["1038:1161"])
    check("made up: Bluetooth", got["1532:00ff"].port == "Bluetooth" and got["1532:00ff"].name == "Some Pad", got["1532:00ff"])
    klc = [("1038:113a", "SteelSeries KLC", {})]
    other, listed = (computer(Path(folder) / name, klc, "MS-1234", name)[0] for name in ("Other laptop", "Raider GE68HX 13VF"))
    check("made up: another laptop's keyboard has no own driver", (other.name, other.kind, other.way) == ("SteelSeries KLC", "keyboard", catalog.NO_WAY)
          and listed.ways == () and NOT_YET in listed.note, (other, listed))
    mice = computer(Path(folder) / "mice", [("04d9:a31c", "Mouse", {}, "0306"), ("04d9:a31c", "Mouse", {}, "0307"), ("04d9:a31c", "Mouse", {})])
    check("another: only the known release is the M99 Pro", sorted((m.name, m.way, m.family) for m in mice) ==
          [("MSI M99 Pro", catalog.OWN_DRIVER, "holtek-mouse"), *[("Mouse", catalog.NO_WAY, "")] * 2], mice)
    boards = [catalog.dangers(), *computer(Path(folder) / "shared", [("3151:5029", "Some board", {0: MOUSE}), ("258a:0049", "Lamp board", {1: LAMPS}),
                                                                      ("3151:4011", "Dongle", {}), ("258a:1007", "Game Mouse", {0: MOUSE})])]
    danger, by = boards[0], {device.id: device for device in boards[1:]}
    reported = [("03f0:0f8f", "Pointer"), ("0951:1727", "Pointer"), ("258a:0059", "Board")]
    check("shared: the numbers with a report of harm", all(device.way == catalog.NO_WAY and device.note for device in computer(Path(folder) / "reported",
          [(id, name, {interface: MOUSE for interface in range(4)}) for id, name in reported])), reported)
    check("shared: OpenRGB is not offered, the danger is named", all((by[id].name, by[id].kind, by[id].way, by[id].ways, by[id].note, by[id].family) ==
          (name, "unknown", catalog.NO_WAY, (), danger[id], "") for id, name in (("3151:5029", "Some board"), ("258a:1007", "Game Mouse")))
          and "erase a memory chip" in danger["3151:5029"] and "moving the pointer" in danger["258a:1007"], by)
    marked = computer(Path(folder) / "shared raw", [(number, "Board", {1: RAW}) for number in danger], serial="vial:f64c2b3c")
    check("shared: not taken by a driver that recognizes its devices itself", len(marked) == len(danger) and not any(device.ways or device.family for device in marked), marked)
    check("shared: a device's own standard stays, and so does the number next to it", by["258a:0049"].ways == ("HID LampArray",)
          and by["258a:0049"].note == danger["258a:0049"] and (by["3151:4011"].way, by["3151:4011"].ways, by["3151:4011"].note) == (catalog.NO_WAY, (), NOT_YET), by)
    two = {"fff0:0009": [{"id": "fff0:0009", "maker": "M", "name": name, "kind": "mouse", "family": "razer", "proof": "written", "when": {"product": product}}
                         for name, product in (("A", "One"), ("B", "Two"), ("C", "Two"))]}
    listed_, catalog.products = catalog.products, lambda: two
    names = [catalog.describe("fff0:0009", "", name, product=name).way for name in ("One", "Two", "Three")]
    one = catalog.describe("fff0:0009", "", "One", product="One")
    catalog.products = listed_
    check("another: two products of one number", (one.name, names) == ("A", [catalog.OWN_DRIVER, catalog.NO_WAY, catalog.NO_WAY]), (one, names))
    boards = [("feed:0001", "Board", {0: MOUSE, 1: RAW}), ("feed:0002", "Lamps", {1: LAMPS}), ("feed:0003", "Keys too", {1: RAW + bytes.fromhex("05010906a101c0")})]
    marked, plain = (computer(Path(folder) / name, boards, serial=serial) for name, serial in (("marked", "vial:f64c2b3c PRIVATE1"), ("plain", "PRIVATE1")))
    ways = [{device.id: (device.name, device.way, device.family) for device in found} for found in (marked, plain)]
    check("itself: known by its mark and its usage", ways[0]["feed:0001"] == ("Board", catalog.OWN_DRIVER, "vialrgb") and ways[0]["feed:0002"][2] == ways[0]["feed:0003"][2] == ""
          and "vialrgb" not in [family for *_, family in ways[1].values()], ways)
    check("itself: the family that asks for more comes first", (more := {device.id: device.family for device in computer(Path(folder) / "makers", [("3434:0001", "K", {1: RAW}), *boards], serial="")})
          == {"3434:0001": "keychron", "feed:0001": "via", "feed:0002": "", "feed:0003": ""}, more)
    check("itself: the serial text is nowhere", "PRIVATE1" not in repr(marked) and "f64c2b3c" not in repr(marked), marked)
    said = computer(Path(folder) / "report", [("fff0:0001", "Lamp", {0: MOUSE, 1: LAMPS}, "0102")], ask=lambda: catalog.report("fff0:0001"))
    check("report", LAMPS.hex() in said and '"0102"' in said and '"fff0:0001"' in said and "PRIVATE1" not in said, said)
    # Windows
    answer = json.dumps([{"id": f"{bus}\\VID_{id}{more}\\X{number}", "class": kind, "name": name} for id, kind, name in
                         (("1532&PID_0287", "Keyboard", "Razer BlackWidow V4"), ("04D9&PID_A31C", "Mouse", "USB Gaming Mouse"))
                         for number, (bus, more) in enumerate((("USB", ""), ("HID", "&MI_00")))])
    search, detect.search, sys.platform = detect.search, lambda: list(detect._windows(answer)), "win32"
    asked, catalog.computer = catalog.computer, lambda: {"board": "", "model": ""}  # winreg is on Windows alone
    windows = {device.id: device for device in catalog.connected()}
    detect.search, sys.platform, catalog.computer = search, platform, asked
    check("windows", windows["1532:0287"].ways == ("Razer Chroma",) and windows["04d9:a31c"].ways == ("MSI lighting HID",), windows)

# The lists that are written by hand.
found = [*products.problems(products._read("families"), products._read("makers"), products._shared())]
check("lists: nothing is wrong", not found and len(products.products()) >= 5, found)
FAMILY = {"name": "F", "driver": "backends.razer", "bus": "usb", "systems": ["linux"], "control": "zones", "keeps": False, "power": "maker", "fps": 30, "danger": "", "sources": ["x"], "note": ""}
PRODUCT = {"id": "fff0:0001", "name": "P", "kind": "mouse", "family": "f", "proof": "written"}


def wrong(family=(), product=(), more=()):
    """How many problems one changed value causes. None as a value leaves it out."""
    changed = [{key: value for key, value in {**old, **dict(new)}.items() if value is not None} for old, new in ((FAMILY, family), (PRODUCT, product))]
    return len([*products.problems({"f": changed[0]}, {"m": {"maker": "M", "products": [changed[1], *more]}})])


release = {"when": {"release": "0100"}}
mistakes = [
    wrong(family={"driver": "backends.nothing"}), wrong(family={"driver": "../../x"}), wrong(family={"bus": "air"}), wrong(family={"control": "all"}),
    wrong(family={"systems": ["dos"]}), wrong(family={"sources": []}), wrong(family={"keeps": "no"}), wrong(family={"fps": None}), wrong(family={"fps": 0}), wrong(family={"fps": 100}), wrong(family={"danger": None}),
    wrong(family={"needs": ["release"]}), wrong(product={"id": "FFF0:0001"}), wrong(product={"kind": "lamp"}), wrong(product={"proof": "sure"}),
    wrong(product={"family": "g"}), wrong(product={"when": {"release": "1.0"}}), wrong(product=release, more=[{**PRODUCT, "name": "Q"}]),
    wrong(family={"power": None}), wrong(family={"power": "sun"}), wrong(family={"outputs": [2, 30]}), wrong(product={"outputs": [2, 30]}), wrong(family={"power": "port"}),
    wrong(family={"power": "port", "amps": {"each": 0, "all": None, "source": "https://x"}}), wrong(family={"power": "port", "amps": {"each": 3, "source": "https://x"}}),
    wrong(family={"power": "port", "amps": {"each": 3, "all": None, "source": ""}})]
check("lists: 26 mistakes, each found once", mistakes == [1] * 26, mistakes)
right = {"power": "port", "outputs": [2, 30], "amps": {"each": 3, "all": 7.5, "source": "https://x"}}
check("lists: plugs with a figure pass", not wrong(family=right) and not wrong(product={"amps": right["amps"]}, family=right))
native, told, unlike = ROOT / "v4/native", {own["id"]: own.get("outputs") or products.families()[own["family"]].get("outputs") for found in products.products().values() for own in found}, []
for id, own in ((own["id"], products.families()[own["family"]]) for found in products.products().values() for own in found):
    code = (native / f"{own['native']}.c").read_text() if own.get("native") else ""
    want = None
    if ("-ENODATA" in code or "hl_told(" in code) and own["driver"] == "backends.hid":
        row = re.search(rf"\{{0x{id[:4]}, 0x{id[5:]}, \d+, (\d+), \d+, \d+, (\d+),", code, re.I)
        board = re.search(rf"\{{0x{id[5:]}, \d+, \{{[\d, ]+\}}, ([^}}]+)\}}, /\*", code, re.I)  # a table with a set of headers for each board
        other = re.search(r"== 0x(\w+) \? (\d+) : (\d+);", code)  # one product has another number of headers
        headers = re.search(rf"\{{0x{id[:4]}, 0x{id[5:]}, (\d+)\}}", code, re.I) or re.search(r"(?:HEADERS|OUTPUTS) = (\d+)|HEADERS\[\] = \{([\d, ]+)\}", code)
        want = [int(n) for n in row.groups()] if row else [len(re.findall(r"\bR\d", board[1])), int(re.search(r"\bMOST = (\d+)", code)[1])] if board else [
            int(other[2 if other[1].lower() == id[5:] else 3]) if other else int(headers[1] or len(headers[2].split(","))), int(re.search(r"\bMOST = (\d+)", code)[1])]
    if told[id] != want:
        unlike.append((id, told[id], want))
check("outputs", not unlike and sum(map(bool, told.values())) >= 23, unlike)
notes = {"white": "soft white stays until it is unplugged", "last": "the last color stays until it is unplugged"}
unlike = {name: family.get("after") for name, family in products.families().items() if family.get("after") != next((key for key, words in notes.items() if words in family.get("note", "")), None)}
check("after", not unlike, unlike)
UNKNOWN = {"wooting", "hyperx-eve", "hyperx-origins-2", "hyperx-pulsefire", "hyperx-surge", "roccat-kone-aimo", "steelseries-qck", "steelseries-apex-wireless",
           "vialrgb", "govee", "lifx", "wiz", "elk", "sp6xx", "razer-kraken-v4", "nzxt-lift", "gigabyte-aorus-m2", "roccat-elo", "alienware-keyboards", "creative-g6", "steelseries-apex-m750", "roccat-horde",
           "aorus-laptop", "dark-project", "elgato", "gamesir-nova2", "hp-omen", "intel-arc-a770", "kasa", "lego-toypad", "poseidon-z", "xpg-summoner",
           "corsair-hydro", "lianli-uni", "skydimo", "coolermaster-mm712", "coolermaster-monitor", "coolermaster-gpu", "instant-mouse",
           "asus-aura-gpu", "galax-gpu", "palit-gpu", "corsair-memory"}
unlike = {name: family["keeps"] for name, family in products.families().items() if [*re.findall(r"Stored: (no|yes|not known)[,.] [\w\"]", family["danger"])] !=
          [{True: "yes", False: "no"}.get(family["keeps"], "not known")] or (family["keeps"] == "unknown") != (name in UNKNOWN)}
check("stored", not unlike, unlike)
check("lists: the former field for OpenRGB", wrong(product={"id": "1e71:2001", "openrgb": ["x"]}) == 1 and wrong(product={"id": "1e71:2001"}) == 0)
mistakes = [wrong(family={"match": match}) for match in ({}, {"usage": "ff60"}, {"usage": "ff60:0061", "vendor": "3434:0001"}, {"usage": "ff60:0061", "name": "x"})]
check("lists: a wrong match is found", mistakes == [1] * 4 and not wrong(family={"match": {"usage": "ff60:0061", "vendor": "3434", "serial": "x"}}), mistakes)
check("lists: right ones pass", wrong() == wrong(family={"needs": ["release"]}, product=release, more=[{**PRODUCT, "when": {"release": "0200"}}]) == 0)
SHARED = {"ids": ["fff0:0002"], "danger": "x", "sources": ["x"]}
mistakes = [len([*products.problems({"f": FAMILY}, {"m": {"maker": "M", "products": [PRODUCT]}}, [{**SHARED, **new}])]) for new in (
    {}, {"danger": ""}, {"sources": []}, {"danger": None}, {"ids": ["FFF0:0002"]}, {"ids": ["fff0:0002"] * 2}, {"ids": ["fff0:0001"]}, {"openrgb": ["x"]})]
check("shared: 7 mistakes, each found once", mistakes == [0] + [1] * 7, mistakes)

drivers = {device.id for device in razer.DEVICES.values()} | {steelseries.LaptopKeyboard.device.id, steelseries.RearLights.device.id, setup.MOUSE_ID}
hids = {(*own["id"].split(":"), f"{own['interface']:x}") for found in products.products().values() for own in found
        if products.families()[own["family"]]["driver"] == "backends.hid" and not products.families()[own["family"]].get("helper")}  # this backend takes what the list says, and the root script the interface
drivers |= {f"{vendor}:{product}" for vendor, product, _ in hids}
helped = {id for id, found in products.products().items() for own in found if products.families()[own["family"]].get("helper")}  # only native/key_light.c opens these: no rule names them
linux = {"054c:05c4", "054c:09cc", "054c:0ba0", "054c:0ce6", "054c:0df2", "046d:c21c", "046d:c22d", "046d:c22e"}
# graphics cards and memory: what the program that runs as root takes, see bus_check.py
inside = {f"{maker}:{model}" for maker, model in re.findall(r"^CARD\(\w+, \w+, 0x(\w{4}), 0x(\w{4}),", (ROOT / "v4/native/bus_cards.h").read_text(), re.M)} | {"029e:0058"}
check("drivers", hids <= set(setup.LIGHTS) and drivers | linux | helped | inside == set(products.products()) and not drivers & linux and helped and not helped & (drivers | linux)
      and not inside & (drivers | linux | helped)
      and {id for id, found in products.products().items() for own in found if own["family"] == "kernel"} == linux and {f"{vendor}:{product}" for vendor, product, _ in setup.LIGHTS} | {setup.MOUSE_ID} == drivers
      and steelseries.BOARDS == {own["when"]["board"] for found in products.products().values() for own in found if own["family"] == "steelseries-laptop"}, drivers)

# The file, counted in other ways.
check("names: no id twice under one name", len({(row[0], row[1]) for row in ROWS}) == len(ROWS) and all(row[1] and re.fullmatch(r"\w{4}:(\w{4}|\*)", row[0]) for row in ROWS))


def number(text):
    """The value of a C expression made of numbers and |."""
    parts = text.replace("(", "").replace(")", "").split("|")
    return sum({int(part, 8 if re.fullmatch(r"\s*0[0-7]+\s*", part) else 0) for part in parts})  # the bits of an id don't overlap


if RGB and shutil.which("cc"):
    text = "\n".join(path.read_text(errors="replace") for path in sorted((RGB / "Controllers").rglob("*.cpp")))
    lines = re.findall(r"^[ \t]*REGISTER_(?:HID_|HID_WRAPPED_|USB_SERIAL_|WOOTING_)DETECTOR\w*[ \t]*\(", text, re.M)
    untested = len(re.findall("REGISTER_", text.split("#ifdef ENABLE_UNTESTED_MYSTIC_LIGHT")[1].split("#endif")[0]))
    check("count rgb: grep", len(lines) == FILE["openrgb"]["registrations"] + untested, (len(lines), FILE["openrgb"]["registrations"], untested))
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder)  # the sources without the headers of other projects, which the preprocessor would miss
        files = [path for path in (RGB / "Controllers").rglob("*") if path.suffix in (".h", ".cpp")] + [RGB / "DetectionManager.h"]
        names = {path.name for path in files}
        for path in files:
            (copy / path.relative_to(RGB)).parent.mkdir(parents=True, exist_ok=True)
            (copy / path.relative_to(RGB)).write_text(re.sub(
                r'^[ \t]*#[ \t]*include[ \t]*(?:<.*|"([^"]+)".*)$', lambda m: m[0] if m[1] and Path(m[1]).name in names else "",
                path.read_text(errors="replace"), flags=re.M))
        include = [f"-I{folder}" for folder in sorted({(copy / path.relative_to(RGB)).parent for path in files})]
        devices, unread = {}, []
        for path in files:
            source = copy / path.relative_to(RGB)
            if path.suffix != ".cpp" or "REGISTER_" not in source.read_text():
                continue
            enums = dict(re.findall(r"^\s+(LENOVO_\w+)\s*=\s*(\w+)", source.read_text(), re.M))  # the preprocessor leaves these alone
            for system in (["-D__linux__"], ["-U__linux__", "-D_WIN32"]):
                run = subprocess.run(["cc", "-E", "-P", "-w", "-x", "c++", "-nostdinc", *system, *include, source], capture_output=True, text=True)
                unread += [run.stderr] if run.returncode else []
                for kind, name, rest in re.findall(r'static\s+(HIDDeviceDetector|HIDWrappedDeviceDetector|USBSerialDeviceDetector)\s+\w+\(\s*'
                                                   r'"([^"]*)"\s*,\s*\w+\s*,\s*(.*?)\)\s*;', run.stdout, re.S):
                    vendor, product, *places = (enums.get(part.strip(), part.strip()) for part in rest.split(","))
                    if vendor == "-1":
                        continue  # any device with HID LampArray
                    try:
                        id = f"{number(vendor):04x}:{'*' if product == '-1' else format(number(product), '04x')}"
                        devices.setdefault(id, {}).setdefault(name, set()).add(
                            "serial" if kind[0] == "U" else "bus" if len(places) > 3 else
                            "/".join("*" if place == "-1" else f"{number(place):x}" for place in places))
                    except ValueError:
                        unread.append((name, rest))
    mine = {}
    for id, name, _, _, by in ROWS:
        for project in LISTED & set(by):
            mine.setdefault(id, {})[name] = {"bus" if place in ("usb", "bluetooth") else place for place in re.findall(r"usb|bluetooth|\S+", by[project])}
    check("count rgb: the C preprocessor reads everything", not unread, unread[:3])
    more = set(mine) - set(devices)
    rules = {f"{v}:{p}".lower() for v, p in re.findall(r'idVendor\}==\\"(\w{4})\\".{0,40}?idProduct\}==\\"(\w{4})', text)}
    check(f"count rgb: the preprocessor finds {len(devices)} ids, the file has them and {len(more)} from udev rules and amBX",
          len(devices) > 1000 and not set(devices) - set(mine) and more - rules == {"0471:083f"}, (set(devices) - set(mine), more - rules))
    both = {row[0] for row in ROWS if any(key.startswith("openrazer") for key in row[4])}
    wrong = {id for id in devices if id not in both and not set(devices[id]) <= set(mine.get(id, {}))}
    check("names: OpenRGB's, word for word", not wrong, wrong)
    any_ = {"*/*/*"}
    wrong = {id: (set().union(*devices[id].values()), set().union(*mine[id].values())) for id in devices
             if id in mine and set().union(*devices[id].values()) - any_ != set().union(*mine[id].values()) and "bus" not in set().union(*mine[id].values())}
    check("count rgb: the same interfaces and usage pages", not wrong, list(wrong.items())[:4])
else:
    skip("count rgb", "set OPENRGB_SRC, and have cc")

if RAZER:
    classes = "\n".join(path.read_text() for path in (RAZER / "daemon/openrazer_daemon/hardware").glob("*.py"))
    products = {f"1532:{int(id, 16):04x}" for id in re.findall(r"^\s+USB_PID = (0x\w+)", classes, re.M)}
    entries = {row[0]: row for row in ROWS if any(key.startswith("openrazer") for key in row[4])}
    lines = len(re.findall(r"^\s+USB_PID = ", classes, re.M))
    check(f"count razer: {lines} classes", lines == len(entries) == len(products), (lines, len(entries)))
    rules = {f"1532:{id}" for id in re.findall(r"\b[0-9a-f]{4}\b", (RAZER / "install_files/udev/99-razer.rules").read_text().lower())} - {"1532:1532"}
    check("count razer: OpenRazer's udev rules", rules == set(entries), rules ^ set(entries))
    readme = (RAZER / "README.md").read_text()
    nameless = {id for id, row in entries.items() if not re.search(rf"\| *{re.escape(row[1])} *\| *{id}", readme, re.I)}
    check("names: OpenRazer's, word for word", nameless <= {"1532:027a"}, nameless)
else:
    skip("count razer", "set OPENRAZER_SRC")

if RGB and RAZER:
    kinds = {"MOUSEMAT": "mousepad", "HEADSET_STAND": "headset stand", "LEDSTRIP": "strip"}
    table = (RGB / "Controllers/RazerController/RazerDevices.cpp").read_text()
    numbers = dict(re.findall(r"#define\s+(RAZER_\w+_PID)\s+(0x\w+)", (RGB / "Controllers/RazerController/RazerDevices.h").read_text()))
    rgb = {f"1532:{int(numbers[name], 16):04x}": kinds.get(kind, kind.lower()) for name, kind in
           re.findall(r"\b(RAZER_\w+_PID),\s*DEVICE_TYPE_(\w+)", table) if name in numbers}
    common = set(rgb) & set(entries)
    # OpenRazer has no word for laptops, docks, strips, speakers and so on. It calls the first keyboards and the
    # rest accessories, and "core" is Razer's box for a graphics card.
    differ = {id: (rgb[id], entries[id][3]) for id in common if rgb[id] != entries[id][3]}
    says = {f"1532:{int(id, 16):04x}": kind for id, kind in re.findall(r"USB_PID = (0x\w+)(?:(?!USB_PID).)*?get_device_type_(\w+)", classes, re.S)}
    odd = {id: (rgb[id], says[id]) for id in common & set(says) if rgb[id] != {"mousemat": "mousepad"}.get(says[id], says[id])
           and (rgb[id], says[id]) != ("laptop", "keyboard") and says[id] not in ("accessory", "core")}
    check(f"agree: {len(common)} Razer devices in both, none of another kind but laptops, accessories and cores", len(common) > 100 and not odd, odd)
    check("agree: the file follows OpenRGB's kinds there", not differ, differ)

print(f"Catalog check: {'PASS' if all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
sys.exit(not all(results))
