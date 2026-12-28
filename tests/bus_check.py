#!/usr/bin/env python3
"""Check the lights on graphics cards and memory modules from the lists to the chip: the app's own backend and hub, the program that runs as root, and a
computer in a temporary folder with a bus in memory (tests/native/bus_light_check.c), which notes each write and everything that must not happen. No real
bus, card or module is read or set. What the root program itself refuses is checked by tests/native/bus_light_check.sh.

Pass criteria, written before the first run:
 table     the 83 cards in native/bus_cards.h are the 83 in products/makers, by all four numbers and the family. With OPENRGB_SRC set, both are what
           its detectors list, but for the two cards of Gainward and the 7 of ASUS with Vega and Navi 10, and with the same addresses
 off       a listed card that the user has not switched on, or a list with another one: the program is not started once
 access    switched on, but the program is not installed: the job "bus" is offered and nothing is started
 known     switched on: red through the hub is 07=01 04=ff 05=00 06=00 at address 29, which liquidctl 292dc561 sends. "keeps" is true, though
           nobody knows it: with "unknown" the window would offer moving pictures (after the first run, which asked for "unknown"; the list says that)
 still     60 frames of a moving picture, also when the user allows those for this light: no write. What stands still goes out once
 again     closing writes nothing; the next start with the same color writes nothing and takes no change from the day's count
 effect    its own "breathing" instead of the profile: 07=02 and the profile's color; back to the profile: 07=01. "flashing" is not offered
 back      switched off, after another start that had nothing to send: the four registers from before our first color, once
 failed    a write that is lost, an address that a driver has, all 00, another chip, a computer that stopped in the middle of the last run: a message, and the program is not started again at the next looks
           of this run, at most twice in all. Nothing is written but in the lost one
 limit     six changes in a minute, the seventh is not sent, and the message says when the next one is
 beside    another program that knows such cards runs: the program is not started
 memory    two modules of Corsair with "CMR": both get a4=00 b0=ff b1=00 b2=00 a7=01 a6=00. DDR5, another part, another maker: not offered
 modules   the list of the modules, also of ones that can't be read or say nonsense. The serial number is not in it, and its bytes are never read
 catalog   names the listed card, and no other card; its line says "Graphics card". A USB device with a card's numbers is not taken for one
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if "V4_BUS_CHECK" not in os.environ:  # start again with a made-up computer only
    with tempfile.TemporaryDirectory(prefix="v4-bus-") as folder:
        for name in ("run", "usb"):
            Path(folder, name).mkdir(mode=0o700)
        sys.exit(subprocess.run([sys.executable, "-B", __file__], env={
            **os.environ, "V4_BUS_CHECK": folder, "V4_HIDRAW": f"{folder}/none", "V4_PCI": f"{folder}/pci", "V4_MODULES": f"{folder}/modules",
            "XDG_RUNTIME_DIR": f"{folder}/run", "XDG_CACHE_HOME": f"{folder}/run", "XDG_CONFIG_HOME": f"{folder}/run"}).returncode)
sys.path.insert(0, str(HERE.parent))
from v4.devices import base, catalog, hub, inside, untried, wear  # noqa: E402
from v4.devices.backends import bus  # noqa: E402
from v4.devices.products import families, products  # noqa: E402
from v4.system import setup  # noqa: E402

ROOT = Path(os.environ["V4_BUS_CHECK"])
wear.STILL = .3  # seconds, and not 5: the check would take minutes
untried.PROC = ROOT / "proc"
bus.COMMAND[:] = [str(ROOT / "stand-in"), str(ROOT)]
CARD, RED = "1043:85d8", b"\xff\0\0"  # the first of the list, with its chip at 29
KNOWN = "29:07=01 29:04=ff 29:05=00 29:06=00 "
results, installed = [], True
setup.done = lambda job, untried=True, real=setup.done: installed if job == "bus" else real(job, untried)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)


def computer(what, *fault):
    """Another computer, with nothing counted and nothing remembered."""
    subprocess.run([ROOT / "stand-in", ROOT, "make", str(what), *fault], check=True)
    for name in ("sent", "runs"):
        (ROOT / name).write_text("")
    for folder in ROOT.joinpath("run").iterdir():
        shutil.rmtree(folder) if folder.is_dir() else folder.unlink()
    started()


def started():
    """The app starts again."""
    inside.cards.cache_clear(), inside.modules.cache_clear(), bus._failed.clear(), bus._lit.clear()


def said(name):
    return (ROOT / name).read_text()


def runs(word=""):
    return sum(line.startswith(word) for line in said("runs").splitlines())


def wait_for(condition, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(.02)
    return False


def find(**options):
    try:
        return bus.find(set(), options)
    except (base.NotReady, OSError) as error:
        return error


def lit(*on, count=1, **options):
    h = hub.Hub({"untried": {"on": list(on)}, **options}, {"bus": bus.find})
    wait_for(lambda: len(h.devices) >= count, 5)
    return h


def show(h, color, id=CARD, sent=None):
    """Draw it again and again, as the service does, until `sent` writes are noted and a moment longer, or for 3 seconds."""
    def drawn():
        h.draw({id: bytes(color)})
        return sent and len(said("sent").split()) >= sent
    wait_for(drawn, 8 if sent else 3)
    wait_for(lambda: h.draw({id: bytes(color)}), 1.2)


subprocess.run([os.environ.get("CC", "gcc"), "-std=gnu11", "-O1", "-Wno-unused-result", "-o", ROOT / "stand-in", HERE / "native/bus_light_check.c"], check=True)

FAMILY = {"ASUS": "asus-aura-gpu", "GALAX": "galax-gpu", "PALIT": "palit-gpu"}
rows = re.findall(r"^CARD\(0x(\w{4}), 0x(\w{4}), 0x(\w{4}), 0x(\w{4}), 0x(\w\w), (\w+)\)", (HERE.parent / "v4/native/bus_cards.h").read_text(), re.M)
table = {(f"{c}:{d}", f"{a}:{b}", FAMILY[family]): int(at, 16) for a, b, c, d, at, family in rows}
listed = [(id, one["when"].get("pci"), one["family"]) for id, found in products().items() for one in found if one["family"] in FAMILY.values()]
check("table", len(rows) == len(table) == len(listed) == 83 and set(listed) == set(table), f"{len(rows)} cards, {len(listed)} products")
source = os.environ.get("OPENRGB_SRC")
if source:
    numbers = {name: int(value, 16) for name, value in re.findall(r"#define\s+(\w+)\s+(0x[0-9A-Fa-f]+)", Path(source, "pci_ids/pci_ids.h").read_text())}
    theirs, apart = {}, []
    for family, file in ("ASUS", "AsusAuraGPU"), ("GALAX", "GalaxGPU"), ("PALIT", "PalitGPU"):
        text = Path(source, f"Controllers/{file}Controller/{file}ControllerDetect.cpp").read_text()
        for name, *words in re.findall(r'^\s*REGISTER_I2C_PCI_DETECTOR\("([^"]+)",\s*\w+,\s*(\w+),\s*(\w+),\s*(\w+),\s*(\w+),\s*(\w+)\)', text, re.M):
            a, b, c, d, at = (numbers[word] if word in numbers else int(word, 16) for word in words)
            if at not in (0x29, 0x2A, 0x23, 0x08):  # the newer cards of Galax and Palit, which are another kind
                continue
            if name.startswith("Gainward") or (a, b) in ((0x1002, 0x687F), (0x1002, 0x731F)):
                apart.append(name)
            else:
                theirs[f"{c:04x}:{d:04x}", f"{a:04x}:{b:04x}", FAMILY[family]] = at
    check("table", theirs == table and len(apart) == 9, f"{len(theirs)} in their detectors, left out: {', '.join(apart)}")
else:
    print("SKIP  table    against the source: OPENRGB_SRC is not set")

computer(0)
messages = [find(), find(untried=[]), find(untried=["1043:8611"]), find(on=[CARD])]
check("off", all("nobody has tried" in str(m) for m in messages) and not runs(), messages[0])
installed = False
no = find(untried=[CARD])
installed = True
check("access", getattr(no, "fix", "") == "bus" and not runs(), no)

h = lit(CARD)
facts = h.lights().get(CARD, {})
show(h, RED, sent=4)
check("known", said("sent") == KNOWN and facts.get("steady") and facts.get("keeps") is True and families()["asus-aura-gpu"]["keeps"] == "unknown" and facts.get("proof") == base.WRITTEN, said("sent"))
h.adopt({"untried": {"on": [CARD]}, "moving": {"on": [CARD]}})
for i in range(60):
    h.draw({CARD: bytes((i, 255 - i, 9))})
    time.sleep(.03)
moving = said("sent")[len(KNOWN):]
show(h, (59, 196, 9), sent=7)
check("still", not moving and said("sent")[len(KNOWN):] == "29:04=3b 29:05=c4 29:06=09 ", f"moving: {moving!r}, then {said('sent')[len(KNOWN):]}")
before, count, day = said("sent"), len(wear.changes(f"changes-{CARD.replace(':', '-')}.json")), runs("set")
h.close()
started()
h = lit(CARD)
show(h, (59, 196, 9))
check("again", said("sent") == before and runs("set") == day == 2 and len(wear.changes(f"changes-{CARD.replace(':', '-')}.json")) == count == 2, f"{runs('set')} changes, {count} counted")

h.adopt({"untried": {"on": [CARD]}, "bus": {"effect": "breathing"}})
show(h, (59, 196, 9), sent=8)
one, effects = said("sent")[len(before):], h.lights()[CARD]["effects"]
h.adopt({"untried": {"on": [CARD]}, "bus": {}})
show(h, (59, 196, 9), sent=9)
check("effect", one == "29:07=02 " and said("sent")[len(before):] == "29:07=02 29:07=01 " and set(effects) == {"breathing", "cycle"}, f"{said('sent')[len(before):]}, offered {sorted(effects)}")
before = said("sent")
h.close()
started()
h = lit(CARD)
show(h, (59, 196, 9))
h.adopt({"untried": {"on": []}})
wait_for(lambda: said("sent") != before)
time.sleep(4)  # another look
check("back", said("sent")[len(before):] == "29:07=02 29:04=01 29:05=02 29:06=03 " and not h.devices, said("sent")[len(before):])
h.close()

for fault, words, writes in ("lost", "did not take the color", 4), ("busy", "Linux itself uses", 0), ("zeros", "not the light", 0), ("other", "not the light", 0), ("stopped", "computer stopped", 0):
    computer(0, fault)
    h = lit(CARD)
    for _ in range(12):
        h.draw({CARD: RED})
        time.sleep(.5)
    why = " ".join(map(str, (h.why, h.problems, h.lights())))
    check("failed", words in why and ("for good" if fault == "stopped" else "until V4 Lighting starts again") in why and len(said("sent").split()) == writes and 1 <= runs() <= 2 and runs("set") <= 1, f"{fault}: {runs()} starts, sent {said('sent')!r}, {why[:230]}")
    h.close()

computer(0)
h = lit(CARD)
for i in range(1, 8):
    show(h, (i, i, i), sent=4 + 3 * (i - 1) if i < 7 else None)
state = h.lights()[CARD]["state"]
check("limit", runs("set") == 7 and said("sent").split()[-1] == "29:06=06" and re.search(r"At its limit for changes, next in \d+ minutes", state), f"{runs('set')} asked, last {said('sent').split()[-1]}: {state}")
h.close()

computer(0)
theirs = untried.PROC / "999999"
theirs.mkdir(parents=True)
(theirs / "stat").write_text("999999 (openrgb) S 1 999999 999999 0")
(theirs / "comm").write_text("openrgb\n")
waits = find(untried=[CARD])
shutil.rmtree(untried.PROC)
check("beside", "is running" in str(waits) and not runs(), waits)

computer("memory")
h = lit(bus.MEMORY)
show(h, RED, bus.MEMORY, 12)
each = "{0}:a4=00 {0}:b0=ff {0}:b1=00 {0}:b2=00 {0}:a7=01 {0}:a6=00 "
sent = said("sent")
h.close()
started()
h = lit(bus.MEMORY)
show(h, RED, bus.MEMORY)
h.adopt({"untried": {"on": []}})
time.sleep(4)
check("memory", sorted(sent.split()) == sorted((each.format("58") + each.format("5a")).split()) and said("sent") == sent, f"{sent}, after another start and switching off: {said('sent')[len(sent):]!r}")
h.close()


def module(name, driver, data):
    folder = ROOT / "modules" / name
    folder.mkdir(parents=True)
    (folder / "name").write_text(driver + "\n")
    if data is not None:
        (folder / "eeprom").write_bytes(data)


def spd(type_, size, maker, at, part, serial=b"SeRi"):
    data = bytearray(size)
    data[2], data[at:at + 2], data[at + 2:at + 9] = type_, bytes.fromhex(maker), b"\0\0\0" + serial
    start = at + 9
    data[start:start + 20] = part.encode().ljust(20)
    return bytes(data)


computer("memory")
offered = []
for driver, type_, size, maker, at, part in (("spd5118", 0x12, 1024, "029e", 512, "CMR32GX5M2B5600C36"), ("ee1004", 0x0C, 512, "029e", 320, "CMK16GX4M2B3200C16"), ("ee1004", 0x0C, 512, "80ad", 320, "CMR16GX4M2C3000C15")):
    shutil.rmtree(ROOT / "modules")
    module("7-0050", driver, spd(type_, size, maker, at, part))
    inside.modules.cache_clear()
    offered += bus.there()
check("memory", not offered, f"others: {offered}")
shutil.rmtree(ROOT / "modules")
module("7-0050", "ee1004", spd(0x0C, 512, "029e", 320, "CMR16GX4M2C3000C15"))
module("7-0051", "spd5118", spd(0x12, 1024, "0198", 512, "KF556C40-16"))
module("7-0052", "spd5118", spd(0x12, 1024, "80ad", 512, "X")[:128])  # some boards don't let Linux read more
module("7-0053", "ee1004", bytes(512))
module("7-0054", "ee1004", spd(0x0C, 512, "7f7f", 320, "\x1b[31mA\x07B"))
module("7-0055", "ee1004", None)
module("7-0056", "at24", spd(0x0C, 512, "029e", 320, "NOT A MODULE"))
module("7-0036", "ee1004", spd(0x0C, 512, "029e", 320, "ANOTHER ADDRESS"))
read, whole = [], inside._read
inside._read = lambda file, first, end: read.append((first, end)) or whole(file, first, end)
inside.modules.cache_clear()
told = inside.told()
serial = [*range(325, 329), *range(517, 521)]
check("modules", told == ["Memory module 1: Corsair CMR16GX4M2C3000C15, DDR4", "Memory module 2: Kingston KF556C40-16, DDR5", "Memory module 3: maker not known, part number not readable, DDR5",
                          "Memory module 5: maker not known, [31mA B, DDR4"] and "SeRi" not in json.dumps([told, inside.modules()]) and not any(first <= at < end for first, end in read for at in serial), told)
inside._read = whole

computer(0)
other = ROOT / "pci/0000:03:00.0"
other.mkdir()
for name, number in {"vendor": "10de", "device": "2684", "subsystem_vendor": "1043", "subsystem_device": "88e2"}.items():  # a card that is not on the list
    (other / name).write_text(f"0x{number}\n")
usb = ROOT / "usb/1-1"
usb.mkdir(parents=True)
for name, text in {"idVendor": "1043", "idProduct": "8611", "product": "A stick"}.items():
    (usb / name).write_text(text + "\n")
started()
catalog.USB, catalog.HID, catalog.DMI, catalog.TTY = ROOT / "usb", ROOT / "none", ROOT, ROOT / "none"
found = {one.id: one for one in catalog.connected()}
card, stick = found[CARD], found["1043:8611"]
check("catalog", set(found) == {CARD, "1043:8611"} and (card.port, card.kind, card.way) == (catalog.CARD, "gpu", catalog.OWN_DRIVER) and catalog.untried(card)
      and catalog.OWN_DRIVER not in stick.ways, f"{card.port}: {card.name}; the USB stick: {stick.way}")

check("nothing", not said("wrong"), f"that must not happen: {said('wrong')!r}")
print("Bus check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
