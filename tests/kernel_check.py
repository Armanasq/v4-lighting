#!/usr/bin/env python3
"""Check the backend for lights that Linux drives itself, against tests/support/kernel_leds.py: folders like those in
/sys/class/leds, and what the drivers in the kernel do with a color. Someone else wrote that from the kernel's source and not
from the backend. No real light is read or set: the app looks only into a temporary folder.

Pass criteria, written before the first run. All but "rule" once as in Linux 7.2 and once as before it:
 nothing   without options, with others, and with a product switched on that is not there: no file in the folder changes. The
           message says that nobody has tried it
 openrgb   with a DualSense switched on, while the user runs OpenRGB: no file changes, and the message says so. The G13, which
           OpenRGB doesn't know, is lit
 later     an OpenRGB that the user starts while they are lit: within 8 s all but the G13 and G510, which
           OpenRGB doesn't know, are given back, and the message says why
 find      with all products and everything else switched on: exactly the DualSense, DualShock 4, G510 and G13, by their USB numbers. The
           other 12 lights (11 before 7.2), one of them the stored color of the G510, never change
 color     through the hub: four colors, each shown within 1/255 of what was drawn; "proof" says that nobody has tried it
 bytes     by hand: orange (255, 128, 0) is "255 128 0" in multi_intensity, and "0 128 255" for a light that names blue first; the
           DualShock 4 gets 255, 128 and 0 in three files. A light that takes 100 at most gets "100 50 0"
 dimmed    the brightness is never written: a light at half stays at half, one that is off stays off
 once      the same color again writes nothing; one part of the DualShock 4 that changes writes one file
 release   what each showed before is back, and the DualSense is blue (0 0 128) again, though its files said 0 0 0. What was
           never drawn on is not written
 gone      unplugged after 0, 1 and 5 frames: OSError at the next one, also for the same color, and no file is made
 again     two of one model get two ids; when the first goes, the second keeps its own; plugged in again, it is found again
 refused   a light of that name with another driver, with two colors, or with no colors (the G15's): not lit
 radio     (written on 25 December 2026, before it was built) a controller on Bluetooth (0005:... in /sys) lives on its battery: the hub calls it "steady",
           so it gets one color that depends only on the settings, and white arrives as 63 63 63, a quarter. Black stays black. By cable
           nothing changes: not "steady", 255 255 255. When it is let go it has the color from before
 rule      the lines that the root script would write, built without root: of all lights they open exactly six files: the color of these
           four. brightness only for the three parts of the DualShock 4; nothing that a driver stores
 access    without permission: NotReady with the job "access", and that job is not done
"""
import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from fnmatch import fnmatchcase
from pathlib import Path

HERE = Path(__file__).resolve().parent
if "V4_HIDRAW" not in os.environ:  # start again with simulated lights only
    with tempfile.TemporaryDirectory(prefix="v4-kernel-") as folder:
        sys.exit(subprocess.run([sys.executable, "-B", __file__], env={**os.environ, "V4_HIDRAW": folder, "XDG_RUNTIME_DIR": folder, "XDG_CACHE_HOME": folder,
                                                                       "XDG_CONFIG_HOME": folder}).returncode)
sys.path[:0] = [str(HERE.parent), str(HERE)]
from support import kernel_leds  # noqa: E402
from v4.devices import base, hub, untried  # noqa: E402
from v4.devices.backends import kernel  # noqa: E402
from v4.system import setup  # noqa: E402

ROOT = Path(os.environ["V4_HIDRAW"])
untried.PROC = Path(os.environ["XDG_RUNTIME_DIR"]) / "proc"  # an OpenRGB of whoever runs this is not looked for
results = []
WHITE = b"\xff\xff\xff"
OURS = {"054c:0ce6": ["input25:rgb:indicator"], "054c:09cc": ["input26:red", "input26:green", "input26:blue"],
        "046d:c22d": ["g15::kbd_backlight"], "046d:c21c": ["g13:rgb:kbd_backlight"]}
ALL = {"untried": [*OURS, "1038:1122", "0db0:1901", "0b05:19b6"]}


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)


def plug(newest):
    """New lights in the folder where the app looks."""
    for old in ROOT.iterdir():
        old.unlink() if old.is_symlink() else shutil.rmtree(old)
    folders = kernel_leds.make(ROOT / "sys", newest)
    (ROOT / "leds").symlink_to(ROOT / "sys/class/leds")
    return folders


def contents():
    return {str(path.relative_to(ROOT)): (path.read_bytes(), path.stat().st_mtime_ns) for path in (ROOT / "sys").rglob("*") if path.is_file() and not path.is_symlink()}


def changed(before):
    now = contents()
    return sorted("/".join(name.split("/")[-2:]) for name in now.keys() | before.keys() if now.get(name) != before.get(name))


def problem(job):
    try:
        return job()
    except (base.NotReady, OSError) as error:
        return error


def find(known=(), options=ALL):
    return {light.device.id: light for light in kernel.find(set(known), options)}


def showing(folders, id):
    """What the device shows, 0 to 255. The three parts of the DualShock 4 add up."""
    parts = [kernel_leds.shown(folders[name]) for name in OURS[id]]
    return tuple(255 * sum(part) for part in zip(*parts))


def near(one, other):
    return all(abs(a - b) <= 1 for a, b in zip(one, other))


def text(folders, name, file="multi_intensity"):
    return (folders[name] / file).read_text().strip()


def wait_for(condition, seconds=3):
    """Wait for what was drawn once: the thread of a light may start late on a slow computer."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        with contextlib.suppress(ValueError):  # read while it was being written: empty
            if condition():
                return
        time.sleep(.01)


for newest in (True, False):
    folders, old = plug(newest), "" if newest else "older Linux: "
    before = contents()
    messages = [problem(lambda: kernel.find(set(), options)) for options in ({}, {"untried": []}, {"on": ["054c:0ce6"]}, {"untried": ["054c:0df2"]})]
    time.sleep(.01)
    check("nothing", not changed(before) and all(isinstance(m, base.NotReady) and "nobody has tried" in str(m) for m in messages), f"{old}{messages[0]}")

    theirs = untried.PROC / "999999"
    theirs.mkdir(parents=True)
    (theirs / "stat").write_text("999999 (openrgb) S 1 999999 999999 0")
    (theirs / "comm").write_text("openrgb\n")
    waits, g13 = problem(lambda: kernel.find(set(), {"untried": ["054c:0ce6"]})), find(options={"untried": ["046d:c21c"]})
    shutil.rmtree(untried.PROC)
    check("openrgb", "OpenRGB is running" in str(waits) and list(g13) == ["046d:c21c"] and not changed(before), f"{old}{waits}")

    h = hub.Hub({"untried": {"on": ALL["untried"]}}, {"kernel": kernel.find})
    until = time.monotonic() + 3
    while len(h.devices) < 4 and time.monotonic() < until:
        time.sleep(.01)
    ids, wrong, proofs = {d.id for d in h.devices}, [], {light["proof"] for light in h.lights().values()}
    for color in ((255, 128, 0), (1, 2, 3), (0, 0, 0), (17, 250, 99)):
        h.draw({id: bytes(color) for id in ids})
        wait_for(lambda color=color: all(near(showing(folders, id), color) for id in ids))
        time.sleep(.05)  # and it stays so
        wrong += [(id, color, showing(folders, id)) for id in ids if not near(showing(folders, id), color)]
    touched = {name.split("/")[0] for name in changed(before)}
    theirs.mkdir(parents=True)
    (theirs / "stat").write_text("999999 (openrgb) S 1 999999 999999 0")
    (theirs / "comm").write_text("openrgb\n")
    until = time.monotonic() + 8
    while len(h.devices) > 1 and time.monotonic() < until:
        time.sleep(.01)
    time.sleep(.1)
    left, own, why = {d.id for d in h.devices}, showing(folders, "054c:0ce6"), h.problems.get("kernel")
    shutil.rmtree(untried.PROC)
    check("later", left == {"046d:c21c", "046d:c22d"} and own == (0, 0, 128) and "OpenRGB is running" in str(why), f"{old}lit {sorted(left)}, the DualSense shows {own}: {why}")
    h.close()
    time.sleep(.05)
    mine = {name for names in OURS.values() for name in names}
    check("find", ids == set(OURS) and touched == mine and len(folders) - len(mine) == (12 if newest else 11), f"{old}{sorted(ids)}; {len(folders)} lights, written: {sorted(touched)}")
    check("color", not wrong and proofs == {base.WRITTEN}, f"{old}{wrong or 'four colors on four devices'}")
    after = {id: showing(folders, id) for id in OURS}
    # By hand from the drivers: the DualSense's own blue is 0 0 128; the others as make() had them
    check("release", after == {"054c:0ce6": (0, 0, 128), "054c:09cc": (0, 0, 64), "046d:c22d": (0, 255, 0), "046d:c21c": (90, 255, 110)}, f"{old}{after}")

    folders = plug(newest)
    (folders["g13:rgb:kbd_backlight"] / "multi_index").write_text("blue green red\n")
    (folders["g13:rgb:kbd_backlight"] / "brightness").write_text("128\n")
    (folders["g15::kbd_backlight"] / "brightness").write_text("0\n")
    limited = folders["input25:rgb:indicator"]
    if newest:
        (limited / "multi_max_intensity").write_text("100 100 100\n")
    else:
        (limited / "max_brightness").write_text("100\n")
    lights = find()
    for light in lights.values():
        light.draw(bytes((255, 128, 0)))
    got = (text(folders, "g15::kbd_backlight"), text(folders, "g13:rgb:kbd_backlight"), [text(folders, n, "brightness") for n in OURS["054c:09cc"]], text(folders, "input25:rgb:indicator"))
    check("bytes", got == ("255 128 0", "0 128 255", ["255", "128", "0"], "100 50 0"), f"{old}{got}")
    check("dimmed", (text(folders, "g13:rgb:kbd_backlight", "brightness"), text(folders, "g15::kbd_backlight", "brightness"), kernel_leds.shown(folders["g15::kbd_backlight"]))
          == ("128", "0", (0, 0, 0)) and near(showing(folders, "046d:c21c"), (128, 64, 0)), f"{old}{showing(folders, '046d:c21c')}")
    before = contents()
    time.sleep(.01)
    for light in lights.values():
        light.draw(bytes((255, 128, 0)))
    same = changed(before)
    lights["054c:09cc"].draw(bytes((255, 128, 9)))
    check("once", not same and changed(before) == ["input26:blue/brightness"], f"{old}{same}, {changed(before)}")

    missed = []
    for frames, whole in (0, True), (1, True), (5, True), (0, False), (5, False):  # the last two: Linux has taken away the file, not yet the folder
        for id, names in OURS.items():
            folders = plug(newest)
            light = find()[id]
            for _ in range(frames):
                light.draw(b"\1\2\3")
            for name in names:
                if whole:
                    shutil.rmtree(folders[name].resolve())
                else:
                    (folders[name] / ("brightness" if id == "054c:09cc" else "multi_intensity")).unlink()
            before = contents()
            if not isinstance(problem(lambda: light.draw(b"\1\2\3")), OSError) or changed(before):
                missed.append((id, frames))
            problem(light.release)
            if changed(before):
                missed.append((id, "files made"))
    check("gone", not missed, f"{old}{missed or '20 cases'}")

    folders = plug(newest)
    before = contents()
    [light.release() for light in find().values()]
    unused = changed(before)
    first = (ROOT / "sys/class/leds/input25:rgb:indicator").resolve()
    device = first.parents[1]
    twin = device.with_name("0003:054C:0CE6.0009")
    shutil.copytree(device, twin, symlinks=True)
    (twin / "leds/input25:rgb:indicator").rename(twin / "leds/input39:rgb:indicator")
    link = twin / "leds/input39:rgb:indicator/device"
    link.unlink()
    link.symlink_to(twin)
    (ROOT / "sys/class/leds/input39:rgb:indicator").symlink_to(twin / "leds/input39:rgb:indicator")
    two = find()
    (ROOT / "sys/class/leds/input25:rgb:indicator").unlink()
    other = find(set(two) - {"054c:0ce6"})  # what the hub knows after it lost the first
    two["054c:0ce6#2"].draw(b"\7\7\7")
    (ROOT / "sys/class/leds/input25:rgb:indicator").symlink_to(first)
    back = find(set(two) - {"054c:0ce6"})
    check("again", not unused and {"054c:0ce6", "054c:0ce6#2"} <= set(two) and not other and set(back) == {"054c:0ce6"}
          and (twin / "leds/input39:rgb:indicator/multi_intensity").read_text() == "7 7 7", f"{old}{sorted(two)}, without the first {sorted(other)}, again {sorted(back)}")

    folders, told = plug(newest), []
    first = (ROOT / "sys/class/leds/input25:rgb:indicator").resolve()
    for radio in False, True:
        if radio:
            air = first.parents[1].with_name("0005:054C:0CE6.0001")
            first.parents[1].rename(air)
            for link in (ROOT / "sys/class/leds/input25:rgb:indicator", air / "leds/input25:rgb:indicator/device"):
                link.unlink()
                link.symlink_to(air / "leds/input25:rgb:indicator" if link.name != "device" else air)
        h = hub.Hub({"untried": {"on": ["054c:0ce6"]}}, {"kernel": kernel.find})
        until = time.monotonic() + 3
        while not h.devices and time.monotonic() < until:
            time.sleep(.01)
        shows = [h.lights().get("054c:0ce6", {}).get("steady")]
        for color in WHITE, bytes(3):
            h.draw({"054c:0ce6": color})
            wanted = "0 0 0" if color != WHITE else "63 63 63" if radio else "255 255 255"
            wait_for(lambda wanted=wanted: text(folders, "input25:rgb:indicator") == wanted)
            time.sleep(.05)
            shows.append(text(folders, "input25:rgb:indicator"))
        h.close()
        told.append((*shows, text(folders, "input25:rgb:indicator")))
    check("radio", told == [(False, "255 255 255", "0 0 0", "0 0 128"), (True, "63 63 63", "0 0 0", "0 0 128")], f"{old}cable, Bluetooth: {told}")

    folders = plug(newest)
    plain = folders["g15::kbd_backlight"]
    for file in ("multi_index", "multi_intensity"):
        (plain / file).unlink()
    (folders["g13:rgb:kbd_backlight"] / "multi_index").write_text("red green\n")
    (folders["input25:rgb:indicator"] / "device/driver").unlink()
    (folders["input25:rgb:indicator"] / "device/driver").symlink_to(ROOT / "sys/bus/hid/drivers/hid-msi")
    before = contents()
    check("refused", set(find()) == {"054c:09cc"} and not changed(before), f"{old}{sorted(find())}")

# rule: the lines as the script builds them. Only that part of it runs, which prints
script = setup.ROOT_SCRIPT.read_text()
part = re.search(r"^LEDS='.*?^'$", script, re.M | re.S)[0] + "\n" + re.search(r"^    leds=\$\(.*?^    done\)$", script, re.M | re.S)[0] + '\necho "$leds"'
lines = subprocess.run(["sh", "-euc", part], stdout=subprocess.PIPE, check=True).stdout.decode().splitlines()
form = re.compile(r'SUBSYSTEM=="leds", DRIVERS=="([\w-]+)", KERNEL=="([\w:*]+)", TEST=="(\w+)", RUN\+="/bin/chmod a\+w /sys%p/(\w+)"')
folders, opened = plug(True), set()
for line in lines:
    driver, pattern, there, file = form.fullmatch(line).groups()
    for name, folder in folders.items():
        parents = {link.resolve().name for up in (folder.resolve(), *folder.resolve().parents) if (link := up / "driver").exists()}
        if fnmatchcase(name, pattern) and driver in parents and (folder / there).exists():
            opened.add(f"{name}/{file}")
stored = [row["name"] for row in kernel_leds.DRIVERS if row["stored"] != "no"]
check("rule", opened == {f"{name}/{'brightness' if id == '054c:09cc' else 'multi_intensity'}" for id, names in OURS.items() for name in names}
      and not any(fnmatchcase(name.split("/")[0], bad) for name in opened for bad in stored) and "$leds\n" in script, f"{len(lines)} lines open {sorted(opened)}")

# access: chmod does nothing for root
for names in OURS.values():
    for name in names:
        for file in ("multi_intensity", "brightness"):
            if (folders[name] / file).exists():
                (folders[name] / file).chmod(0o444)
refused, undone = problem(find), setup.done("access")
for file in opened:
    (ROOT / "sys/class/leds" / file).chmod(0o666)
check("access", isinstance(refused, base.NotReady) and refused.fix == "access" and not undone and setup.done("access") and set(find()) == set(OURS), f"{refused}")

print("Kernel check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
