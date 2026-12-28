#!/usr/bin/env python3
"""Checks every driver on native/hid_light.h against a simulated device. No real one is touched.

    python3 tests/families_check.py [family ...]

On Windows the drivers run over support/fake_hid_windows.c, which stands for the calls to Windows. There every report arrives in the length
that the device declares, filled up with zeros, so zeros at the end of a report don't count. The checks build and never, which are of the C
code alone, run on Linux only, and so do the variants in BRIEF and the families that are not for Windows.

tests/families/<family>.py says what a device should get. It is written from the sources and not from the driver, so the
two can disagree. If the products of a family differ, VARIANTS names some and choose() switches the file to one: "nollie@16".
OUTPUTS are the lights on each output of a hub, and TOLD says that the user enters them because the hub does not. OWN lights
it has even so, and with outputs like those in TOO_MANY it must not be opened. MARK is how many bytes of a frame's first report have no color, and after() how many ms must follow a report.
CHANGED is the one light to change, if not every light of the frame is on the device. ASKS = False: opening asks nothing, but each
report of a frame is answered while the device is awake. ONCE: it has a battery, and no source repeats a frame.
AGAIN: the source repeats a picture that stands still after so many ms. That one does is part "again".
KEEPS: no source shows that it forgets the colors, so the product list must say "keeps".
bare() is for a protocol that numbers its reports: it gives a report with a right checksum back as frame() writes it, and numbered() says
whether the numbers of some reports in a row go on as they must.
BRIEF are variants of a slow family that only get the checks build and never.
KEYED: its interface also reports keys. ALONE: it can report nothing, so Linux makes no device file for it. Such drivers are only for native/key_light.c,
so here they are built as for that, and the app gets them through that program, without pkexec. "others" then also asks that the driver built as for the app is
refused, and that a KEYED one is refused without keys and an ALONE one through a device file.
Pass criteria, written before the first run:

 build      compiles as the app does it, without a warning, and shows only the seven names of hid_light.h
 others     another product, release or interface, and one whose descriptor has keys: not opened, and nothing was sent to it
 sizes      the right product that declares a color report in another length or way (WRONG_SIZES): not opened, and nothing sent
 silent     another device with the same number and interface, as a boot loader can be: a vendor's page FF00, 64 bytes each way, no answer to anything.
            It gets nothing but the questions of OPENING. BLIND says that no source has a question, a page or a size for the family that would
            tell the two apart: then this check says that colors go out
 strangers  the right product with an answer of STRANGERS: not opened, and nothing sent but the questions given there
 boards     (only with OTHER_BOARDS) the right product in a computer whose board, BOARD, has one of these names or none: not opened, and nothing was sent
 opening    exactly the reports of OPENING, and it knows the number of its lights and its version
 twice      while it is open a second opening, as by another copy of the app, gets EBUSY and the device nothing
 frame      a frame with another color for each light gives exactly the reports of frame(); one changed light exactly part()
 still      the same frame 20 times gives nothing more, unless the family repeats it to stay lit, then no sooner than it says
 closing    exactly CLOSING; afterwards every call is an error
 pace       no two reports closer than the family's gap, no two frames closer than its frame gap
 never      every report of NEVER is refused. Of 40000 changed reports each one that may go out is valid() for the sources
 gone       unplugged after each of the first reports: an error within a second, and no crash. A silent device: an error
            within 2 seconds
 real       of the products whose real descriptors are known (support/real_descriptors.json) the driver takes the interface that the list
            names, and none of the others, to which nothing is sent
 silence    (only with ANSWERS_ALL: a device that answers each report of a frame) it falls silent under a moving picture: at most 25 reports and the frame
            that is under way go out, and then one frame in 5 s. It answers again: full pace within 6 s
 more       the products of MORE, if the family has it: opening, a whole frame and closing give exactly what each describes
 app        through the hub: nothing is sent before the user asked for a product that nobody tried, nor before the lights on the
            outputs are known if the user has to say them, but for the questions of a device with OWN lights; then the colors arrive
 reason     and until then the window gets the reason for just this device
 later      an OpenRGB that the user starts while a product that nobody tried is lit: the driver is told to give it back, and why
 kept       (only if the product list says that a change may be stored, "keeps", or the family has ONCE) the same frame is never sent again,
            also not after a second. With "keeps", a color that goes on changing is not sent at all through the app
 moving     (only with STILL_ONLY) with a firmware that is known to hang under moving pictures, or that can't be told from it, the light stays with one still
            picture also when its user lets it have more. With any other that is lifted
 asleep     (only with ASKS = False) without an answer: no error, the rest of the frame is not sent, nor are the next frames
 repeated   (only with LASTS, in ms) the same frame is sent again, whole, after this time, because the device goes back to its own light; not a second before.
            repeated() gives what is sent then, if the first frame has more in front
 numbers    (only with bare()) the reports of 33 frames in a row have the numbers that they must have
 places     (only if the family tells LIGHT_PLACES) the driver gives exactly these, and the app puts each key where that key is in every look
 shared     (only of a family that recognizes its devices itself, "match") one with a number of products/shared.json is never taken
 power      (only of a family with "power": "port") MA, what one plug and all together get at most, is not over 80% of the product's "amps", or of 3 A
            if it has none; and a white picture goes out as WHITE, worked out by hand, or as the test's own frame() has it, or its changed() if a frame after the first has less
 too many   outputs of TOO_MANY: nothing is sent, and the app says that there are too many lights, not that the device was silent
 pictures   (only with PICTURES) these pictures give exactly the reports that stand there
 seam       handed back, closed and opened again at once, 3 times: the first report after it keeps the gap to the last one before
 anew       opened again on the same node, as after a crash and after a night's sleep, while the device still shows our colors (it then gives the
            answers of CRASHED; after BACK reports of closing the old ones again): it gives back what was there before the first frame, with
            and without a frame of its own in between, and that frame is sent whole. If the device shows neither our colors nor what was there
            before (OTHERWISE), what it shows now is given back. After closing properly nothing of this is left on the disk
 dropped    (only with DROPS) a device that doesn't take the first reports of closing gets them again, and it is an error if it never takes them
 refused    (only with REFUSED) an answer that the sources know as an error is one, after so many reports of the frame or exactly these, and the next frame is sent whole
 rare       (only with RARE, for one that must not change often; written on 25 December 2026, before it was built) through the hub: a color that goes on
            changing is not sent at all. The first one that stands still is, the next one only so many seconds later, also after the light was
            let go and opened again (with the user's switch for moving pictures on: that is about memory), and until then the state says how long.
            The hub calls it "steady", does not say that it stores colors, and the change is noted on the disk, so a new start waits too
 cases      of families with CASES: the same product with other answers or lights on its outputs gets exactly what the case says
"""
import errno
import importlib.util
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE / "support"))

KEYS = bytes.fromhex("05010906a101050719e029e71500250175019508810295067508150025650507190029658100c0")
VENDOR = bytes.fromhex("0600ff0901a101150026ff007508954009018102090191020901b102c0")
WINDOWS = sys.platform == "win32"
if WINDOWS:  # elsewhere it would load v4 from this folder before a check that imports this one has made its own copy of the app
    import fake_windows  # noqa: E402
import key_light  # noqa: E402
results = []


class Padded(bytes):
    """A report as Windows got it: equal to one that differs only in the zeros at its end. Also to one without the 0 in front, which hidraw
    takes away for a device without report numbers, while Windows gets it."""
    def __eq__(self, other):
        if not isinstance(other, bytes):
            return False
        mine, theirs = self.rstrip(b"\0"), other.rstrip(b"\0")
        return mine == theirs or other[:1] != b"\0" and mine == b"\0" + theirs

    def __ne__(self, other):
        return not self == other

    __hash__ = bytes.__hash__


def arrived(report):
    return Padded(report) if WINDOWS else report


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail else ""), flush=True)


def bare(way, report):
    return report


def told(family):
    family, _, variant = family.partition("@")
    spec = importlib.util.spec_from_file_location(family, HERE / f"families/{family}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if variant:
        module.choose(variant)
    global bare
    bare = getattr(module, "bare", lambda way, report: report)
    return module


def cut_off(good, answers):
    """Whether one of these answers is shorter than the good one to the same report. Windows gives every input report in its full length."""
    good = [line.split() for line in good]
    return any(way == kind and len(said) < len(reply) and (starts.startswith(asked) or asked.startswith(starts))
               for kind, asked, said in (line.split() for line in answers) for way, starts, reply in good)


def outputs(f):
    return list(f.OUTPUTS) if getattr(f, "TOLD", False) else []


def helped(f):
    return hasattr(f, "KEYED") or hasattr(f, "ALONE")


def device(folder, f, number=None, release=None, interface=None, descriptor=None, name="hidraw70", serial=None):
    """A folder as /sys has it, with the simulated device in it. Returns the folder of its files."""
    number, interface = number or f.ID, f.INTERFACE if interface is None else interface
    release = f.RELEASE if release is None else release
    entry = folder / name
    entry.mkdir()
    place, serial = f"usb-0000:00:14.0-7/input{interface}", getattr(f, "SERIAL", "") if serial is None else serial
    (entry / "serial").write_text(serial)
    if hasattr(f, "ALONE"):
        (entry / "usb").write_bytes(key_light.endpoints(int(number[:4], 16), int(number[5:], 16), interface, None, len(descriptor or f.DESCRIPTOR)))
        usb = folder / f"usb/1-{name[6:]}"
        usb.mkdir(parents=True)
        for file, text in {"idVendor": number[:4], "idProduct": number[5:], "bcdDevice": release, "busnum": "1", "devnum": name[6:]}.items():
            (usb / file).write_text(text + "\n")
        part = folder / f"usb/{usb.name}:1.{interface}"
        part.mkdir()
        (part / "bInterfaceClass").write_text("03\n")
        (part / "bInterfaceNumber").write_text(f"{interface:02x}\n")
        if not (folder / "bus1").exists():
            (folder / "bus1").symlink_to(".")
    elif WINDOWS:  # it takes the release from the device, and no symbolic links
        (entry / "release").write_text(release)
    else:
        usb = folder / f"usb-{name}"
        real = usb / "1-1:1.0" / "0003:X"
        real.mkdir(parents=True)
        (usb / "bcdDevice").write_text(release + "\n")
        (entry / "device").symlink_to(real)
        (real / "uevent").write_text(f"HID_ID=0003:0000{number[:4].upper()}:0000{number[5:].upper()}\nHID_NAME=Test\nHID_PHYS={place}\nHID_UNIQ={serial}\n")
        (real / "report_descriptor").write_bytes(descriptor or f.DESCRIPTOR)
    (entry / "node").touch()
    (entry / "identity").write_text(f"{number[:4]} {number[5:]} {place}")
    (entry / "descriptor").write_bytes(descriptor or f.DESCRIPTOR)
    (entry / "answers").write_text("\n".join(f.ANSWERS) + "\n")
    if hasattr(f, "BOARD"):
        (entry / "board").write_text(f.BOARD + "\n")
    return entry


def node(entry):
    """What a driver opens: a file of the made-up device, or on Windows the name of its USB interface."""
    if (entry / "usb").exists():
        return f"{entry}/node#{(entry / 'identity').read_text().rpartition('/input')[2]}"
    if not WINDOWS:
        return str(entry / "node")
    vendor, product, place = (entry / "identity").read_text().split()
    return f"USB\\VID_{vendor.upper()}&PID_{product.upper()}&MI_{int(place.rpartition('/input')[2]):02}\\{os.environ.get('HW_FAKE_TAG', '')}\\{entry.name}"


def sent(entry, forget=True):
    """[(way, report, when in ns), ...] and forget them."""
    path, found = entry / "sent", []
    data, at = path.read_bytes() if path.exists() else b"", 0
    while at < len(data):
        when, size = (int.from_bytes(data[at + 1 + 8 * i:at + 9 + 8 * i], "little") for i in (0, 1))
        found.append((chr(data[at]), arrived(data[at + 17:at + 17 + size]), when))
        at += 17 + size
    if forget:
        path.unlink(missing_ok=True)
    return found


def plain(reports):
    return [(way, arrived(bare(way, report))) for way, report, _ in reports]


def shows(reports, steady):
    """Whether they end with this picture, or with it and then whole repeats of its end: some lights want their colors again twice a second."""
    many = len(steady)
    at = next((i for i in range(len(reports) - many, -1, -1) if reports[i:i + many] == steady), None)
    rest = [] if at is None else reports[at + many:]
    return at is not None and (not rest or any(rest == steady[-k:] * (len(rest) // k) for k in range(1, many + 1)))


def colors(count, start=0):
    """A different color for each light."""
    return bytes(v for i in range(start, start + count) for v in (1 + i % 251, 1 + i * 7 % 241, 1 + (i // 251 * 50 + i * 13) % 239))


def built_for_keys(folder, native):
    path = folder / f"{native}.so"
    subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-DHL_KEYS", "-shared", "-fPIC", "-o", path, ROOT / f"v4/native/{native}.c"], check=True)
    return path


# In a process of its own, with the simulated devices in front of the system's calls.

def inside(family, folder):
    import ctypes
    import time
    from v4.devices.backends import hid
    from v4.devices.products import families, products
    from v4.system import setup
    f, folder, native = told(family), Path(folder), families()[family.partition("@")[0]]["native"]
    if helped(f):  # as native/key_light.c has it, and as the app would
        usual, setup.build_driver = hid.load(native), lambda name: built_for_keys(folder.parent, name)
    driver = hid.load(native)

    def opened(entry, release=None, driver=driver):
        error, said = ctypes.c_int(), outputs(f)
        return driver.hl_open(node(entry).encode(), int((f.RELEASE if release is None else release) or "0", 16), ctypes.byref(error),
                              (ctypes.c_int * len(said))(*said), len(said)), error.value

    wrong = []
    for i, (number, release, interface, *more) in enumerate(f.OTHERS):  # more: {"serial" or "descriptor": another one}
        entry = device(folder, f, number, release, interface, name=f"hidraw{500 + i}", **(more[0] if more else {}))
        handle, error = opened(entry, release)
        wrong += [(number, release, interface, *more, error)] * bool(handle or sent(entry))
    entry = device(folder, f, descriptor=f.DESCRIPTOR + KEYS, name="hidraw79")
    if helped(f):
        (entry / "usb").unlink(missing_ok=True)
        handle, error = opened(entry, driver=usual)  # a device file with keys, by the driver that the app would build
        other = device(folder, f, descriptor=f.DESCRIPTOR.removeprefix(KEYS), name="hidraw77")
        (other / "usb").unlink(missing_ok=True)
        refused = opened(other)
        wrong += [("without keys, or with a device file", refused)] * (refused != (None, -13) or bool(sent(other)))
    else:
        handle, error = opened(entry)
    check("others", not wrong and not handle and error == -13 and not sent(entry), f"{len(f.OTHERS)} others and one with keys (error {error}); {wrong or 'all refused'}")

    if hasattr(f, "WRONG_SIZES"):
        wrong = []
        for i, descriptor in enumerate(f.WRONG_SIZES):
            entry = device(folder, f, descriptor=descriptor, name=f"hidraw{450 + i}")
            handle, error = opened(entry)
            wrong += [(i, error)] * bool(handle or sent(entry))
        check("sizes", not wrong, f"{len(f.WRONG_SIZES)} that declare a report in another length or way; {wrong or 'none opened, nothing sent'}")

    entry = device(folder, f, descriptor=VENDOR, name="hidraw78")
    (entry / "answers").write_text("\n")
    handle, error = opened(entry)
    size = max(driver.hl_lights(handle), 0) * 3 if handle else 0
    if handle:
        driver.hl_frame(handle, bytes([9]) * size, size)
        driver.hl_close(handle)
    got = [one for one in plain(sent(entry)) if one not in f.OPENING]
    check("silent", bool(got) == getattr(f, "BLIND", False), f"another device on the same number and interface, which answers nothing: {len(got)} reports but questions, error {error}")

    if hasattr(f, "STRANGERS"):
        wrong, filled = [], 0
        for i, (answers, asked) in enumerate(f.STRANGERS):
            entry = device(folder, f, name=f"hidraw{400 + i}")
            (entry / "answers").write_text("\n".join(answers) + "\n")
            handle, error = opened(entry)
            got = plain(sent(entry))
            if (handle or got != asked) and WINDOWS and cut_off(f.ANSWERS, answers):
                filled += 1
                if handle:
                    driver.hl_close(handle)
                continue
            wrong += [(i, error, len(got))] * bool(handle or got != asked)
        check("strangers", not wrong, f"{len(f.STRANGERS)} with answers that it doesn't know; {wrong or 'all refused'}"
              + f"; but {filled} are only too short, which Windows fills up, so they get further" * bool(filled))

    if hasattr(f, "OTHER_BOARDS"):
        wrong = []
        for i, name in enumerate(f.OTHER_BOARDS):
            entry = device(folder, f, name=f"hidraw{450 + i}")
            (entry / "board").unlink() if name is None else (entry / "board").write_text(name + "\n")
            handle, error = opened(entry)
            wrong += [(name, error)] * bool(handle or error != -errno.EOPNOTSUPP or sent(entry))
        check("boards", not wrong, f"{len(f.OTHER_BOARDS)} other names; {wrong or 'all refused'}")

    entry = device(folder, f)
    handle, error = opened(entry)
    count, version, first = driver.hl_lights(handle), driver.hl_version(handle), sent(entry)
    check("opening", plain(first) == f.OPENING and count == f.LIGHTS and version == f.VERSION, f"error {error}, {count} lights, version {version:x}, {len(first)} reports")
    again, error = opened(entry)
    check("twice", not again and error == -16 and not sent(entry), f"opened a second time meanwhile: error {error}")
    if hasattr(f, "LIGHT_PLACES"):
        place = (ctypes.c_int32 * 3)()
        places = [tuple(place) for i in range(count) if not driver.hl_place(handle, i, place)]
        check("places", places == f.LIGHT_PLACES and driver.hl_place(handle, count, place) < 0, f"{len(places)}, wrong: {[pair for pair in zip(places, f.LIGHT_PLACES) if pair[0] != pair[1]][:3]}")
    rgb = colors(count)
    error, whole = driver.hl_frame(handle, rgb, len(rgb)), sent(entry)
    light = getattr(f, "CHANGED", count * 2 // 3)
    new = rgb[:light * 3] + bytes((250, 3, 128)) + rgb[light * 3 + 3:]
    some = driver.hl_frame(handle, new, len(new)), sent(entry)
    check("frame", not error and plain(whole) == f.frame(rgb) and not some[0] and plain(some[1]) == f.part(light, new),
          f"{len(whole)} reports for a whole frame, first {whole[1][1][:8].hex(' ') if len(whole) > 1 else ''}; {len(some[1])} for one light")
    if hasattr(f, "PICTURES"):
        wrong = [i for i, (picture, reports) in enumerate(f.PICTURES) if driver.hl_frame(handle, picture, len(picture)) or plain(sent(entry)) != reports]
        check("pictures", not wrong, f"{len(f.PICTURES)} pictures; wrong: {wrong}")
        driver.hl_frame(handle, new, len(new)), sent(entry)
    short = driver.hl_frame(handle, rgb, len(rgb) - 1), driver.hl_frame(handle, None, len(rgb))
    if families()[family.partition("@")[0]]["power"] == "port":
        its = next((p for p in products().get(f.ID, ()) if "amps" in p), families()[family.partition("@")[0]])["amps"] or {"each": 3, "all": None}
        white, value = b"\xff" * count * 3, getattr(f, "WHITE", 255)
        got = driver.hl_frame(handle, white, len(white)) or plain(sent(entry))
        wanted = getattr(f, "changed", f.frame)(bytes([value]) * count * 3)
        check("power", f.MA[0] <= its["each"] * 800 + .1 and (its["all"] is None or f.MA[1] <= its["all"] * 800 + .1) and got == wanted[-len(got):] and len(got) >= len(f.part(0, white)),
              f"at most {f.MA} mA of {its['each']} and {its['all']} A; white goes out as {value}")
        driver.hl_frame(handle, new, len(new)), sent(entry)
    for _ in range(5):  # on a slow computer a repeat that these lights need may fall due just now: then once more, right after it
        errors, times = [], [time.monotonic()]
        for _ in range(20):
            errors.append(driver.hl_frame(handle, new, len(new)))
            times.append(time.monotonic())
        silent = not sent(entry)
        if silent:
            break
    repeats = getattr(f, "AGAIN", 0)
    if repeats:  # the source repeats a picture that stands still after so many ms: whole, no sooner, and nothing else
        sent(entry)
        begin, picture = time.monotonic(), f.frame(new)
        while time.monotonic() - begin < 2.5 * repeats / 1000:
            errors.append(driver.hl_frame(handle, new, len(new)))
            time.sleep(.001)
        got = plain(sent(entry))
        check("again", not any(errors) and got and got == picture * (len(got) // len(picture)) and 1 <= len(got) // len(picture) <= 3, f"{len(got)} reports, {len(picture)} for a picture, in {2.5 * repeats:.0f} ms")
        driver.hl_frame(handle, new, len(new)), sent(entry)
        errors, silent = [], True
    middle = sorted(b - a for a, b in zip(times, times[1:]))[10]  # not the sum, as the computer may stop for a moment
    check("still", not any(errors) and (repeats and repeats < 1000 or silent) and middle < .005 and all(e < 0 for e in short),
          f"20 same frames, nothing sent, {1000 * middle:.3f} ms each; wrong sizes refused" if silent and not any(errors) else f"sent {not silent}, errors {errors}")
    if families()[family.partition("@")[0]]["keeps"] or hasattr(f, "ONCE"):
        time.sleep(1.1)
        check("kept", not driver.hl_frame(handle, new, len(new)) and not sent(entry), "nothing sent a second later")
    if hasattr(f, "LASTS"):
        begin, early = time.monotonic(), 0
        while time.monotonic() - begin < f.LASTS / 1000 - 1:
            early += driver.hl_frame(handle, new, len(new)) or len(sent(entry))
            time.sleep(.2)
        time.sleep(1.1)
        check("repeated", not early and not driver.hl_frame(handle, new, len(new)) and plain(sent(entry)) == getattr(f, "repeated", f.frame)(new), f"whole after {f.LASTS} ms; {early} reports a second before")
    time.sleep(1 / f.FPS)  # so the first frame doesn't wait, and begins when it is asked for: its first report may be late
    asked = time.monotonic_ns()
    for i in range(33 if hasattr(f, "bare") else 8):  # past 31, where a number of 5 bits begins again
        driver.hl_frame(handle, colors(count, i), count * 3)
    fast = sent(entry)
    pairs = [*zip(first + whole, (first + whole)[1:]), *zip(fast, fast[1:])]
    gaps = [(b[2] - a[2]) / 1e6 for a, b in pairs]
    mark = getattr(f, "MARK", 4)
    begins = [when for way, report, when in fast if (way, report[:mark]) == (fast[0][0], fast[0][1][:mark])]
    begins = begins[::getattr(f, "SAME", 1)]  # so many reports of one frame begin like its first
    per = (begins[-1] - asked) / 1e6 / (len(begins) - 1) if len(begins) > 1 else 0
    early = [a[1][:3].hex(" ") for a, b in pairs if (b[2] - a[2]) / 1e6 < getattr(f, "after", lambda *_: 0)(*a[:2])]
    check("pace", min(gaps) >= f.GAP and not early and per >= 1000 / f.FPS - .5, f"reports at least {min(gaps):.2f} ms apart, frames {per:.1f} ms{f'; too early after {early[:3]}' if early else ''}")
    if hasattr(f, "bare"):
        check("numbers", f.numbered([report for _, report, _ in fast]), f"{len(fast)} reports")
    driver.hl_release(handle)
    last = plain(sent(entry))
    driver.hl_close(handle)
    after = driver.hl_frame(handle, rgb, len(rgb)), driver.hl_release(handle), driver.hl_lights(handle)
    check("closing", last == f.CLOSING and all(a < 0 for a in after) and not sent(entry), f"{len(last)} reports, afterwards {after}")

    seams, entry = [], device(folder, f, name="hidraw61")
    for _ in range(3):
        handle, error = opened(entry)
        driver.hl_frame(handle, rgb, len(rgb)), driver.hl_release(handle), driver.hl_close(handle)
        seams.append(sent(entry))
    pairs = [(a[-1], b[0]) for a, b in zip(seams, seams[1:])]
    gaps = [(b[2] - a[2]) / 1e6 for a, b in pairs]
    check("seam", min(gaps) >= f.GAP and all((b[2] - a[2]) / 1e6 >= getattr(f, "after", lambda *_: 0)(*a[:2]) for a, b in pairs), f"at least {min(gaps):.2f} of {f.GAP} ms")

    wrong = []
    for i, other in enumerate(getattr(f, "MORE", ())):
        entry = device(folder, other, name=f"hidraw{200 + i}")
        handle, error = opened(entry, other.RELEASE)
        count, first = driver.hl_lights(handle), plain(sent(entry))
        shown = colors(max(count, 0), 1)  # colors() begins with a gray, which hides a wrong order
        driver.hl_frame(handle, shown, len(shown))
        whole = plain(sent(entry))
        driver.hl_release(handle)
        last = plain(sent(entry))
        driver.hl_close(handle)
        wrong += [(other.ID, error, count, what) for what, ok in (("opening", first == other.OPENING), ("lights", count == other.LIGHTS),
                                                                  ("frame", whole == other.frame(shown)), ("closing", last == other.CLOSING)) if not ok]
    real = [entry for entry in json.loads((HERE / "support/real_descriptors.json").read_text())["devices"]
            if any(p["family"] == family.partition("@")[0] for p in products().get(entry[0], ()))]
    for i, (number, release, interface, descriptor, issue) in enumerate(real):
        ours = products()[number][0].get("interface") == interface
        entry = device(folder, f, number, release, interface, bytes.fromhex(descriptor), name=f"hidraw{300 + i}")
        handle, error = opened(entry, release)
        check("real", bool(handle) == ours and (ours or not sent(entry)), f"{number} interface {interface}, descriptor from OpenRGB issue {issue}: {'taken' if handle else f'refused ({error})'}")
        if handle:
            driver.hl_close(handle)
    if hasattr(f, "MORE"):
        check("more", not wrong, f"{len(f.MORE)} other products or answers; {wrong or 'all as described'}")

    entry, wrong = device(folder, f, name="hidraw60"), []
    whole, other = f.frame(rgb), getattr(f, "OTHERWISE", {"answers": f.ANSWERS, "frame": f.frame, "closing": f.CLOSING})
    for name, ours, draws, closes, reports in (
            ("first", 0, 1, 0, f.OPENING + whole), ("crash", 1, 0, 1, f.OPENING + f.CLOSING), ("next", 0, 1, 0, f.OPENING + whole),
            ("something else", 2, 1, 1, f.OPENING + other["frame"](rgb) + other["closing"]), ("again", 0, 1, 0, f.OPENING + whole),
            ("crash, frame", 1, 1, 0, f.OPENING + whole), ("second crash", 1, 1, 1, f.OPENING + whole + f.CLOSING), ("after closing", 0, 1, 1, f.OPENING + whole + f.CLOSING)):
        (entry / "awake").unlink(missing_ok=True)
        (entry / "then").unlink(missing_ok=True)
        (entry / "answers").write_text("\n".join((f.ANSWERS, getattr(f, "CRASHED", f.ANSWERS), other["answers"])[ours]) + "\n")
        (entry / "later").write_text("\n".join(f.ANSWERS) + "\n")
        if ours == 1 and closes and hasattr(f, "BACK"):
            (entry / "then").write_text(f"after {len(reports) - len(f.CLOSING) + f.BACK} awake")
        handle, error = opened(entry)
        if handle:
            error = (draws and driver.hl_frame(handle, rgb, len(rgb))) or (closes and driver.hl_release(handle))
            driver.hl_close(handle)
        got = plain(sent(entry))
        wrong += [(name, error, len(got), len(reports), next((a[1][:12].hex(" ") for a, b in zip(got, reports) if a != b), ""))] * bool(error or got != reports)
    left = [path.name for path in Path(os.environ["XDG_RUNTIME_DIR"]).glob("v4-lighting/*")]
    check("anew", not wrong and not left, f"8 openings on one node; {wrong or left or 'all as described'}")

    if hasattr(f, "DROPS"):
        wrong = []
        for i, (back, reports) in enumerate(f.DROPS):
            entry = device(folder, f, name=f"hidraw{320 + i}")
            handle, _ = opened(entry)
            driver.hl_frame(handle, rgb, len(rgb)), sent(entry)
            (entry / "answers").write_text("\n".join(f.CRASHED) + "\n")
            (entry / "later").write_text("\n".join(f.ANSWERS) + "\n")
            (entry / "then").write_text(f"after {back} awake")
            error, got = driver.hl_release(handle), plain(sent(entry))
            wrong += [(i, error, len(got))] * (got != reports or bool(error) != (back > len(reports)))
            driver.hl_close(handle)
        check("dropped", not wrong, f"{len(f.DROPS)} times; {wrong or 'sent again, or an error'}")

    if hasattr(f, "REFUSED"):
        wrong = []
        for i, (answers, count) in enumerate(f.REFUSED):
            entry = device(folder, f, name=f"hidraw{300 + i}")
            (entry / "answers").write_text("\n".join(answers) + "\n")
            handle, _ = opened(entry)
            sent(entry)
            error, tried = driver.hl_frame(handle, rgb, len(rgb)), plain(sent(entry))
            (entry / "answers").write_text("\n".join(f.ANSWERS) + "\n")
            wrong += [(i, error, len(tried))] * (error >= 0 or tried != (whole[:count] if isinstance(count, int) else count) or driver.hl_frame(handle, rgb, len(rgb)) != 0 or plain(sent(entry)) != whole)
            driver.hl_close(handle)
        check("refused", not wrong, f"{len(f.REFUSED)} answers; {wrong or 'each an error, and the next frame whole'}")

    slow, crashes = 0, []
    steps = len(f.OPENING) + len(f.frame(rgb))
    for i in range(1, min(steps, 24) + 1):
        entry = device(folder, f, name=f"hidraw{100 + i}")
        (entry / "then").write_text(f"after {i} gone")
        begin = time.monotonic()
        handle, error = opened(entry)
        if handle:
            error = min(driver.hl_frame(handle, rgb, len(rgb)) or driver.hl_frame(handle, new, len(new)), 0)
            driver.hl_release(handle), driver.hl_close(handle)
        # a frame that waits a second by itself (FPS = 1) is timed from the unplugging
        slow = max(slow, time.time() - (entry / "gone").stat().st_mtime if f.FPS == 1 else time.monotonic() - begin)
        crashes += [i] * (error >= 0)
    if hasattr(f, "ANSWERS_ALL"):
        entry, way = device(folder, f, name="hidraw598"), f.frame(rgb)[0][1][:3].hex()
        (entry / "answers").write_text("\n".join((f"o {way} {'01' * 64}", *f.ANSWERS)) + "\n")
        handle, error = opened(entry)

        def draw(seconds):
            end, i = time.monotonic() + seconds, 0
            sent(entry)
            while time.monotonic() < end and not error:
                i += 1
                driver.hl_frame(handle, colors(f.LIGHTS, i), f.LIGHTS * 3)
                time.sleep(.01)
            return len(sent(entry))
        before, each = draw(1), len(f.frame(rgb))
        (entry / "mute").touch()
        silent, later = draw(3), draw(10)
        (entry / "mute").unlink()
        draw(6)
        again = draw(1)
        driver.hl_close(handle)
        check("silence", before >= 5 * each and silent <= 25 + 2 * each and each <= later <= 3 * each and again >= 5 * each,
              f"error {error}, {each} reports a frame; {before} in a second, {silent} in the first 3 s of silence, {later} in the next 10, {again} in a second when it answers again")
    entry = device(folder, f, name="hidraw99")
    (entry / "mute").touch()
    begin = time.monotonic()
    handle, error = opened(entry)
    answers = bool(f.ANSWERS) and not hasattr(f, "ASKS")
    if handle and answers:  # it is asked nothing at the opening, so its silence shows with the first frame
        error = driver.hl_frame(handle, rgb, len(rgb))
    silent = time.monotonic() - begin
    asks = getattr(f, "ASKS", bool(f.OPENING) and (any(way == "a" for way, _ in f.OPENING) or any(line.startswith(("o", "r")) for line in f.ANSWERS)))
    if handle and hasattr(f, "ASKS"):
        tried = [(driver.hl_frame(handle, some, len(some)), len(sent(entry))) for some in (rgb, new, rgb)]
        check("asleep", tried == [(0, 1), (0, 0), (0, 0)], f"error and reports of three frames without an answer: {tried}")
    check("gone", not crashes and slow < (1 if (os.cpu_count() or 1) >= 8 else 4) and silent < 2 and bool(handle) != asks and (error < 0 or not answers), f"at {min(steps, 24)} moments, at most {slow:.2f} s; silent {silent:.2f} s, error {error}; without an error at {crashes}")


def through_app(family, folder):
    import time
    from v4.core.layout import USAGES
    from v4.devices import catalog, hub, untried, wear
    from v4.devices.backends import hid
    from v4.devices.products import dangers, families, products
    from v4.system import setup
    f = told(family)
    if helped(f):
        setup.KEY_LIGHT, hid.Helper.COMMAND = key_light.build(Path(folder).parent, Path(folder)), ()
    untried.PROC = Path(folder)  # an OpenRGB of whoever runs this is not looked for
    if hasattr(f, "BOARD"):
        catalog.DMI = Path(folder)
        (catalog.DMI / "board_name").write_text(f.BOARD + "\n")
    if WINDOWS:
        catalog.computer = lambda: {"board": getattr(f, "BOARD", ""), "model": ""}
    entry = device(Path(folder), f)
    product = next((p for p in products().get(f.ID, ()) if p["family"] == family.partition("@")[0]), {"proof": "written"})  # or it recognizes its devices by itself
    wear.STILL = .1
    if "match" in families()[family.partition("@")[0]]:
        for i, number in enumerate(dangers()):
            device(Path(folder), f, number, name=f"hidraw{200 + i}")
        found = [number for number, *_ in hid.connected()]
        check("shared", found == [f.ID] and len(dangers()) > 20, f"{len(dangers())} numbers of shared.json with the same description; found {found}")
    lights = []
    h = hub.Hub({}, {"hid": hid.find})
    time.sleep(2 if WINDOWS else .5)  # the fake of Windows takes .5 s to list the devices of "shared" one by one
    until = time.monotonic() + 8
    while not h.dark() and not h.devices and time.monotonic() < until:  # the first look takes longer while other checks run
        time.sleep(.05)
    before, status, dark = sent(entry), h.status(), h.dark()
    h.close()
    for wrong in ({}, 5, [30], {f.ID: 30}, {f.ID: ["30"]}, {f.ID: [70000]}, {f.ID: [-3]}, {f.ID: [5, True]}, {f.ID: [1] * 33}) if outputs(f) else ():
        try:
            lights = hid.find((), {"untried": [f.ID], "outputs": wrong})
            if len(lights[0].device.leds) == getattr(f, "OWN", 0) and plain(sent(entry)) == f.OPENING:
                lights = lights[0].close() or []
        except hid.NotReady as problem:
            before += [str(problem)] * (not str(problem).startswith("Enter how many") and wrong != {f.ID: [1] * 33}) + sent(entry)
        before += lights
        hid._later.clear()
    said = []
    for many in getattr(f, "TOO_MANY", ()):
        try:
            said += [f"{len(hid.find((), {'untried': [f.ID], 'outputs': {f.ID: many}})[0].device.leds)} lights accepted"]
        except hid.NotReady as problem:
            said += [str(problem)] * ("too many lights" not in str(problem))
        said += sent(entry)
        hid._later.clear()
    if hasattr(f, "TOO_MANY"):
        check("too many", not said, f"{len(f.TOO_MANY)} numbers of lights; wrong: {said[:3]}")
    h = hub.Hub({"hid": {"outputs": {f.ID: outputs(f)}, **getattr(f, "OPTIONS", {})}, "untried": {"on": [f.ID]}}, {"hid": hid.find})
    until = time.monotonic() + 8
    while not h.devices and time.monotonic() < until:
        time.sleep(.05)
    lights = h.devices
    if not lights:
        print(f"      after 8 s it is not lit: {h.status()} {h.dark()}", flush=True)
    rgb = colors(f.LIGHTS)
    places = lights and next(iter(h.workers.values())).light.places
    if lights and (families()[family.partition("@")[0]]["keeps"] or hasattr(f, "KEEPS")):
        wear.STILL, _ = 2, sent(entry)
        for i in range(12):
            h.draw({lights[0].id: bytes([20 * i]) * (lights[0].rows * lights[0].columns * 3)})
            time.sleep(.05)
        if hasattr(f, "STILL_ONLY"):
            light = next(iter(h.workers.values())).light
            light.careful(moving=True)
            check("moving", light.one_color is f.STILL_ONLY, f"with leave to move it has {'still' if light.one_color else 'moving'} pictures")
            light.careful()
        check("kept, in the app", not (moving := sent(entry)), f"{len(moving)} reports while the color changes")
        wear.STILL = .1
    if lights:
        frame = bytearray(lights[0].rows * lights[0].columns * 3)
        for i, place in enumerate(places or range(0, len(rgb), 3)):
            frame[place:place + 3] = rgb[i * 3:i * 3 + 3]
        steady = getattr(f, "repeated", f.frame)(rgb)
        for _ in range(200 if WINDOWS else 6):
            h.draw({lights[0].id: bytes(frame)})
            time.sleep(.1)
            # The fake of Windows writes its files slowly while other checks run: wait until the frame is there. A later look would find a
            # driver's repeat of a part of it
            if WINDOWS and plain(sent(entry, forget=False))[-len(steady):] == steady:
                break
        time.sleep(2 / f.FPS if f.FPS < 5 else 0)  # a slow one
    shown, until = plain(sent(entry, forget=False)), time.monotonic() + 5
    while lights and not shows(shown, steady) and time.monotonic() < until:  # it is just sending a repeat: wait for its end
        time.sleep(.02)
        shown = plain(sent(entry, forget=False))
    sent(entry)
    proof = [light["proof"] for light in h.lights().values()]
    if lights and product["proof"] != "tested":
        light, theirs = next(iter(h.workers.values())).light, untried.PROC / "999999"
        alone = light.refused()
        theirs.mkdir()
        (theirs / "stat").write_text("999999 (openrgb) S 1 999999 999999 0")
        (theirs / "comm").write_text("openrgb\n")
        late = light.refused()
        for file in (*theirs.iterdir(), theirs):
            file.rmdir() if file.is_dir() else file.unlink()
        check("later", alone is None and "OpenRGB is running" in str(late), f"an OpenRGB that starts while it is lit: {str(late)[:90]}")
    h.close()
    last = plain(sent(entry))
    tested, steady = product["proof"] == "tested", getattr(f, "repeated", f.frame)(rgb)
    check("reason", tested or list(dark) == [f.ID] and dark[f.ID] == status[1], f"what the window says about it: {dark}")
    closed = last[-len(f.CLOSING):] == f.CLOSING or WINDOWS and not f.CLOSING and all(r in steady for r in last)  # there a repeat falls due before the close
    check("app", (tested or not before and "nobody has tried" in status[1]) and lights and shows(shown, steady) and closed
          and proof == (["tested on a real device"] if tested else ["written from the standard, not tried"]), f"{lights and lights[0].name}; before consent {len(before)} reports: {status[1][:70]!r}")
    if hasattr(f, "LIGHT_PLACES"):
        wrong = [(i, place) for i, (place, (*_, key)) in enumerate(zip(places or (), f.LIGHT_PLACES)) if key in USAGES and divmod(place // 3, lights[0].columns) != USAGES[key]]
        check("places in the app", places and not wrong and len(set(places)) == f.LIGHTS, f"{lights and (lights[0].width, lights[0].height)} mm; wrong: {wrong}")


def rare(family, folder):
    import time
    from v4.core import secrets
    from v4.devices import hub, untried, wear
    from v4.devices.backends import hid
    from v4.devices.products import families
    untried.PROC = Path(folder)  # an OpenRGB of whoever runs this is not looked for
    f, rgb = told(family), lambda n: bytes((n, 0, 0)) * f.LIGHTS
    entry, wear.STILL = device(Path(folder), f), .5
    said = families()[family.partition("@")[0]]
    still, said["still"] = said.get("still", 0), 14  # so that this ends

    def run(moving=()):  # the user's switch for moving pictures is about memory, so it must not lift this rest
        h = hub.Hub({"untried": {"on": [f.ID]}, "moving": {"on": [*moving]}}, {"hid": hid.find})
        until = time.monotonic() + 8
        while not h.devices and time.monotonic() < until:
            time.sleep(.05)
        return h

    def draw(h, frame, seconds):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            h.draw({f.ID: frame() if callable(frame) else frame})
            time.sleep(.05)
        return [when for way, report, when in sent(entry) if (way, report) == f.frame(rgb(1))[-2]], h.lights()[f.ID]
    h, tick = run(), iter(range(10 ** 6))
    sent(entry)
    moving = draw(h, lambda: rgb(next(tick) % 200), 3)[0]
    first, about = draw(h, rgb(7), 3)
    second, waits = draw(h, rgb(9), 3)
    h.close()
    sent(entry)
    h = run([f.ID])
    again, _ = draw(h, rgb(11), 1)
    then, _ = draw(h, rgb(11), 16)
    h.close()
    apart = (then[0] - first[0]) / 1e9 if first and then else 0
    noted = secrets.stamp(f"changes-{f.ID.replace(':', '-')}.json")
    check("rare", still >= 180 and about["steady"] and (len(moving), len(first), len(second), len(again), len(then)) == (0, 1, 0, 0, 1) and apart >= 14 and "Follows in" in waits["state"]
          and noted and "store" not in about.get("because", "store"), f"every {still} s; played: moving {len(moving)}, first {len(first)}, second {len(second)}, opened again {len(again)}, then {len(then)} after {apart:.1f} s; {waits['state']!r}, {about.get('because')!r}")


def cases(family, folder):
    from v4.devices.backends import hid
    from v4.devices.products import products
    f = told(family)
    product, wrong = next(p for p in products()[f.ID] if p["family"] == family.partition("@")[0]), []
    for i, case in enumerate(f.CASES):
        entry = device(Path(folder), f, name=f"hidraw{40 + i}")
        (entry / "answers").write_text("\n".join(case["answers"]) + "\n")
        light, rgb = hid.HidLight(f.ID, product, node(entry), f.RELEASE, case["outputs"]), colors(case["lights"])
        opening, light.one_color = plain(sent(entry)), False  # the bytes only: "kept, in the app" is about the wait
        light.draw(rgb)
        drawn = plain(sent(entry))
        light.release()
        wrong += [case["name"]] * ((len(light.device.leds), opening, drawn, plain(sent(entry))) != (case["lights"], case["opening"], case["frame"](rgb), case["closing"]))
    check("cases", not wrong, f"{len(f.CASES)} cases; wrong: {wrong}")


def allow_list(family, f, folder):
    from v4.devices.products import families
    native, keys = ROOT / f"v4/native/{families()[family.partition('@')[0]]['native']}.c", ["-DHL_KEYS"] * helped(f)
    program, library = folder / "allowed", folder / "driver.so"
    app = subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-D_FORTIFY_SOURCE=2", "-fstack-protector-strong", "-fvisibility=default",
                          "-shared", "-fPIC", "-o", library, native], capture_output=True, text=True)
    names = subprocess.run(["nm", "-D", "--defined-only", library], capture_output=True, text=True).stdout.split()[2::3]
    check("build", not app.returncode and set(names) == {f"hl_{n}" for n in ("open", "lights", "place", "version", "frame", "release", "close")}, app.stderr[-300:])
    built = subprocess.run(["cc", *keys, "-std=gnu11", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", f'-DDRIVER="{native}"', f"-DLIGHTS={f.LIGHTS}",
                            "-o", program, HERE / "native/hid_light_check.c", HERE / "support/fake_hid.c", "-pthread", "-ldl"], capture_output=True, text=True)
    dice, good = random.Random(7), f.OPENING + f.frame(colors(f.LIGHTS)) + f.CLOSING
    changed = []
    for _ in range(40000):
        way, report = dice.choice(good)
        report = bytearray(report)
        for _ in range(dice.choice((1, 1, 2, 4))):
            what = dice.random()
            if what < .85 and report:
                report[min(int(dice.expovariate(.2)), len(report) - 1)] = dice.choice((0, 1, 2, 255, dice.randrange(256)))
            elif what < .92:
                report = report[:dice.randrange(len(report) + 1)]
            else:
                report += bytes(dice.randrange(1, 9))
        changed.append((dice.choice("ofa") if dice.random() < .1 else way, bytes(report)))
    asked = good + f.NEVER + changed
    descriptors = [f.DESCRIPTOR, KEYS, f.DESCRIPTOR + KEYS, f.DESCRIPTOR + b"\x06", bytes.fromhex("0b060001 00a101c0".replace(" ", ""))]
    run = subprocess.run([program, node(device(folder, f)), f.RELEASE or "0", *map(str, outputs(f))], input="\n".join([f"{way} {r.hex()}" for way, r in asked] + [f"k {d.hex()}" for d in descriptors]) + "\n", capture_output=True, text=True,
                         env={**os.environ, "XDG_RUNTIME_DIR": str(folder)})
    said = [line == "1" for line in run.stdout.split()]
    if built.returncode or run.returncode or len(said) != len(asked) + len(descriptors):
        return check("never", False, (built.stderr + run.stderr)[-600:])
    out = [r for r, yes in zip(asked[len(good) + len(f.NEVER):], said[len(good) + len(f.NEVER):]) if yes]
    wrong = [r for r in out if not f.valid(*r)]
    refused = not any(said[len(good):len(good) + len(f.NEVER)])
    check("never", all(said[:len(good)]) and refused and not wrong and len(out) > 100 and said[len(asked):] == [hasattr(f, "KEYED"), True, True, True, True],
          f"{len(f.NEVER)} by name refused: {refused}; {len(out)} of {len(changed)} changed ones may go out, of these wrong: {[(w, r[:12].hex(' ')) for w, r in wrong[:3]]}")


def simulated(folder):
    """What the processes of one family need, so that the system's calls reach the simulated devices."""
    if WINDOWS:
        return {"V4_FAKE_DLL": os.environ.get("V4_FAKE_DLL") or str(fake_windows.build(folder))}
    subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", folder / "fake.so", HERE / "support/fake_hid.c", "-ldl"], check=True)
    return {"LD_PRELOAD": str(folder / "fake.so")}


def apart(place):
    """On Windows, for a process of its own: a name, data and a home that are not the user's. The tag keeps its devices apart from those of others."""
    tag = f"{os.getpid()}-{place.parent.name}-{place.name}"
    return {"HW_FAKE_TAG": tag, "V4_INSTANCE": f"families-{tag}", "V4_DATA": str(place / "data"), "LOCALAPPDATA": str(place / "home"),
            "PROGRAMDATA": str(place / "programdata")} if WINDOWS else {}


def one(family):
    print(family)
    f = told(family)
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        fake = simulated(folder)
        if not WINDOWS:
            allow_list(family, f, folder)
        for part in ("--inside", "--app", *["--cases"] * hasattr(f, "CASES"), *["--rare"] * (hasattr(f, "RARE") and "@" not in family)) if family.partition("@")[2] not in getattr(f, "BRIEF", ()) else ():
            place = folder / part[2:]
            (place / "run").mkdir(parents=True)
            (place / "hid").mkdir()
            run = subprocess.run([sys.executable, "-B", __file__, part, family, place / "hid"], capture_output=True, text=True, timeout=240, cwd=ROOT, env={
                **os.environ, **fake, **apart(place), "V4_HIDRAW": str(place / "hid"), "XDG_RUNTIME_DIR": str(place / "run"), "XDG_CACHE_HOME": str(place / "cache"),
                "XDG_CONFIG_HOME": str(place / "config")})
            print(run.stdout, end="")
            if run.returncode and "FAIL" not in run.stdout:
                check(part[2:], False, run.stderr[-900:])


def main(names):
    from v4.devices.products import families
    parts = {"--one": one, "--inside": inside, "--app": through_app, "--cases": cases, "--rare": rare}
    if names[:1] and names[0] in parts:
        if WINDOWS and names[0] != "--one":  # a process of its own: only the simulated devices, and no program of whoever runs this
            from v4.devices import untried
            fake_windows.use(os.environ["V4_FAKE_DLL"])
            untried._programs = lambda: [(folder / "comm").read_text().strip() + ".exe" for folder in untried.PROC.glob("[0-9]*")]
        parts[names[0]](*names[1:])
        return not all(results)
    every = [family for name in names or sorted(path.stem for path in (HERE / "families").glob("*.py"))
             for family in (name, *(f"{name}@{variant}" for variant in getattr(told(name), "VARIANTS", ()) if "@" not in name))]
    if WINDOWS:  # of the others nothing would be checked
        for name in {family.partition("@")[0] for family in every}:
            if "win32" not in families()[name]["systems"]:
                print(f"SKIP  {name}: it is for Linux only")
        every = [family for family in every if "win32" in families()[family.partition("@")[0]]["systems"]
                 and family.partition("@")[2] not in getattr(told(family.partition("@")[0]), "BRIEF", ())]
    if WINDOWS:  # built once for all
        if not fake_windows.compiler():
            print("SKIP  families: there is no C compiler. py -m pip install ziglang")
            return False
        shared = tempfile.TemporaryDirectory()
        os.environ["V4_FAKE_DLL"] = str(fake_windows.build(shared.name))
    def alone(family):
        return subprocess.run([sys.executable, "-B", __file__, "--one", family], capture_output=True, text=True)

    def told_of(family, run):
        print(run.stdout, end="", flush=True)
        results.extend(line.startswith("PASS") for line in run.stdout.splitlines() if re.match("PASS|FAIL", line))
        if run.returncode and "FAIL" not in run.stdout or "PASS" not in run.stdout:
            check(family, False, run.stderr[-900:])

    # The made-up device of Windows answers through files, which is slow while others run, too slow for a driver's time limits. So there a
    # family that failed runs once more by itself, and that run counts.
    again, jobs = [], 4 if WINDOWS and (os.cpu_count() or 1) < 16 else 8
    with ThreadPoolExecutor(int(os.environ.get("V4_JOBS", jobs))) as pool:
        for family, run in zip(every, pool.map(alone, every)):
            if WINDOWS and (run.returncode or "PASS" not in run.stdout or re.search("^FAIL", run.stdout, re.M)):
                again.append(family)
            else:
                told_of(family, run)
    for family in again:
        print(f"NOTE  {family} failed while others ran, so once more by itself")
        told_of(family, alone(family))
    print(f"Families check: {'PASS' if results and all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
    return not (results and all(results))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
