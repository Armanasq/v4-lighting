#!/usr/bin/env python3
"""The rule for a light while the user runs another program that lights it too: never two programs at one light in silence.

    python3 tests/two_programs_check.py

 stays    each of the four products that were tried on real ones is opened, not given back, and untried.beside() names OpenRGB
 alone    without OpenRGB nothing of this happens
 each     for every product in the list and every program that can light it: it is refused, or the window is told. The program is named
 running  a hub with the four and one that nobody has tried, and OpenRGB starts: within 15 s the four go on and warn, the other one is given back
          with the reason. When OpenRGB ends, the warning goes, and each light is opened once more, as OpenRGB may have left its own colors on it

What the card then shows is in window_check.py, "apart". No device is looked for: the processes are files in a made-up folder, the drivers stubs
that count how often they are opened."""
import os
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

folder = tempfile.TemporaryDirectory(prefix="v4two-")
TMP = Path(folder.name)
for name in ("hid", "rt", "proc"):
    (TMP / name).mkdir(mode=0o700)
os.environ.update(HOME=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), XDG_RUNTIME_DIR=str(TMP / "rt"), V4_HIDRAW=str(TMP / "hid"))
sys.path.insert(0, os.environ.get("V4_APP") or str(Path(__file__).resolve().parents[1]))
from v4.core import scene  # noqa: E402
from v4.devices import untried  # noqa: E402
from v4.devices.base import Light, NotReady  # noqa: E402
from v4.devices.backends import hid, msi_mouse, razer, steelseries  # noqa: E402
from v4.devices.hub import Hub  # noqa: E402
from v4.devices.products import products  # noqa: E402

PRODUCTS = {"1532:0287": (razer.RazerLight, scene.BLACKWIDOW_V4), "1532:0c02": (razer.RazerLight, scene.GOLIATHUS),
            "1038:113a": (steelseries.LaptopKeyboard, scene.TITAN_KEYBOARD), "04d9:a31c": (msi_mouse.Mouse, None)}
untried.PROC = TMP / "proc"
results, node = [], TMP / "node"
node.touch()


def running(name):
    process = untried.PROC / "4242"
    process.mkdir(exist_ok=True)
    (process / "comm").write_text(name + "\n")
    (process / "stat").write_text("4242 (x) S 1\n")


def fresh(name):
    running(name)
    untried._seen = 0., ()  # what a look some seconds ago has seen


def check(name, good, said):
    results.append(good)
    print(f"{'PASS' if good else 'FAIL'}  {name}: {said}", flush=True)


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


def one_by_one():
    for id, (kind, device) in PRODUCTS.items():
        light = kind.__new__(kind)
        light.device = device
        for name in ("editor", "openrgb"):
            fresh(name)
            why, told, (opened, said) = light.refused(), untried.beside(id), opens(id)
            check(f"{id} {'stays' if name == 'openrgb' else 'alone'}", why is None and opened and "OpenRGB" not in said and ("OpenRGB" in told if name == "openrgb" else not told),
                  f"refused() says {why}; opened {opened}, reason {said!r}; told {told!r}")


def each():
    silent, asked = [], 0
    for program, _, devices in untried._listed():
        fresh(program["processes"][0].replace("*", ""))
        for id, fitting in products().items():
            for product in fitting if devices.match(id) else ():
                asked += 1
                words = str(untried.refusal(product, {"untried": [id]}) or "") + untried.beside(id)
                if program["name"] not in words or ("waits" in words) == (product["proof"] == "tested"):
                    silent.append((program["name"], id, words))
    check("each", asked > len(products()) and not silent, f"{asked} pairs, silent or wrong: {silent[:5]}")


class Stub(Light):
    feed, drawn, opened = "maker", {}, []

    def __init__(self, id, product, *_):
        self.device = replace(scene.GOLIATHUS, id=id, name=product["name"])
        self.opened.append(id)

    def draw(self, frame):
        self.drawn[self.device.id] = self.drawn.get(self.device.id, 0) + 1

    def release(self):
        pass


def together():
    untried_one = "046d:c33e"
    interface, everyone = products()[untried_one][0]["interface"], {*PRODUCTS, untried_one}
    hid.setup.interfaces, hid.setup.declared, hid.HidLight = lambda keys=False: [] if keys else [(untried_one, interface, "", str(node))], lambda **_: [], Stub
    fresh("editor")
    hub = Hub({"untried": {"on": [untried_one]}},
              {"tried": lambda known, options: [Stub(id, products()[id][0]) for id in PRODUCTS if id not in known], "hid": hid.find})

    def until(wanted, most=15):
        """Seconds until it is so, with pictures all the time, or None."""
        begin = time.monotonic()
        while not wanted():
            if time.monotonic() - begin > most:
                return None
            hub.draw({device.id: bytes([int(time.monotonic() * 20) % 256]) * (device.rows * device.columns * 3) for device in hub.devices})
            time.sleep(.05)
        return time.monotonic() - begin

    def told():
        return {id: light["beside"] for id, light in hub.lights().items()}
    try:
        lit = until(lambda: told().keys() == everyone and Stub.drawn.keys() == everyone)
        check("running, alone", lit is not None and not any(told().values()), f"{told()}")
        running("openrgb")
        warned = until(lambda: told().keys() == set(PRODUCTS) and all("OpenRGB" in words for words in told().values()) and "OpenRGB" in hub.dark().get(untried_one, ""))
        before = dict(Stub.drawn)
        on = until(lambda: all(Stub.drawn[id] > before[id] + 5 for id in PRODUCTS))
        check("running, beside", warned is not None and on is not None and Stub.drawn[untried_one] == before[untried_one] and len(Stub.opened) == 5,
              f"after {warned and round(warned, 1)} s; lit and told {told()}; dark {hub.dark()}; opened {len(Stub.opened)}")
        running("editor")
        back = until(lambda: told().keys() == everyone and not any(told().values()) and len(Stub.opened) >= 10)
        until(lambda: False, 3)  # and it stays so: none is found a third time
        check("running, ended", back is not None and all(Stub.opened.count(id) == 2 for id in everyone) and told().keys() == everyone, f"after {back and round(back, 1)} s; {told()}; opened {len(Stub.opened)}")
    finally:
        hub.close()


one_by_one()
each()
together()
print(f"Two programs check: {'PASS' if all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
sys.exit(not all(results))
