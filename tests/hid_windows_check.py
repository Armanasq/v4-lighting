#!/usr/bin/env python3
"""Checks how the drivers on native/hid_light.h reach devices on Windows (native/hid_windows.c, system/windows_hid.py), against made-up
ones: support/fake_hid_windows.c stands for the calls to Windows. No real device is listed or opened. What each driver sends is checked by
families_check.py. Nothing here says how Windows or a real device behave.

    python tests/hid_windows_check.py

Pass criteria, written before the first run:
 guard      with V4_HIDRAW set, as for checks, the app's own library lists nothing
 build      every driver that a family for Windows names is in the one library with all seven functions; msi_board is not
 never      the MSI Titan's lights (1038:113a, 1038:1146), GG's device beside them (1038:2054) and the M99 Pro (04d9:a31c): not listed, no
            handle is ever made for them, every driver refuses them, nothing is sent, also with a product list that names one. A device
            that hides such a number from its instance id is not opened for reading or writing. C and Python name the same ones
 keys       an interface with a collection that can report keys, or a field of the keyboard page, is not listed or opened, and no handle
            to it may read or write
 usb        a device on another bus is not listed or opened
 access     a mouse collection is never opened for reading, and no more access is asked than the reports need
 lengths    a report goes out in the declared length, filled up with zeros, to the collection that declares its number. A longer one, another
            number and another kind are refused, and nothing is sent. An output report of a device without numbers that begins with another byte
            than 0 gets the 0 in front, as hidraw takes it; a feature report so is refused. A feature and an input report come back as hidraw
            gives them
 waits      every wait ends: nothing to hear, a device that is gone, a report that never ends, and one that can't even be taken back
 one        while one process holds a device, another one and a second opening get EBUSY
 described  the description is enough to know what an interface says it is for, and a part of its serial text
 unproven   on Windows every product waits for the user, also one that the list calls tested; a Razer one also while Synapse runs; the app
            looks for these drivers on Windows, and its list names the keyboards that say themselves how they talk
"""
import ctypes
import errno
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if sys.platform != "win32":
    print("SKIP  hid_windows: it is about the Windows side of the drivers")
    sys.exit()

if __name__ == "__main__" and sys.argv[1:2] != ["--hold"]:  # one of those keeps what its parent set
    TEMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    # Never the files or the locks of the user's own V4 Lighting, and no real device
    os.environ.update(V4_HIDRAW=str(Path(TEMP.name, "devices")), XDG_RUNTIME_DIR=TEMP.name, XDG_CONFIG_HOME=TEMP.name, V4_DATA=TEMP.name,
                      LOCALAPPDATA=TEMP.name, PROGRAMDATA=TEMP.name, V4_INSTANCE=f"hidw-{os.getpid()}", HW_FAKE_TAG=str(os.getpid()))

sys.path[:0] = [str(ROOT), str(HERE), str(HERE / "support")]
import fake_windows  # noqa: E402
from families_check import node, sent  # noqa: E402
from families_common import descriptor  # noqa: E402

from v4.system import windows_hid  # noqa: E402

DEVICES = Path(os.environ["V4_HIDRAW"])
results = []
RAW = bytes.fromhex("0660ff0961a1010962150026ff007508952081020963150026ff00750895209102c0")  # QMK's channel
MOUSE = bytes.fromhex("05010902a101850105091901290315002501750195038102c0")  # with number 1
KEYBOARD = bytes.fromhex("05010906a101850405071900296575089506 8100c0".replace(" ", ""))  # with number 4
KEY_FIELD = bytes.fromhex("0600ff0901a101050719002965750895068100c0")  # a maker's collection with a field of the keyboard page
VENDOR = descriptor(0xFF00, 1, ("i", 64, 0), ("o", 64, 0), ("f", 32, 0))
NUMBERED = descriptor(0xFF00, 1, ("f", 8, 2)) + descriptor(0xFF01, 2, ("o", 32, 3), ("i", 16, 3))
RAWINFO, FEATURE_SET, FEATURE_GET = 1, 0x300000, 0x400000


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail else ""), flush=True)


def plug(name, number, description, interface=0, **files):
    folder = DEVICES / name
    folder.mkdir(parents=True)
    (folder / "identity").write_text(f"{number[:4]} {number[5:]} usb-1/input{interface}")
    (folder / "descriptor").write_bytes(description)
    for file, text in files.items():
        (folder / file).write_text(text)
    return folder


def opened(folder):
    """[(collection, access), ...] of every handle that was made for a device, and forget them."""
    path = folder / "opened"
    found = [tuple(map(int, line.split())) for line in path.read_text().splitlines()] if path.exists() else []
    path.unlink(missing_ok=True)
    return found


def layer(path):
    """The fake library, with the functions of the layer that a check asks itself."""
    made = fake_windows.use(path)
    made.t_open.argtypes = [ctypes.c_char_p]
    made.t_write.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_size_t]
    made.t_read.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
    made.t_ioctl.argtypes = [ctypes.c_int, ctypes.c_uint32, ctypes.c_void_p]
    return made


def hold(path, place):
    """Another process that holds a device until its standard input ends."""
    made = layer(path)
    handle = made.t_open(place.encode())
    print(made.t_flock(handle) if handle > 0 else handle, flush=True)
    sys.stdin.read()


def main():
    from v4.devices import catalog, detect, hub, untried
    from v4.devices.backends import hid
    from v4.devices.base import NotReady
    from v4.devices.products import families
    from v4.system import setup

    check("guard", windows_hid.interfaces() == [], "nothing listed")
    build = tempfile.TemporaryDirectory(dir=os.environ["V4_DATA"], ignore_cleanup_errors=True)
    library = fake_windows.build(build.name)
    made = layer(library)

    wanted = {family["native"] for family in families().values() if family["driver"] == "backends.hid" and "win32" in family["systems"]}
    lacking = [f"{name}_hl_{function}" for name in wanted for function in windows_hid.FUNCTIONS if not hasattr(made, f"{name}_hl_{function}")]
    check("build", wanted == set(windows_hid.drivers()) and not lacking and "msi_board" not in wanted and not hasattr(made, "msi_board_hl_open"),
          f"{len(wanted)} drivers; lacking {lacking[:3]}, not named by a family: {set(windows_hid.drivers()) - wanted}")

    def request(handle, number, buffer):
        return made.t_ioctl(handle, number, buffer)

    # ---- never ----
    kept = [plug(f"never{i}{kind}", number, description) for i, number in enumerate(windows_hid.NEVER) for kind, description in (("a", VENDOR), ("b", RAW))]
    control = plug("control", "1111:2222", VENDOR)
    listed = [one[0] for one in windows_hid.interfaces()]
    refused, error, none = [], ctypes.c_int(), (ctypes.c_int * 0)()
    for folder in kept:
        place = node(folder).encode()
        refused += [made.t_open(place) < 0]
        for name in windows_hid.drivers():
            driver = hid.load(name)
            handle = driver.hl_open(place, 0x100, ctypes.byref(error), none, 0)
            refused += [not handle]
    product = {"maker": "M", "name": "Test", "kind": "strip", "family": "blink1", "proof": "tested", "interface": 0}
    real = hid.products
    hid.products = lambda: {**real(), **{number: [{**product, "id": number}] for number in windows_hid.NEVER}}
    seen = [one for one in hid.connected() if one[0] in windows_hid.NEVER]
    lights = []
    try:
        lights = hid.find((), {"untried": list(windows_hid.NEVER)})
    except NotReady:
        pass
    hid.products = real
    touched = [folder.name for folder in kept if (folder / "opened").exists() or sent(folder)]
    handle = made.t_open(node(control).encode())
    named = plug("hidden", "1038:113a", VENDOR, named="1111 3333")
    hidden = made.t_open(node(named).replace("VID_1038&PID_113A", "VID_1111&PID_3333").encode()), [access for _, access in opened(named)], sent(named), [one for one in windows_hid.interfaces() if one[0] == "1038:113a"]
    source = (ROOT / "v4/native/hid_windows.c").read_text()
    in_c = tuple(":".join(pair) for pair in re.findall(r"\{0x(\w{4}), 0x(\w{4})\}", re.search(r"NEVER\[\] = \{(.*)\};", source)[1]))
    check("never", listed == ["1111:2222"] and all(refused) and len(refused) > 8 * 40 and not seen and not lights and not touched and handle > 0
          and hidden[0] == -13 and hidden[1] and not any(hidden[1]) and hidden[2:] == ([], []) and in_c == windows_hid.NEVER,
          f"listed {listed}, {len(refused)} openings refused: {all(refused)}, touched {touched}, hidden number {hidden[:2]}, in C {in_c}")
    made.t_close(handle)

    # ---- keys, usb ----
    wrong = []
    for name, description, error_wanted, files in (("keys", VENDOR + KEYBOARD, -13, {}), ("field", KEY_FIELD + VENDOR, -13, {}),
                                                   ("alone", KEY_FIELD, -13, {}), ("bus", VENDOR, -19, {"bus": "BTHENUM"})):
        folder = plug(name, "1111:4444", description, **files)
        place = node(folder)
        if files:
            place = place.replace("USB\\", "BTHENUM\\", 1)
        got = made.t_open(place.encode())
        access = [access for _, access in opened(folder)]
        there = [one for one in windows_hid.interfaces() if one[3].endswith("\\" + name)]
        if got != error_wanted or any(access) or there or sent(folder):
            wrong.append((name, got, access, len(there)))
        opened(folder)
    check("keys", not [one for one in wrong if one[0] != "bus"], f"wrong: {wrong}")
    check("usb", not [one for one in wrong if one[0] == "bus"], f"wrong: {wrong}")

    # ---- access ----
    composite = plug("composite", "1111:5555", MOUSE + NUMBERED)
    handle = made.t_open(node(composite).encode())
    asked = [one for one in opened(composite) if one[1]]
    check("access", handle > 0 and asked == [(2, 0xC0000000)], f"collections opened with access: {[(top, hex(access)) for top, access in asked]}")

    # ---- lengths ----
    def read(handle, size=128):
        room = ctypes.create_string_buffer(size)
        got = made.t_read(handle, room, size)
        return room.raw[:got] if got >= 0 else got

    def heard(handle):
        return read(handle) if made.t_poll(handle, 500) else None

    def write(handle, data):
        return made.t_write(handle, data, len(data))

    def feature(handle, data):
        return request(handle, FEATURE_SET | len(data), ctypes.create_string_buffer(data, len(data)))

    def question(handle, number, size):
        room = ctypes.create_string_buffer(bytes([number]), size)
        got = request(handle, FEATURE_GET | size, room)
        return room.raw[:got] if got >= 0 else got

    def reports(folder):
        return [(way, bytes(report)) for way, report, _ in sent(folder)]

    plain = plug("plain", "1111:6666", VENDOR, answers="o 000a 0102\na 00 00aabbcc\n")
    one = made.t_open(node(plain).encode())
    got = write(one, b"\0\x0a\x02"), read(one), heard(one), write(one, b"\0" * 65), write(one, b"\0" * 66), write(one, b"\x01\x02"), feature(one, b"\0\x07"), \
        feature(one, b"\0" * 34), question(one, 0, 33), write(one, b"\x01" * 64), write(one, b"\x01" * 65), feature(one, b"\x01\x02")
    out = reports(plain)
    ok = got[0] == 3 and got[2] == b"\x01\x02" + bytes(62) and got[3:8] == (65, -22, 2, 2, -22) and got[8:] == (b"\0\xaa\xbb\xcc", 64, -22, -22) \
        and out == [("o", b"\0\x0a\x02" + bytes(62)), ("o", bytes(65)), ("o", b"\0\x01\x02" + bytes(62)), ("f", b"\0\x07" + bytes(31)), ("a", bytes(33)),
                    ("o", b"\0" + b"\x01" * 64)]
    numbered = plug("numbered", "1111:7777", NUMBERED, answers="o 03 0311223344\na 02 0299\n")
    two = made.t_open(node(numbered).encode())
    got2 = write(two, b"\x03\x05"), heard(two), feature(two, b"\x02\x01\x02"), write(two, b"\x02\x01"), feature(two, b"\x03\x01"), feature(two, b"\x09"), \
        write(two, b"\x03" + bytes(33)), question(two, 2, 9)
    out2 = reports(numbered)
    ok2 = got2[0] == 2 and got2[1] == b"\x03\x11\x22\x33\x44" + bytes(12) and got2[2:7] == (3, -22, -22, -22, -22) and got2[7] == b"\x02\x99" \
        and out2 == [("o", b"\x03\x05" + bytes(31)), ("f", b"\x02\x01\x02" + bytes(6)), ("a", b"\x02" + bytes(8))]
    info = ctypes.create_string_buffer(8)
    check("lengths", one > 0 and two > 0 and ok and ok2 and not request(two, RAWINFO, info) and info.raw == bytes.fromhex("0300000011117777"),
          f"without numbers {got[0]}, {got[3:8]}, {got[9:]}, with numbers {got2[0]}, {got2[2:7]}; {len(out)} and {len(out2)} reports")

    # ---- waits ----
    def timed(call):
        begin = time.monotonic()
        return call(), time.monotonic() - begin

    nothing = timed(lambda: made.t_poll(two, 200))
    silent = timed(lambda: question(one, 0, 20) if (plain / "mute").write_text("") == 0 else None)
    (numbered / "then").write_text("after 1 gone")  # unplugged while its input report is waited for
    write(two, b"\x03\x05")
    gone = timed(lambda: (made.t_poll(two, 2000), write(two, b"\x03\x01")))
    (plain / "stuck").write_text("")
    stuck = timed(lambda: write(one, b"\0\x01"))
    (plain / "deaf").write_text("")
    deaf = timed(lambda: write(one, b"\0\x01"))
    closing = timed(lambda: (made.t_close(one), made.t_close(two)))
    check("waits", nothing[0] == 0 and .15 < nothing[1] < 1 and silent[0] < 0 and silent[1] < 2 and gone[0][0] and gone[0][1] == -19 and gone[1] < 1
          and stuck[0] == -errno.ETIMEDOUT and 4.5 < stuck[1] < 7.5 and deaf[0] == -errno.ETIMEDOUT and 5.5 < deaf[1] < 9 and closing[1] < 2,
          f"nothing {nothing[1]:.2f} s, silent {silent[1]:.2f} s, gone {gone[0]} {gone[1]:.2f} s, stuck {stuck[0]} {stuck[1]:.1f} s, deaf {deaf[0]} {deaf[1]:.1f} s")

    # ---- one ----
    shared = plug("shared", "1111:8888", VENDOR)
    place = node(shared)
    first, second = made.t_open(place.encode()), made.t_open(place.encode())
    mine = made.t_flock(first), made.t_flock(second)
    made.t_close(second), made.t_close(first)
    other = subprocess.Popen([sys.executable, "-B", __file__, "--hold", str(library), place], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    theirs = other.stdout.readline().strip()
    third = made.t_open(place.encode())
    meanwhile = made.t_flock(third)
    made.t_close(third)
    other.stdin.close()
    other.wait(30)
    fourth = made.t_open(place.encode())
    after = made.t_flock(fourth)
    made.t_close(fourth)
    check("one", mine == (0, -16) and theirs == "0" and meanwhile == -16 and after == 0, f"one process {mine}, the other {theirs}, meanwhile {meanwhile}, after it ended {after}")

    # ---- described ----
    for folder in DEVICES.iterdir():
        (folder / "identity").unlink()  # all of the above are unplugged
    plug("qmk", "feed:0001", RAW, interface=1, serial="vial:f64c2b3c PRIVATE", release="0102")
    usage = [(number, name) for number, name, _ in setup.declared("ff60:0061")]
    part = len(setup.declared("ff60:0061", serial="vial:f64c2b3c")), len(setup.declared("ff60:0061", serial="vial:000")), len(setup.declared("ff00:0001"))
    facts = [one[:3] for one in setup.interfaces()]
    check("described", usage == [("feed:0001", "Test")] and part == (1, 0, 0) and facts == [("feed:0001", 1, "0102")], f"{usage}, serial {part}, {facts}")

    # ---- unproven ----
    plug("listed", "fff0:0001", VENDOR)
    hid.products = lambda: {"fff0:0001": [{**product, "id": "fff0:0001"}]}
    proofs = [one["proof"] for _, fitting, *_ in hid.connected() for one in fitting if one["id"] == "fff0:0001"]
    hid.products = real
    untried._programs = lambda: []
    written = {**product, "id": "fff0:0001", "proof": "written"}
    waits = str(hid.refusal(written, {})), hid.refusal(written, {"untried": ["fff0:0001"]})
    razer = {**written, "id": "1532:ffff"}
    untried._programs, untried._seen = lambda: ["razer synapse 3.exe"], (0., ())
    synapse = str(hid.refusal(razer, {"untried": ["1532:ffff"]}))
    untried._programs, untried._seen = lambda: [], (0., ())
    alone = hid.refusal(razer, {"untried": ["1532:ffff"]})
    listed_, catalog.products = catalog.products, lambda: {"fff0:0001": [{**product, "id": "fff0:0001"}]}
    detect.search = lambda: [detect.Found("feed:0001", "", "Test", "Keyboard", "USB"), detect.Found("fff0:0001", "", "Test", "Other", "USB")]
    catalog._windows_lamps = set
    here = {one.id: (one.way, catalog.tried(one), catalog.untried(one), one.family) for one in catalog.connected()}
    catalog.products = listed_
    check("unproven", proofs == ["written"] and "nobody has tried" in waits[0] and waits[1] is None and "Razer Synapse" in synapse and alone is None
          and here == {"feed:0001": (catalog.OWN_DRIVER, False, True, "vialrgb"), "fff0:0001": (catalog.OWN_DRIVER, False, True, "blink1")}
          and "backends.hid" in hub.BACKENDS, f"proof {proofs}, synapse: {synapse[:60]!r}, the list: {here}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--hold"]:
        hold(*sys.argv[2:])
        sys.exit()
    if not fake_windows.compiler():
        print("SKIP  hid_windows: there is no C compiler. py -m pip install ziglang")
        sys.exit()
    main()
    print(f"Windows drivers check: {'PASS' if all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
    sys.exit(not (results and all(results)))
