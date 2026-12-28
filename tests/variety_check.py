#!/usr/bin/env python3
"""Checks the ready-made scenes, engine/scenes.py: that each is a valid profile, uses every kind of device, is calm enough for everybody, and is unlike every other one.

    python3 tests/variety_check.py        the scenes, in one to three minutes
    python3 tests/variety_check.py all    also against all other ready-made profiles, which takes a few minutes

Written before the first run:
  measure   the measure (support/variety.py) says 0 for the same scene in other colors, and more than its threshold for a wave against a splash of water
  valid     the profile file takes each scene as it is, no more than 16 layers and 64 colors, and there are words about it
  palettes  the palettes' own check passes: none is a near copy of another
  kinds     a layer for "strips", "mice", "mousepads" or "keyboards" shows on those only, one for "headsets" nowhere on this desk, and a group of
            the user's own with such a name is what the user made of it
  lit       on each scene every device is lit at some time within a minute, to at least 40 of 255
  calm      no more than 3 flashes within a second on more than a quarter of the keyboard, the laptop or the strip, in the whole minute, with somebody
            typing for half of it (WCAG 2.3.1, by the reading of tests/native/engine_check.py). And that by itself: the engine, which smooths what
            flashes more, had nothing to do
  apart     every two scenes are farther apart than the threshold, which was fixed before any scene was measured
"""
import functools
import importlib.util
import multiprocessing
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support")]
import variety  # noqa: E402
from v4.core import looks  # noqa: E402
from v4.engine import native, samples, scenes  # noqa: E402

MADE = {name: make() for name, _, make in [*scenes.SCENES, *(one[1:] for one in scenes.OTHERS)]}
FPS = 20  # enough for flashes of up to 10 a second


@functools.lru_cache(maxsize=1)
def detector():
    spec = importlib.util.spec_from_file_location("engine_check", ROOT / "tests/native/engine_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.flashes


def colored(name):
    """(the most flashes in a second on any large device, the devices that stay dark, how often the engine had to calm it)"""
    shown, calming = {}, 0
    for _, frames, calm in variety.play(MADE[name], fps=FPS):
        calming += calm
        for device, colors in frames.items():
            shown.setdefault(device, []).append(colors)
    shown = {device: np.array(film) for device, film in shown.items()}
    most = max(max(detector()(shown[d.id], FPS)) for d in (variety.KEYBOARD, variety.LAPTOP, variety.CHIPS))
    return most, [device for device, film in shown.items() if film.max() < 40], calming / (FPS * variety.SECONDS)


def lit(group, groups={}):
    """Which devices a white layer for this group lights, with these groups of the user's own."""
    data, _ = looks.clean({"groups": groups, "looks": [{"name": "x", "layers": [
        {"pattern": "map"}, {"pattern": "sync", "colors": [0xFFFFFF], "lights": [{"group": group}]}]}]})
    frames = native.Engine(variety.DEVICES).render(looks.drawable(data, data["looks"][0]), 0)
    return {device for device, frame in frames.items() if max(frame) == 255}


def main():
    failed = []

    def check(name, good, says):
        print(f"{'ok  ' if good else 'FAIL'} {name}: {says}", flush=True)
        failed.extend([] if good else [name])

    wrong = []
    for name, about, _ in [*scenes.SCENES, *(one[1:] for one in scenes.OTHERS)]:
        layers, (data, problems) = MADE[name], looks.clean({"looks": [{"name": name, "layers": MADE[name]}]})
        kept = [{key: value for key, value in layer.items() if key != "id"} for layer in data["looks"][0]["layers"]]
        lost = [key for ours, theirs in zip(layers, kept) for key in ours if key not in theirs or key not in ("lights", "keys") and theirs[key] != ours[key]]
        if problems or lost or len(kept) != len(layers) or len(layers) > 16 or any(len(layer.get("colors", ())) > 64 for layer in layers) or len(about) < 40:
            wrong.append((name, problems, lost, len(layers)))
    check("valid", not wrong, f"{len(MADE)} scenes {wrong or ''}")
    ran = subprocess.run([sys.executable, "-m", "v4.core.palettes"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    check("palettes", ran.returncode == 0, (ran.stdout or ran.stderr).strip().splitlines()[-1])
    kinds = {"strips": {variety.CHIPS.id}, "mice": {variety.MOUSE.id}, "mousepads": {variety.PAD.id}, "keyboards": {variety.KEYBOARD.id, variety.LAPTOP.id}, "headsets": set()}
    found = {group: lit(group) for group in kinds}
    own = lit("strips", {"strips": [{"device": variety.MOUSE.id}]})
    check("kinds", found == kinds and own == {variety.MOUSE.id}, f"{ {group: len(devices) for group, devices in found.items()} } devices; the user's own group \"strips\" with a mouse in it lights {own}")

    names = list(MADE)
    others = {s["name"]: variety.layers_of(s["look"]) for s in samples.SAMPLES if s["name"] not in MADE} if "all" in sys.argv[1:] else {}
    gray = [{**layer, "colors": [color >> 8 & 0xFFFF | (color & 0xFF) << 16 for color in layer["colors"]]} if layer.get("blend") != "multiply" and "colors" in layer else layer
            for layer in MADE["Two Tides"]]
    jobs = [([{"pattern": "wave"}], {}), ([{"pattern": "splash"}], {}), (gray, {}), *((layers, {}) for layers in [*MADE.values(), *others.values()])]
    with multiprocessing.get_context("spawn").Pool(4) as pool:
        seen, numbers = pool.map_async(colored, names, chunksize=1), pool.map(variety._measured, jobs, chunksize=1)
        seen = dict(zip(names, seen.get()))
    wave, splash, recolored, *numbers = numbers
    numbers = dict(zip([*names, *others], numbers))
    same, unlike = variety.distance(recolored, numbers["Two Tides"]), variety.distance(wave, splash)
    check("measure", same < 1e-6 and unlike > variety.THRESHOLD, f"{same:.1f} in other colors, {unlike:.1f} for a wave and a splash")
    dark = {name: devices for name, (_, devices, _) in seen.items() if devices}
    check("lit", not dark, dark or f"all {len(variety.DEVICES)} devices in every scene")
    quick = {name: (most, helped) for name, (most, _, helped) in seen.items() if most > 3 or helped}
    check("calm", not quick, f"{quick or max(most for most, *_ in seen.values())} flashes in a second at most, and none had to be smoothed")
    near = sorted((variety.distance(numbers[a], numbers[b]), a, b) for i, a in enumerate(names) for b in [*names[:i], *others])
    check("apart", near[0][0] > variety.THRESHOLD, f"more than {variety.THRESHOLD}, the nearest are " + ", ".join(f"{a} and {b} {d:.1f}" for d, a, b in near[:3]))
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
