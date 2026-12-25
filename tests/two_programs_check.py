#!/usr/bin/env python3
"""The rule for the four products that were tried on real ones, while the user runs OpenRGB, a program that lights them too:

    python3 tests/two_programs_check.py

 waits    it is not opened, as every other product is not (untried.refusal), and the reason names OpenRGB
 back     one that is lit is given back within the hub's next look: Light.refused() says why
 alone    without OpenRGB nothing of this happens

Two programs at one light write between each other's reports, and each of them believes to know what the device shows. Being tried on a real one
says that our messages are right, not that a second program does no harm. A window that tells of it does not end it, so this asks for both.
No device is looked for: the processes are files in a made-up folder, the driver a stub that counts how often it is opened."""
import os
import sys
import tempfile
from pathlib import Path

folder = tempfile.TemporaryDirectory(prefix="v4two-")
TMP = Path(folder.name)
for name in ("hid", "rt", "proc"):
    (TMP / name).mkdir(mode=0o700)
os.environ.update(HOME=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), XDG_RUNTIME_DIR=str(TMP / "rt"), V4_HIDRAW=str(TMP / "hid"))
sys.path.insert(0, os.environ.get("V4_APP") or str(Path(__file__).resolve().parents[1]))
from v4.core import scene  # noqa: E402
from v4.devices import untried  # noqa: E402
from v4.devices.base import NotReady  # noqa: E402
from v4.devices.backends import msi_mouse, razer, steelseries  # noqa: E402

PRODUCTS = {"1532:0287": (razer.RazerLight, scene.BLACKWIDOW_V4), "1532:0c02": (razer.RazerLight, scene.GOLIATHUS),
            "1038:113a": (steelseries.LaptopKeyboard, scene.TITAN_KEYBOARD), "04d9:a31c": (msi_mouse.Mouse, None)}
untried.PROC = TMP / "proc"
results, node = [], TMP / "node"
node.touch()


def running(yes):
    process = untried.PROC / "4242"
    process.mkdir(exist_ok=True)
    (process / "comm").write_text("openrgb\n" if yes else "editor\n")
    (process / "stat").write_text("4242 (x) S 1\n")


def opens(id):
    """(whether find() goes on to open this product, the reason that it gives)"""
    why, count = {}, []

    def opening(*_, **__):
        count.append(1)
        raise OSError(5, "a stub")
    if id.startswith("1532"):
        name = next(name for name, device in razer.DEVICES.items() if device.id == id)
        razer.setup.all_light_nodes, razer.load, razer.RazerLight = lambda: [(name, node)], lambda: None, lambda *_: opening()
        find, options = razer.find, {}
    elif id == "1038:113a":
        steelseries.BOARD = TMP / "board"
        steelseries.BOARD.write_text(next(iter(steelseries.BOARDS)))
        steelseries._next_try.clear()
        steelseries.setup.light_nodes = lambda: {"laptop-keyboard": node}
        steelseries.LaptopKeyboard = type("LaptopKeyboard", (steelseries.LaptopKeyboard,), {"__init__": opening})
        find, options = steelseries.find, {"keyboard": True}
    else:
        msi_mouse.subprocess.run = msi_mouse.Mouse = opening
        msi_mouse.setup.mice, msi_mouse.setup.done, msi_mouse._rest = lambda: [str(node)], lambda _: True, (0., "")
        find, options = msi_mouse.find, {"on": True}
    try:
        find(set(), {**options, "why": why})
    except (OSError, NotReady) as error:
        why.setdefault("", error)
    return bool(count), " ".join(str(one) for one in why.values())


for id, (kind, device) in PRODUCTS.items():
    light = kind.__new__(kind)
    light.device = device
    for yes in (False, True):
        running(yes)
        why, (opened, said) = light.refused(), opens(id)
        if yes:
            good = why is not None and "OpenRGB" in str(why), not opened and "OpenRGB" in said
        else:
            good = why is None, "OpenRGB" not in said
        for name, one in zip(("back", "waits") if yes else ("alone, back", "alone, waits"), good):
            results.append(one)
            print(f"{'PASS' if one else 'FAIL'}  {id} {name}: refused() says {why}; opened {opened}, reason {said!r}", flush=True)
print(f"Two programs check: {'PASS' if all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
sys.exit(not all(results))
