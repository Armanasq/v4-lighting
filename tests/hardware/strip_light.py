#!/usr/bin/env python3
"""The app's own driver on the real SP548E strip, with V4 Lighting closed:  python3 tests/hardware/strip_light.py

Pass criteria, written before the first run:
  regions    the strip that the user added comes with one light for each chip (its length / the distance between chips)
  picture    region 6 blue and region 50 red: the controller itself then tells 5 dark, 1 blue, 43 dark, 1 red, all others dark
  flow       a rainbow that runs for 6 s, 30 pictures a second: at least 25 a second are sent, no error, and the controller tells the last one
  back       when the driver lets go, it tells the table, mode, effect and color from before"""
import colorsys
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.devices import network  # noqa: E402
from v4.devices.network import banlanx, store  # noqa: E402

good = []


def check(name, passed, text=""):
    good.append(bool(passed))
    print("PASS" if passed else "FAIL", f"{name:9}", text, flush=True)


def ours():
    return next(light for light in network.find(set(), {}) if light.entry["family"] == "banlanx")


def show(light, picture, seconds):
    start, sent = time.monotonic(), 0
    while time.monotonic() < start + seconds:
        begin, before = time.monotonic(), light.sent_at
        light.draw(bytes(v for color in picture(begin - start) for v in color))
        sent += light.sent_at != before
        time.sleep(max(0, 1 / 30 - (time.monotonic() - begin)))
    return sent / seconds


entry = next(e for e in store.lights() if e["family"] == "banlanx")
strip = banlanx.Controller(entry["address"])
before = strip.state()
strip.close()
if not entry.get("pieces") and before["pieces"]:
    store.put({**entry, "pieces": True})  # as the driver does by itself when it first connects
light = ours()
count = len(light.device.leds)
try:
    check("regions", count == round(entry["length"] / entry["spacing"]), count)
    two = [(0, 0, 255) if n == 6 else (255, 0, 0) if n == 50 else (0, 0, 0) for n in range(1, count + 1)]
    show(light, lambda t: two, 4)
    told = light.controller.state()["pieces"]
    check("picture", told[:16] == [5, 0, 0, 0, 1, 0, 0, 255, 43, 0, 0, 0, 1, 255, 0, 0] and not any(v for i, v in enumerate(told[16:]) if i % 4), light.state)
    rate = show(light, lambda t: [tuple(round(255 * v) for v in colorsys.hsv_to_rgb((n / count - t / 6) % 1, 1, 1)) for n in range(count)], 6)
    last = light.controller.loose or b""
    told = light.controller.state()["pieces"]
    check("flow", rate >= 25 and light.online and told == list(last[7:]), f"{rate:.0f} pictures a second")
finally:
    light.release()
strip = banlanx.Controller(entry["address"])
after = strip.state()
strip.close()
check("back", all(after[k] == before[k] for k in ("pieces", "mode", "effect", "color")), f"mode {after['mode']}")
sys.exit(not all(good))
