#!/usr/bin/env python3
"""Check of effects that cross the whole desk (v4/engine/player.py), without devices or a window. About 5 seconds.

    python3 tests/player_check.py

Pass criteria, written before the first run. Expected times come from distance / speed, worked out by hand from the
places on the desk, never from the engine:
  order     Traveling Wave to the right, one light and one dark color, 700 mm in 5 s: the bright part passes Esc, then
            Num +, then the mousepad's open side. Each delay is distance / (140 mm/s), within 0.12 s
  back      to the left the same three are passed in the opposite order
  moved     with the mousepad's place further right, the time from Num + to it grows by that distance / speed. (Not the
            time on the clock: a wave starts from the middle of all devices, which moves too. The first version of this
            check overlooked that and failed; the times of all three lights showed it.)
  drop      Water Drop at H: the ring reaches L and Num 5 and then the mousepad, each after distance / speed, within
            15 % (the crest is broad), and not a moment before half of that time. The mousepad's nearest edge is its back one, 180 - 147 =
            33 against H's 151.9: 118.9 mm, 0.43 s at 273.8 mm/s. (Until 24 Dec 2026 it was the middle of its open side, 358 mm and 1.31 s: a
            light of one color showed a wave at one place. The user asked for real distances, so now it shows it where it is touched first)
  crossing  two drops at A and Num 5, in the app's own colors: midway both crests arrive together and the light is at least
            1.5 times as bright as either makes it alone; at another light and moment, where one alone gives at least a third
            of its peak there, both together give less than .6 of that: a crest meets a trough. After crossing each goes on:
            behind the meeting place the first arrives when it would have alone, within one frame.
            (The first version had fixed limits of 90 and 150 of 765, more than one wave gives there, so it saw nothing.)
  visible   one drop at A gives the mousepad at least 40 of 255 in its brightest channel
  notes     music gets weaker by about 4.5 dB with each octave, so a sound that does exactly that from 200 Hz to 10 kHz, starting at
            -20 dB of full scale, reads as (68 - 20) / 68 = 0.706 at each of its notes, within 0.03 (2 dB); a tone of 100 Hz at -20 dB reads
            0.706 too; hiss at 8 kHz and -90 dB stays below the noise floor of 0.12; a spectrum of 0.70 across the whole
            desk lights every key of a keyboard on the left and of a laptop on the right
  mesh      the whole desk is one picture, and each light shows what is at its own place. Bars of 1/4, 1/2 and 3/4 of its height, with a keyboard in front
            on the left and a laptop at the back on the right: from the first light at the front to the last at the back, exactly the
            lights in that part of the way are lit, whichever device they are in (20 mm around its end are left out, as a bar's end is soft).
            No effect is laid out on each device by itself unless the user asks for that
  same      the place decides, not the device: a second device whose lights are exactly where the keys of the keyboard are, but in another order and
            with other rows and columns, shows in every pattern what the key at that place shows (at most 1 of 255 beside), also after
            it was dragged there from the other side of the desk, and the keyboard goes on as if nothing had moved. A strip around the desk is
            there too. Only "zones" is left out: its colors belong to numbered parts of a device. (Since 31 Dec 2026 also ON_THEIR_WAY below, in "same",
            "net" and "pixels": they run along each device, by the mm that its lights are from its start, so two devices at one place are two ways, and a
            node lies on none and stays dark. tests/strips_check.py says what they have to show. The planes of native/strips.h are not left out.
            "being" and "dream" need not go on as if nothing had moved: the being lives in the place and has other ways to go when something moves in it, and the
            dream lies as one picture over all boards)
  net       the nodes of the mesh shown live, which Arman asked for ("see what is happening on our own mesh and nodes while see on the devices"):
            switching that on and off again in the middle leaves every byte of every real light as it is without, in all patterns, with
            presses, sound and a layer that covers only some lights. A node exactly where a key is shows what that key shows (at most 1
            of 255 beside, from 1.3 s after it is there, "zones", "map" and "heat" left out: they belong to keys). On the empty desk, where
            no light is, a drop reaches a node after distance / speed (300 mm at 273.8 mm/s: 1.10 s, within 15 %). The player gives one
            color for each node of regions.mesh(), in its order, and a layer for a region shows only on the nodes in it
  many      a room of 20 x 20 x 8 m at 100 mm has 201 x 201 x 81 = 3272481 nodes: they are counted without being made (under 1 MB; the list alone
            takes hundreds), and the window is told "many" with that number. At 1000 mm it has 21 x 21 x 9 = 3969: with 63 light points
            they are shown (3969 + 2 x 63 = 4095 of 4096), with 64 not
  pixels    the mesh as the resolution of the effects, which Arman asked for ("change the dpi or resolution of the lighting effects"). With "desk" in
            data["mesh"]["effects"], on 1200 x 600: every key shows exactly the color of its nearest node, worked out here as round(x / mm) and
            round(y / mm), within 1 of 255, in all patterns but "zones", "map" and "heat", with presses; at 200, 100, 50 and 25 mm the keys show at
            most as many colors as they have nodes, and a rainbow shows more of them each time it gets finer. At 10 mm no key is more
            than 7.08 mm (half the diagonal) from its place, and a rainbow of 2000 mm is no farther from the one without a mesh than it is from
            itself 7.08 + 5 mm on (the middle of all lights moves too, by up to 5), measured on a row of lights every mm. (The first version said 6 of 255,
            as if colors changed evenly. They are mixed as the eye sees them: 29 of 255 within 1 mm beside pure green.) A key that is
            pressed lights the keys of its node alike. Without "effects", or with "room" alone, no byte on the desk changes. A strip that
            hangs 45 mm below the edge of the desk in a room follows the desk's mesh too: at 100 mm each piece has its nearest node's color. Beside
            the desk the net goes on, so an end that hangs off is not one block: (1040, 260) is at (1000, 300), (1060, 260) at (1100, 300). A lamp away from
            the desk shows its node of the room's mesh if "room" is in it, and its own place if not. Damaged settings follow no mesh
  mirror    the mousepad set to "Together" has H's color in every frame
  own       set to "Own" with Ice Blue it is 006CB3. The keyboard goes on exactly as without it in Color Sync, Ember and
            Aurora; Traveling Wave starts from the middle of its devices, so there all keys shift by one same time (.02 s)
  meant     a strip with effects of its own is told the layer that moves on it by itself, with half the seconds at double
            tempo: below key effects, beside a layer for the mousepad, not one that is off. Of two it is the lower one if the
            upper one only adds light, and the upper one if that covers it. Nothing for sound, or if it mirrors
  lasting   a light that must not be streamed is told the rainbow with waves over it too, but none of two that move by themselves
  room      a ring from H, 1000 mm/s, reaches a light on the wall behind the desk, a floor lamp to the left of it and the strip below
            the edge after the straight distance / speed, worked out here from the furniture, within 5 % or two frames (first when
            10 % of the largest change shows). The strip has one color, and shows the ring from its place nearest to H on, as
            engine.h says: (-445, 405, -45) from (-204, 202, 0) is 318 mm. (Until 24 Dec 2026: at its place nearest to its own middle, 0.63 s,
            replaced for the same reason as in "drop".) With a room but nothing in the air, the frames are the bytes of no room
  strip     87 chips of their own along the edge of a 1200 x 900 desk, from 300 mm right of its back left corner, clockwise. Chips 0, 18,
            50 and 70 are at (-275, -455), (605, -435), (-105, 455) and (-605, -45), see tests/places_check.py, so a ring of 1000 mm/s
            from (100, 50) comes after 629, 700, 454 and 711 ms. Circles of color that spread by 500 mm in 5 s start from the
            middle of the lights on the desk, the keyboard's at (-140, 240), 708, 1005, 218 and 545 mm away: seen from chip 50 they
            pass the others 4.90, 7.88 and 3.28 s later, within .2 s and whole circles of 5 s. (The first version had them start
            from (100, 50) as shares of the desk, but engine.h lays pictures out over the lights on it.) Below the desk from 200 mm behind its front right corner, in a room, chips 0 and
            86 are at (565, 275) and (325, 415), 45 mm below the top: 519 and 431 ms. Within 20 ms, less than half a chip
  one       the same strip with one color and without a room: the ring comes when it reaches the first place of the strip, the
            front at y 455 seen from y 50: 405 ms, within 20 ms. (Until 24 Dec 2026: its place nearest to its middle, 520 ms, replaced for the
            same reason as in "drop")
  touched   a light of one color shows a ring from a press, water or a beat as soon as it reaches any of its places, and as long as it is at one.
            By hand, 1000 mm/s from (100, -250) to a mousepad of 920 x 294 at (0, 140) on a 1200 x 600 desk, with a keyboard on it: its back
            edge is at y -7, so 243 ms, and its farthest corner (-460, 287) 776 ms. At (0, 200) on 1200 x 900: 53 and (-460, 347), so 303 and
            819 ms. A strip of one color around the desk, its middle line 5 mm outside, from (100, 50): the front at y 305 after 255 ms and
            the corner (-605, -305) after 789 ms, or 455 and (-605, -455), 405 and 867 ms. First light within 20 ms of the first, dark within
            20 ms of the last and the ring's own 52 ms, never dark between.
  brightest while a ring, water, or bass passes, that strip is never darker than 85 % of the brightest of 87 chips of their own in its
            places, and never more than 5 % brighter than the brightest of them ever is: weaker with distance, as at each place
  steady    a thin ring (Water Drop, 14 mm) that runs along it, where its points are 50 mm apart, makes it no brighter again once it fades:
            all rises after the peak together under 5 % of it
  pieces    the same strip with one color, as its controller reports it: the picture gets 87 lights whose frames are the bytes of the 87 chips above,
            and the controller one color, the bytes of the strip with one color if something else reaches as far as the chips do, for every
            effect that is not random. In the service, both of them blink when the strip is to be found
  single    asked for light 33 of the strip, the service makes only that one white, at bytes 99 to 101 of its frame, leaves the
            keyboard as it is, and goes back after 5 s; asked for the whole strip, all of it is white; junk lights nothing
  keyboards Key Glow with the laptop behind the keyboard: G pressed on the laptop lights the laptop's G and nothing on the keyboard, and the
            other way round. A press nobody can place counts for the main keyboard, as before. The system's list, copied from this
            computer, names them 1532:0287 (as lsusb does), "inside" for the PS/2 one, and nothing for a damaged list
  dark      no effect that waits for keys lights anything before the first press: 0 of 255 on both. Only Heat Map has a color for cold
  spectrum  one loud band after the other: Spectrum lights both keyboards for all 32 of them, though they stand side by side. Laid out on
            the whole desk, neither shows all
  settings  40 kinds of damaged device settings never raise and give valid ones
"""
import copy
import math
import random
import sys
import tempfile
import tracemalloc
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from v4.core import convert, desk, keys, layout, looks, regions, room, scene, settings  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.engine import native, player  # noqa: E402
from v4.service import loop  # noqa: E402

KB, PAD, FPS = scene.BLACKWIDOW_V4.id, scene.GOLIATHUS.id, 60
KEYBOARD_X, KEYBOARD_Y = -140, 140  # the middle of the keyboard on the default desk
OPEN = -140 + 466 / 2 + 60  # the middle of the 120 mm beside the keyboard: 153
ESC, H, L, NUM5, PLUS, A = (0, 1), (3, 7), (3, 10), (3, 19), (2, 21), (3, 2)
failed = []


ON_THEIR_WAY = "runners", "meet", "fill", "stack", "typed", "grower", "parts", "crossing", "timer"  # see "same" above


def check(name, ok, detail):
    failed.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def place(key):
    """Where a key is on the desk, from the key table: 19.05 mm per unit, a gap of a quarter below the first row."""
    from v4.core.layout import KEYS
    x, size = next((k[3], k[4]) for k in KEYS if k[1:3] == key)
    row = key[0]
    return (KEYBOARD_X - 23.75 * 19.05 / 2 + (x + size / 2) * 19.05, KEYBOARD_Y - 6.25 * 19.05 / 2 + (row + .5 + (.25 if row else 0)) * 19.05)


def data(**changes):
    found = settings.clean({"sync": {}})[0]
    for key, value in changes.items():
        found[key].update(value)
    return found


def film(d, style, seconds, presses=(), rate=FPS):
    """[(time, keyboard rows, mousepad)]; `presses` are (time, key). The keys of this computer are not read."""
    p, d = player.Player(), looks.clean(convert.convert(d, style)[0])[0]
    p.listen = lambda wanted: None
    p.arrange(d, [scene.BLACKWIDOW_V4, scene.GOLIATHUS], {KB: 0., PAD: 0.})
    waiting, frames = sorted(presses), []
    p.frames(100 - 1 / rate)  # the service draws all the time; what comes before its very first frame is lost
    for i in range(round(seconds * rate)):
        now = 100 + i / rate
        while waiting and waiting[0][0] <= i / rate + 1e-9:
            p.press(waiting.pop(0)[1])
        colors = p.frames(now)
        lights = [tuple(colors[KB][at:at + 3]) for at in range(0, 8 * 23 * 3, 3)]
        frames.append((i / rate, [lights[row * 23:][:23] for row in range(8)], tuple(colors[PAD])))
    return frames


def level(color):
    return sum(color)


def series(frames, key):
    return [level(pad if key == PAD else grid[key[0]][key[1]]) for _, grid, pad in frames]


def middle(values, start, length):
    """When the bright part of a repeating wave passes: the phase of its first harmonic, in seconds."""
    a = 2 * math.pi / length
    part = values[start:start + length]
    c, s = (sum(v * f(a * i) for i, v in enumerate(part)) for f in (math.cos, math.sin))
    return math.atan2(s, c) / a % length / FPS


def travel():
    wave = {"colors": [0xFFFFFF, 0x000000], "seconds": 5, "size": 700, "direction": 0}

    def passes(d):
        frames = film(d, "wave", 7)
        return [middle(series(frames, k), 60, 5 * FPS) for k in (ESC, PLUS, PAD)]

    def after(a, b):
        return (b - a + 2.5) % 5 - 2.5
    where = place(ESC)[0], place(PLUS)[0], OPEN
    for name, turn, sign in (("order", 0, 1), ("back", 180, -1)):
        found = passes(data(wave={**wave, "direction": turn}))
        delays = after(found[0], found[1]), after(found[1], found[2])
        wanted = [sign * (b - a) / 140 for a, b in zip(where, where[1:])]
        wanted = [(w + 2.5) % 5 - 2.5 for w in wanted]
        check(name, all(abs(d - w) < .12 for d, w in zip(delays, wanted)),
              f"Esc to Num + {delays[0]:+.2f} s (by hand {wanted[0]:+.2f}), Num + to mousepad {delays[1]:+.2f} s ({wanted[1]:+.2f})")
    d = data(wave=wave)
    _, before, pad = passes(d)
    before = after(before, pad)
    d["desk"]["arrangements"]["My desk"]["devices"] = [
        {"id": PAD, "x": 560, "y": 180, "angle": 0, "on": True}, {"id": KB, "x": -140, "y": 140, "angle": 0, "on": True}]
    # now nothing of the pad's left end (100) is covered; its open stretch starts at its own middle, 560: 407 mm further
    _, plus, pad = passes(d)
    later = after(before, after(plus, pad))
    wanted = ((560 - OPEN) / 140 + 2.5) % 5 - 2.5
    check("moved", abs(later - wanted) < .12, f"mousepad 407 mm further right: {later:+.2f} s (by hand {wanted:+.2f}, one wave is 5 s)")


def first_crest(values, share=.5):
    """When the first crest is highest: the largest value before it falls below half again."""
    top = max(values)
    start = next((i for i, v in enumerate(values) if v > share * top), None)
    if start is None or not top:
        return None
    end = next((i for i in range(start, len(values)) if values[i] < share * max(values[start:i + 1])), len(values))
    return max(range(start, end), key=values.__getitem__) / FPS


def water():
    d = data(drop={"seconds": 1.6, "echo": False, "colors": [0x202020, 0xFFFFFF], "fade_time": 8})
    speed = 23 * 19.05 / 1.6
    alone = film(d, "drop", 3, [(0, H)])
    x, y = place(H)
    result, fine = [], True
    # The time the crest needs to leave the finger is the same for all, so arrivals are compared with those at L.
    start = None
    for key, at in ((L, place(L)), (NUM5, place(NUM5)), (PAD, (place(H)[0], 180 - 294 / 2))):
        distance, values = math.dist((x, y), at), series(alone, key)
        when = first_crest(values)
        start = start if start is not None else when - distance / speed
        quiet = max(values[:int(distance / speed / 2 * FPS)] or [0]) < 12 or key == L
        off = (when - start) / (distance / speed) - 1
        fine = fine and quiet and abs(off) < .15
        result.append(f"{distance:.0f} mm {when - start:.2f} s (by hand {distance / speed:.2f})")
    check("drop", fine, ", ".join(result))

    d = data(drop={"echo": False})
    one, two = film(d, "drop", 3, [(0, A)]), film(d, "drop", 3, [(0, NUM5)])
    both = film(d, "drop", 3, [(0, A), (0, NUM5)])
    keys = [(led.row, led.column) for led in scene.BLACKWIDOW_V4.leds if led.row < 6]
    lines = {k: tuple(series(f, k) for f in (one, two, both)) for k in keys}
    rise = max(((c / max(a, b), k, i) for k, (x1, x2, x3) in lines.items() for i, (a, b, c) in enumerate(zip(x1, x2, x3))
                if k == (3, 11) and min(a, b) > .8 * min(max(x1), max(x2))), default=(0, None, 0))
    fall = min(((c / max(a, b), k, i) for k, (x1, x2, x3) in lines.items() for i, (a, b, c) in enumerate(zip(x1, x2, x3))
                if a > max(x1) / 3 and a >= b or b > max(x2) / 3 and b > a), default=(9, None, 0))
    behind = PLUS  # beyond Num 5, seen from A
    lone, met = first_crest(series(one, behind)[60:]), first_crest([c - b for b, c in zip(series(two, behind)[60:], series(both, behind)[60:])])
    check("crossing", rise[0] >= 1.5 and fall[0] < .6, f"in step {rise[0]:.2f} times as bright as one alone (at {rise[1]}, {rise[2] / FPS:.2f} s), "
          f"canceling {fall[0]:.2f} (at {fall[1]}, {fall[2] / FPS:.2f} s)")
    check("goes on", lone is not None and met is not None and abs(lone - met) <= 1.01 / FPS, f"behind the meeting place at {1 + (lone or 0):.2f} s alone, {1 + (met or 0):.2f} s after crossing")


    reach = max(max(pad) for _, _, pad in one)
    check("visible", reach >= 40, f"{reach} of 255 on the mousepad")


def meant():
    strip = scene.Device("banlanx:x", "Strip", "strip", 4350, 10, 1, 1, (scene.Led(0, 0, ((2000., 5.),)),))
    wave, pad, result = {"pattern": "wave"}, [{"device": PAD}], {}
    cases = {"wave": [wave], "keys": [wave, {"pattern": "glow"}], "pad": [wave, {"pattern": "fire", "lights": pad}],
             "off": [wave, {"pattern": "fire", "on": False}], "two": [wave, {"pattern": "stars", "blend": "add"}], "covered": [wave, {"pattern": "stars"}],
             "elsewhere": [{**wave, "lights": pad}], "sound": [{"pattern": "music"}], "mirror": [wave]}
    show = player.Player()
    show.listen = lambda wanted: None
    for name, layers in cases.items():
        raw = {"looks": [{"name": "x", "layers": layers, "tempo": 2.}], "app": {"brightness": 50}}
        if name == "mirror":
            raw["devices"] = {strip.id: {"mode": "mirror", "look": "", "brightness": 100}}
        show.arrange(looks.clean(raw)[0], [scene.BLACKWIDOW_V4, scene.GOLIATHUS, strip], {})
        show.frames(1.)
        found = show.meant[strip.id]
        result[name] = found["pattern"], found["seconds"], len(found["colors"]), found["level"]
    check("meant", result.pop("covered")[0] == "stars" and all(
              found == (("wave", 3., 6, .5) if name in ("wave", "keys", "pad", "off", "two") else ("", 0., 0, .5)) for name, found in result.items()),
          ", ".join(f"{name}: {found[0] or 'nothing'}" for name, found in result.items()))


def lasting():
    """For a light that is not streamed, waves over a rainbow must not end the rainbow: the owner's mouse stood still in red."""
    mouse, result = scene.Device("m", "M", "mouse", 60, 120, 1, 1, (Led(0, 0, ((30., 60.),)),)), {}
    rainbow, wet = {"pattern": "sync", "colors": [0xFF0000, 0x00FF00, 0x0000FF], "seconds": 11.}, {"pattern": "water", "blend": "add"}
    show = player.Player()
    show.listen = lambda wanted: None
    for name, layers in (("alone", [rainbow]), ("waves", [rainbow, wet]), ("two", [rainbow, {"pattern": "comets", "blend": "add"}]), ("only waves", [wet])):
        show.arrange(looks.clean({"looks": [{"name": "x", "layers": layers}]})[0], [scene.BLACKWIDOW_V4, mouse], {})
        color, told = show.lasting("m")
        result[name] = color, told and (told["pattern"], told["seconds"])
    check("lasting", result["alone"] == result["waves"] == (0xFF0000, ("sync", 11.)) and result["two"][1] is None and result["only waves"][1][0] == "water", str(result))


def separate():
    d = data(devices={PAD: {"mode": "mirror", "style": "sync", "brightness": 100}})
    frames = film(d, "aurora", 2) + film(d, "wave", 2)
    check("mirror", all(tuple(pad) == tuple(grid[3][7]) for _, grid, pad in frames), f"{len(frames)} frames")
    way = {PAD: {"mode": "own", "style": "ice", "brightness": 100}}
    same, colors = True, set()
    for style in ("sync", "ember", "aurora"):
        flow, own = film(data(), style, 2), film(data(devices=way), style, 2)
        same = same and [g for _, g, _ in own] == [g for _, g, _ in flow]
        colors |= {tuple(p) for _, _, p in own}
    wave = {"colors": [0xFFFFFF, 0]}
    flow, own = film(data(wave=wave), "wave", 7), film(data(wave=wave, devices=way), "wave", 7)
    shifts = [(middle(series(own, k), 60, 300) - middle(series(flow, k), 60, 300)) % 5 for k in (ESC, H, PLUS)]
    check("own", colors == {(0, 0x6C, 0xB3)} and same and max(shifts) - min(shifts) < .02,
          f"mousepad {colors}, keyboard unchanged: {same}, wave shifted by {', '.join(f'{s:.3f}' for s in shifts)} s")
    junk = [None, 5, "x", [], {}, float("nan"), True, {"a": 1}]
    raws = [{PAD: j} for j in junk] + [{PAD: {key: j}} for j in junk for key in ("mode", "style", "brightness")] + junk
    fine = all(e["mode"] in settings.WAYS and e["style"] in settings.STYLES and 0 <= e["brightness"] <= 100
               for raw in raws for e in settings.clean({"sync": {}, "devices": raw})[0]["devices"].values())
    check("settings", fine, f"{len(raws)} kinds")


def in_room():
    panel, lamp = (Device(id, id, "other", 100, 100, 1, 1, (Led(0, 0, ((50, 50),)),)) for id in ("t:panel", "t:lamp"))
    strip = Device("t:strip", "Strip", "strip", 4000, 10, 1, 1, (Led(0, 0, tuple(((i + .5) * 50, 5.) for i in range(80))),))
    things = [{"id": "d", "kind": "desk", "y": -1300}, {"id": "p", "kind": "light panel", "device": panel.id, "x": 500, "y": -1750, "z": 1600, "size": [300, 20, 300]},
              {"id": "l", "kind": "floor lamp", "device": lamp.id, "x": -1500, "y": 0}]

    def frames(devices, things):
        d = looks.clean(convert.convert(data(), "sync")[0])[0]
        looks.add(d, "Ring", [{"pattern": "ripple", "speed": 1000., "room": 1, "crests": 1, "colors": [0xFFFFFF]}])
        looks.show(d, "Ring")
        if strip in devices:
            d["desk"]["arrangements"]["My desk"]["devices"] = [{"id": strip.id, **desk.around({"width": 1600, "depth": 800}, strip, 4000)}]
        if things:
            d["rooms"], problems = room.clean({"current": "R", "rooms": {"R": {"things": things}}}, d["desk"])
            assert not problems, problems
        p = player.Player()
        p.listen = lambda wanted: None
        p.arrange(d, devices, {})
        p.frames(100 - 1 / FPS)
        p.press(H)
        return [p.frames(100 + i / FPS) for i in range(4 * FPS)], d
    ours = [scene.BLACKWIDOW_V4, scene.GOLIATHUS]
    found, d = frames([*ours, panel, lamp, strip], things)
    x, y = place(H)
    y += 50  # the default desk is 100 mm deeper than the one that KEYBOARD_Y is for
    lamp_high = next(t for t in room.now(d)["things"] if t["id"] == "l")
    high = lamp_high["size"][2] - lamp_high["details"]["shade"] / 2
    points = [p[:3] for p in room.lifted(d, [strip])[strip.id][0]]
    wanted = {panel.id: math.dist((x, y, 740), (500, -1750 + 1300 + 10, 1750)), lamp.id: math.dist((x, y, 740), (-1500, 1300, high)),
              strip.id: min(math.dist((x, y, 0), p) for p in points)}
    came = {}
    for id in wanted:
        values = [sum(f[id][:3]) for f in found]
        came[id] = next(i for i, v in enumerate(values) if v - values[0] > .1 * (max(values) - values[0])) / FPS
    check("room", all(abs(came[id] - far / 1000) <= max(.05 * far / 1000, 2 / FPS) for id, far in wanted.items()),
          ", ".join(f"{id[2:]} {came[id]:.2f} s (by hand {far / 1000:.2f})" for id, far in wanted.items()))
    check("flat room", frames(ours, things[:1])[0] == frames(ours, ())[0], "the same bytes with and without a room")


def on_strip():
    chips = Device("t:strip", "Strip", "strip", 4350, 10, 1, 87, tuple(Led(0, i, ((25. + 50 * i, 5.),)) for i in range(87)))
    single = replace(chips, columns=1, leds=(Led(0, 0, tuple(led.points[0] for led in chips.leds)),))
    rate, source = 250, (100, 50)

    def frames(strip, what, start, layer, in_room=False, seconds=1.2):
        d = looks.clean(convert.convert(data(), "sync")[0])[0]
        looks.add(d, "Test", [layer])
        looks.show(d, "Test")
        now = d["desk"]["arrangements"]["My desk"]
        now.update(width=1200, depth=900)
        entry = {"id": strip.id, "on": True, **desk.along(now, strip, strip.width, what)}
        desk.set_start(now, strip, entry, start)
        now["devices"] = [entry]
        if in_room:
            d["rooms"], problems = room.clean({"current": "R", "rooms": {"R": {"things": [{"id": "d", "kind": "desk"}]}}}, d["desk"])
            assert not problems, problems
        p = player.Player()
        p.listen = lambda wanted: None
        p.arrange(d, [scene.BLACKWIDOW_V4, strip], {})
        p.frames(100 - 1 / rate)
        p.touch(source)
        shown = [p.frames(100 + i / rate)[strip.id] for i in range(round(seconds * rate))]
        return [[sum(frame[3 * i:3 * i + 3]) for frame in shown] for i in range(len(strip.leds))]

    def came(values):
        return next((i for i, v in enumerate(values) if v - values[0] > .1 * (max(values) - values[0])), -rate) / rate
    ring = {"pattern": "ripple", "speed": 1000., "room": 1, "crests": 1, "colors": [0xFFFFFF]}
    found = frames(chips, "desk", ["back left", 300], ring)
    seen = [(came(found[i]), wanted) for i, wanted in ((0, .629), (18, .700), (50, .454), (70, .711))]
    found = frames(chips, "under", ["front right", -200], ring, in_room=True)
    seen += [(came(found[i]), wanted) for i, wanted in ((0, .519), (86, .431))]
    found = frames(chips, "desk", ["back left", 300], {"pattern": "radial", "seconds": 5, "scale": 500, "colors": [0xFFFFFF, 0]}, seconds=5)
    a = 2 * math.pi / 5 / rate
    phase = [math.atan2(*(sum(v * f(a * i) for i, v in enumerate(found[chip])) for f in (math.sin, math.cos))) / a / rate for chip in (0, 18, 50, 70)]
    order = [((p - phase[2]) % 5, wanted) for p, wanted in zip(phase, (4.90, 2.88, 0, 3.28))]
    check("strip", all(abs(t - wanted) < .02 for t, wanted in seen) and all(abs((t - wanted + 2.5) % 5 - 2.5) < .2 for t, wanted in order),
          f"{', '.join(f'{1000 * t:.0f} ms ({1000 * w:.0f})' for t, w in seen)}; circles {', '.join(f'{t:.2f} s ({w:.2f})' for t, w in order)}")
    found = frames(single, "desk", ["back left", 300], ring)
    check("one", abs(came(found[0]) - .405) < .02, f"{1000 * came(found[0]):.0f} ms (by hand 405)")

    def bytes_of(strips, name):
        d = looks.clean(convert.convert(data(), "sync")[0])[0]
        looks.add(d, "Test", [{"pattern": name}])
        looks.show(d, "Test")
        now = d["desk"]["arrangements"]["My desk"]
        now.update(width=1200, depth=900)
        now["devices"] = [{"id": strip.id, "on": True, **desk.along(now, strip, strip.width, "desk")} for strip in strips]
        p = player.Player()
        p.listen = lambda wanted: None
        p.arrange(d, [scene.BLACKWIDOW_V4, *strips], {})
        p.frames(100 - 1 / 30)
        p.touch(source)
        return [p.frames(100 + i / 30) for i in range(45)]
    ends, id = replace(chips, id="t:ends"), single.id
    random = {"drift", "cycle", "steps", "fixed", "stars", "matrix", "radar", "zones"}  # by the number of the device or light
    names, wrong = [name for name in native.patterns() if name != "follow"], []
    for name in names:
        made, whole = bytes_of([scene.pieces(single)], name), bytes_of([chips], name)
        wrong += [name] * any(a[id] != b[id] or a[KB] != b[KB] or len(a[id + scene.ONE]) != 3 for a, b in zip(made, whole))
        if name not in random:
            wrong += [name + " as one"] * any(a[id + scene.ONE] != b[id] for a, b in zip(made, bytes_of([ends, single], name)))
    strip, places = scene.pieces(single), {id: ()}
    service = SimpleNamespace(note=lambda name: loop.ipc.collect(name), identified=(id, 10), alone="", devices=[strip], single=set(), asleep=False, resting=set(), battery=False, places=places,
                              engine=SimpleNamespace(shown={id: (None, "", 1.)}, meant={}))
    kept, loop.ipc.collect = loop.ipc.collect, lambda name: None
    try:
        blinks = loop.Service.finish(service, {id: bytes(261), id + scene.ONE: bytes(3)}, 10.1)
    finally:
        loop.ipc.collect = kept
    check("pieces", strip == replace(chips, together=True) and not wrong and blinks == {id: b"\xff" * 261, id + scene.ONE: b"\xff" * 3},
          f"{len(names)} effects, different: {', '.join(wrong) or 'none'}")


def touched():
    ring = {"pattern": "ripple", "speed": 1000., "room": 1, "crests": 1, "colors": [0xFFFFFF]}
    rate, right, seen = 250, True, []

    def strip(chips):
        points = [(25. + 50 * i, 5.) for i in range(chips)]
        many = Device("t:strip", "Strip", "strip", 50 * chips, 10, 1, chips, tuple(Led(0, i, (p,)) for i, p in enumerate(points)))
        return many, replace(many, columns=1, leds=(Led(0, 0, tuple(points)),))

    def film(depth, pad_y, things, layer, source, seconds=1.2, hear=None):
        """[{device id: the brightest channel of each of its lights}] from the moment of the touch on, or of the beat."""
        d = looks.clean(convert.convert(data(), "sync")[0])[0]
        looks.add(d, "Test", [layer])
        looks.show(d, "Test")
        now = d["desk"]["arrangements"]["My desk"]
        now.update(width=1200, depth=depth)
        now["devices"] = [{"id": id, "on": True, "x": 0, "y": pad_y, "angle": 0} for id in (KB, PAD)]
        now["devices"] += [{"id": t.id, "on": True, **desk.along(now, t, t.width, "desk")} for t in things if t.kind == "strip"]
        p = player.Player()
        p.listen = lambda wanted: None
        p.arrange(d, [scene.BLACKWIDOW_V4, *things], {})
        p.frames(100 - 1 / rate)
        if source:
            p.touch(source)
        found = []
        for i in range(round(seconds * rate)):
            if hear:
                p.engines["desk"].bands([hear(i / rate)] * 110)
            frame = p.frames(100 + i / rate)
            found.append({t.id: [max(frame[t.id][j:j + 3]) for j in range(0, len(frame[t.id]), 3)] for t in things})
        return found
    for depth, pad_y, chips, pad_first, pad_last, first, last in ((600, 140, 72, 243, 776, 255, 789), (900, 200, 87, 303, 819, 405, 867)):
        many, one = strip(chips)
        for id, source, begins, ends in ((PAD, (100, -250), pad_first, pad_last), (one.id, (100, 50), first, last)):
            values = [f[id][0] for f in film(depth, pad_y, [scene.GOLIATHUS, one], ring, source)]
            lit = [1000 * i / rate for i, v in enumerate(values) if v > .1 * max(values)]
            dark = sum(v <= .1 * max(values) for v in values[round(lit[0] * rate / 1000):round(lit[-1] * rate / 1000)])
            right &= abs(lit[0] - begins) <= 20 and -72 <= lit[-1] - ends - 52 <= 20 and not dark
            seen.append(f"{lit[0]:.0f} to {lit[-1]:.0f} ms (by hand {begins} to {ends + 52}), {dark} dark")
    check("touched", right, "; ".join(seen))
    least, most = {}, {}
    layers = {"ripple": ring, "water": {"pattern": "water"}, "rings": {"pattern": "rings", "background": 0}}
    for name, layer in layers.items():
        def beat(t):
            return max(0., 1 - 6 * t)
        source, hear = (None, beat) if name == "rings" else ((100, 50), None)
        alone, chip = ([f[t.id] for f in film(900, 200, [t], layer, source, 2.5, hear)] for t in (one, many))
        best = [max(f) for f in chip]
        least[name] = min((a[0] / b for a, b in zip(alone, best) if b >= 25), default=0)
        most[name] = max(a[0] for a in alone) / max(best)
    check("brightest", min(least.values()) >= .85 and max(most.values()) <= 1.05,
          ", ".join(f"{name} {100 * least[name]:.0f} to {100 * most[name]:.0f} %" for name in layers))
    values = [f[one.id][0] for f in film(900, 200, [one], {"pattern": "drop", "scale": 900, "echo": 0}, (100, 50), 1.6)]
    peak = values.index(max(values))
    rose = sum(max(0, b - a) for a, b in zip(values[peak:], values[peak + 1:]))
    check("steady", values[peak] > 25 and rose < .05 * values[peak], f"peak {values[peak]} of 255, {rose} up again")


def single():
    strip = Device("t:strip", "Strip", "strip", 4350, 10, 1, 87, tuple(Led(0, i, ((25. + 50 * i, 5.),)) for i in range(87)))
    devices, asked = [scene.BLACKWIDOW_V4, strip], []
    service = SimpleNamespace(note=lambda name: loop.ipc.collect(name), identified=("", -math.inf), alone="", devices=devices, single=set(), asleep=False, resting=set(), battery=False, places={d.id: () for d in devices},
                              engine=SimpleNamespace(shown={d.id: (None, "", 1.) for d in devices}, meant={}))
    frames, kept, loop.ipc.collect = {d.id: bytes([9]) * 3 * d.rows * d.columns for d in devices}, loop.ipc.collect, lambda name: asked.pop() if asked else None

    def shown(text, now, later=0.):
        asked.append(text)
        found = loop.Service.finish(service, frames, now)
        return loop.Service.finish(service, frames, now + later) if later else found
    try:
        one, whole = shown("t:strip\n33", 10), shown("t:strip", 20)
        fine = one["t:strip"] == bytes(99) + b"\xff" * 3 + bytes(3 * 53) and one[KB] == frames[KB] and whole["t:strip"] == b"\xff" * 261
        fine = fine and shown("t:strip\n33", 30, 5.1) == frames and not any(any(shown("t:strip\n" + junk, 40)["t:strip"]) for junk in ("87", "-1", "x", "3\n3"))
    finally:
        loop.ipc.collect = kept
    check("single", fine, "one chip of 87")


LISTED = """I: Bus=0011 Vendor=0001 Product=0001 Version=ab83
N: Name="AT Translated Set 2 keyboard"
P: Phys=isa0060/serio0/input0

I: Bus=0003 Vendor=1532 Product=0287 Version=0111
N: Name="Razer Razer BlackWidow V4"
"""


def two_keyboards():
    board, laptop = scene.BLACKWIDOW_V4, scene.TITAN_KEYBOARD
    saved = looks.clean(convert.convert(data(), "drop")[0])[0]
    saved["desk"] = {**saved["desk"], "devices": {**saved["desk"].get("devices", {}), KB: {"x": -250, "y": 100}, laptop.id: {"x": 250, "y": -200}}}
    ours, key = [board, laptop], layout.NAMES["G"]
    at = {KB: key[0] * board.columns + key[1], laptop.id: 0x0A}  # 0x0A is G in the USB HID usage table

    def lit(source):
        next(look for look in saved["looks"] if look["name"] == saved["showing"]["look"])["layers"] = [{"pattern": "glow", "id": 1}]
        play = player.Player()
        play.listen = lambda wanted: None  # nobody types here
        play.arrange(saved, ours, {})
        play.frames(1.)
        play.press(key, source)
        play.frames(1.01)
        frames = play.frames(1.1)
        return {id: (max(frames[id][3 * cell:3 * cell + 3]) > 60, max(frames[id])) for id, cell in at.items()}
    seen = {source: lit(source) for source in (keys.INSIDE, KB, "", "1234:5678")}
    with tempfile.TemporaryDirectory() as folder:  # Windows can't open a NamedTemporaryFile a second time
        file = Path(folder) / "devices"
        file.write_text(LISTED)
        names = keys.boards(str(file))
    check("keyboards", seen[keys.INSIDE][laptop.id][0] and seen[keys.INSIDE][KB] == (False, 0) and all(
        seen[other][KB][0] and seen[other][laptop.id] == (False, 0) for other in (KB, "", "1234:5678"))
        and names == {"AT Translated Set 2 keyboard": keys.INSIDE, "Razer Razer BlackWidow V4": KB} and keys.boards("/nowhere") == {}, f"{seen}")

    places = {KB: scene.Place(-250), laptop.id: scene.Place(250)}

    def top(layer, feed=lambda engine: None):
        engine = native.Engine(ours, places)
        look = looks.drawable({"groups": {}}, {"tempo": 1., "layers": [layer]})
        for i in range(12):
            feed(engine)
            frames = engine.render(look, 1 + i / 30)
        return [max(frames[device.id]) for device in ours]
    idle = {name: top({"pattern": name}) for name, pattern in native.patterns().items() if pattern.reacts == "keys" and name != "heat"}
    check("dark", len(idle) >= 7 and all(light == [0, 0] for light in idle.values()), str(idle))
    shown = {}
    for spread in ({"spread": 1}, {}):
        bands = [top({"pattern": "music", "auto_gain": 0, "floor": 0, **spread}, lambda e, b=b: e.bands([float(b == i) for i in range(32)])) for b in range(32)]
        shown[len(spread)] = [sum(light[i] > 60 for light in bands) for i in (0, 1)]
    check("spectrum", shown[1] == [32, 32] and max(shown[0]) < 32, f"bands shown by keyboard and laptop: {shown[1]}, on the whole desk {shown[0]}")


def notes():
    import numpy as np
    from v4.engine.inputs import Analyzer

    def heard(tones):
        analyzer, t = Analyzer(48000), np.arange(16384) / 48000
        wave = sum(10 ** (level / 20) * np.sin(2 * np.pi * f * t + k) for k, (f, level) in enumerate(tones))
        bands = analyzer.analyze(np.stack([wave, wave], axis=1))[0]
        return bands, [max(bands[max(0, i - 1):i + 1]) for i in (np.searchsorted(analyzer.edges, f) for f, _ in tones)]
    music = [(200 * 2 ** (n / 3), -20 - 1.5 * n) for n in range(17)]
    bands, levels = heard(music)
    low, hiss = heard([(100, -20)])[1][0], max(heard([(8000, -90)])[0])
    check("notes", all(abs(v - .706) <= .03 for v in levels) and abs(low - .706) <= .03 and hiss < .12,
          f"{min(levels):.2f} to {max(levels):.2f} from 200 Hz to 8 kHz, 100 Hz {low:.2f}, hiss {hiss:.2f}")
    left, right = scene.BLACKWIDOW_V4, scene.TITAN_KEYBOARD
    engine = native.Engine([left, right], {left.id: scene.Place(-150), right.id: scene.Place(290)})
    look = looks.drawable({"groups": {}}, {"tempo": 1., "layers": [{"pattern": "music", "spread": 0, "colors": [0xFFFFFF], "release": 0}]})
    for i in range(12):
        engine.bands([.7] * 110)
        frames = engine.render(look, 1 + i / 30)

    def lit(frames, device):
        return [max(frames[device.id][3 * (led.row * device.columns + led.column):][:3]) > 60 for led in device.leds]
    shares = [sum(lit(frames, device)) / len(device.leds) for device in (left, right)]
    check("level", min(shares) == 1, f"lit keys, keyboard {shares[0]:.0%}, laptop {shares[1]:.0%}")

    places = {left.id: scene.Place(-148, 95), right.id: scene.Place(286, -98)}
    look = looks.drawable({"groups": {}}, {"tempo": 1., "layers": [{"pattern": "music", "colors": [0xFFFFFF], "release": 0, "floor": 0, "auto_gain": 0}]})
    y = {d.id: [sum(p[1] for p in led.points) / len(led.points) - d.height / 2 + places[d.id].y for led in d.leds] for d in (left, right)}
    front, back = max(max(v) for v in y.values()), min(min(v) for v in y.values())
    wrong, counts = [], []
    for level in (.25, .5, .75):
        engine, end = native.Engine([left, right], places), front - level * (front - back)
        for i in range(12):
            engine.bands([level] * 110)
            frames = engine.render(look, 1 + i / 30)
        for device in (left, right):
            on = lit(frames, device)
            wrong += [(device.name, level, round(at)) for at, shown in zip(y[device.id], on) if abs(at - end) > 20 and shown != (at > end)]
            counts.append(f"{sum(on)} of {len(on)}")
    each = [name for name, pattern in native.patterns().items() if any(p.name == "spread" and p.default for p in getattr(pattern, "parameters", {}).values())]
    check("mesh", not wrong and not each, f"lit on keyboard and laptop at 1/4, 1/2, 3/4: {counts}, wrong {len(wrong)} {wrong[:3]}, on each device by itself: {each}")


def same():
    keys, mixed = scene.BLACKWIDOW_V4, list(scene.BLACKWIDOW_V4.leds)
    random.Random(5).shuffle(mixed)
    other = replace(keys, id="other", name="Other", rows=1, columns=len(mixed), leds=tuple(replace(led, row=0, column=i) for i, led in enumerate(mixed)))
    rim = [(-560 + 40 * i, y) for y in (-260, 260) for i in range(29)]
    strip = scene.Device("rim", "Rim", "strip", 1200, 600, 1, len(rim), tuple(scene.Led(0, i, ((x + 600, y + 300),)) for i, (x, y) in enumerate(rim)))
    here, there, wrong = scene.Place(-148, 95), scene.Place(290, -95), {}

    def play(name, moves):
        engine = native.Engine([keys, other, strip], {keys.id: here, "other": there if moves else here, "rim": scene.Place()})
        look, frames = looks.drawable({"groups": {}}, {"tempo": 1., "layers": [{"pattern": name, **({"seconds": 2} if "seconds" in native.patterns()[name].parameters else {})}]}), []
        for i in range(120):
            now = 1 + i / 30
            if moves and i == 60:
                engine.arrange([keys, other, strip], {keys.id: here, "other": here, "rim": scene.Place()})
            if i % 20 == 5:
                engine.touch(-148 + 3 * i, 95 - i / 2, now)
            engine.bands([.5 + .5 * math.sin(i / 7 + b / 5) for b in range(110)])
            frames.append(engine.render(look, now))
        return frames
    for name in native.patterns():
        if name in ("zones", "map", "follow", *ON_THEIR_WAY):
            continue
        still, moved = play(name, False), play(name, True)
        far = 0
        for frames, first in ((still, 0), (moved, 100)):  # 1.3 s after the move, as the engine smooths what flashes
            for frame in frames[first:]:
                for i, led in enumerate(mixed):
                    at = 3 * (led.row * keys.columns + led.column)
                    far = max(far, *(abs(a - b) for a, b in zip(frame["other"][3 * i:3 * i + 3], frame[keys.id][at:at + 3])))
        beside = max(abs(a - b) for one, two in zip(still, moved) for a, b in zip(one[keys.id], two[keys.id]))
        if far > 1 or beside > 1 and name not in ("being", "dream"):
            wrong[name] = far, beside
    check("same", not wrong, f"{len(native.patterns()) - 3 - len(ON_THEIR_WAY)} patterns; wrong (apart at one place, changed by the move): {wrong}")


def net():
    keys, rim = scene.BLACKWIDOW_V4, scene.GOLIATHUS
    here, below = scene.Place(-148, 95), scene.Place(100, -120)
    known = [(led.row, led.column, points[0]) for led, points in scene.on_desk(keys, here)][::7]
    spots = [point for _, _, point in known] + [(x, y) for y in range(-300, 301, 100) for x in range(-600, 601, 100)]
    nodes = scene.net(spots)
    cover = {"pattern": "gradient", "id": 7, "opacity": .5, "lights": [{"device": keys.id, "cells": [[2, c] for c in range(23)]}]}

    def play(layers, on, off=1000):
        engine, frames = native.Engine([keys, rim], {keys.id: here, rim.id: below}, (-600, -300, 600, 300)), []
        look = {"tempo": 1., "layers": layers}
        for i in range(130):
            now = 1 + i / 30
            if i in (on, off):
                engine.arrange([keys, rim] + [nodes] * (i == on), {keys.id: here, rim.id: below}, (-600, -300, 600, 300))
            if i % 20 == 5:
                engine.touch(-148 + 3 * i, 95 - i / 2, now)
            engine.bands([.5 + .5 * math.sin(i / 7 + b / 5) for b in range(110)])
            frames.append(engine.render(look, now))
        return frames
    changed, apart = {}, {}
    for name in native.patterns():
        one = {"pattern": name, "id": 3, **({"seconds": 2} if "seconds" in native.patterns()[name].parameters else {})}
        alone, seen = play([one, cover], -1), play([one, cover], 40, 90)
        far = max(abs(a - b) for first, second in zip(alone, seen) for id in (keys.id, rim.id) for a, b in zip(first[id], second[id]))
        if far:
            changed[name] = far
        if name not in ("zones", "map", "heat", *ON_THEIR_WAY):
            far = 0
            for frame in play([one], 40)[80:]:
                for i, (row, column, _) in enumerate(known):
                    at = 3 * (row * keys.columns + column)
                    far = max(far, *(abs(a - b) for a, b in zip(frame[scene.NET][3 * i:3 * i + 3], frame[keys.id][at:at + 3])))
            if far > 1:
                apart[name] = far
    # A drop on the empty desk
    engine = native.Engine([keys, scene.net([(200, -200), (500, -200)])], {keys.id: scene.Place(-300, 150)}, (-600, -300, 600, 300))
    look, bright = {"tempo": 1., "layers": [{"pattern": "drop", "scale": 600, "seconds": 600 / 273.8, "colors": [0xFFFFFF], "background": 0}]}, []
    engine.render(look, 0.)
    engine.touch(200, -200, 0.)
    for i in range(1, 260):
        bright.append((max(engine.render(look, i / 100)[scene.NET][3:]), i / 100))
    top = max(bright)[0]
    middle = [t for v, t in bright if v >= .9 * top]
    after = sum(middle) / len(middle)
    # The player
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "Traveling Wave")[0])[0]
    data["regions"] = {"Left": {"on": "desk", "shape": "box", "x": -400., "y": 0., "width": 400., "depth": 600., "angle": 0., "shown": True, "color": 0xFFFFFF}}
    looks.find(data, data["showing"]["look"])["layers"] = [{"pattern": "gradient", "colors": [0x0000FF]}, {"pattern": "gradient", "colors": [0xFF0000], "lights": [{"region": "Left"}]}]
    play = player.Player()
    play.listen = lambda wanted: None
    play.arrange(data, [keys, rim], {}, net="desk")
    got, want = play.frames(1.), regions.mesh(data, {})[0]
    colors = got.pop(scene.NET)
    wrong = [n for i, n in enumerate(want) if colors[3 * i:3 * i + 3] != (b"\xff\0\0" if -600 <= n[0] <= -200 and abs(n[1]) <= 300 else b"\0\0\xff")]  # the box by hand
    play.arrange(data, [keys, rim], {})
    gone = scene.NET not in play.frames(1.1) and set(got) == {keys.id, rim.id}
    play.close()
    check("net", not changed and not apart and top >= 40 and abs(after / (300 / 273.8) - 1) < .15 and len(colors) == 3 * len(want) and not wrong and gone,
          f"{len(native.patterns())} patterns; real lights changed: {changed}; node and key apart: {apart}; a drop reaches 300 mm after {after:.2f} s (1.10), "
          f"{top} of 255; {len(want)} nodes, {len(colors) // 3} colors, wrong {wrong[:3]}, gone when off: {gone}")


def many():
    big = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "Traveling Wave")[0])[0]
    big["rooms"], problems = room.clean({"current": "R", "rooms": {"R": {"width": 20000, "depth": 20000, "height": 8000}}}, big["desk"])
    big["mesh"] = {"desk": 50, "room": 100}
    tracemalloc.start()
    net = player.Player.nodes(big, "room", 100)
    peak = tracemalloc.get_traced_memory()[1] / 1e6
    tracemalloc.stop()
    told = loop.Service.net_facts(SimpleNamespace(engine=SimpleNamespace(net=net), net="room", data=big), {})
    big["mesh"]["room"] = 1000
    shown = [bool(player.Player.nodes(big, "room", used)[0]) for used in (63, 64)]
    check("many", not problems and peak < 1 and (told["count"], told["why"], told["apart"]) == (3272481, "many", 100) and shown == [True, False],
          f"{peak:.2f} MB, told {told}, 3969 nodes with 63 and 64 light points: {shown}")


def pixels():
    keys, pad = scene.BLACKWIDOW_V4, scene.GOLIATHUS
    lamp = Device("t:lamp", "Lamp", "other", 100, 100, 1, 1, (Led(0, 0, ((50, 50),)),))
    base = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "Traveling Wave")[0])[0]
    base["desk"]["arrangements"]["My desk"].update(width=1200, depth=600)
    base["rooms"], problems = room.clean({"current": "R", "rooms": {"R": {"things": [
        {"id": "d", "kind": "desk", "y": -1300}, {"id": "l", "kind": "floor lamp", "device": lamp.id, "x": -1500, "y": 130}]}}}, base["desk"])
    assert not problems, problems

    def play(layer, mm=50, effects=(), net="desk", count=40):
        d = copy.deepcopy(base)
        d["mesh"] = regions.clean_mesh({"desk": mm, "room": 500, **({"effects": list(effects)} if effects else {})}, problems)
        looks.add(d, "It", [layer])
        looks.show(d, "It")
        p = player.Player()
        p.listen = lambda wanted: None
        p.arrange(d, [keys, pad, lamp], {}, net=net)
        frames = []
        for i in range(count):
            if i == 5:
                p.press(H)
            frames.append(p.frames(100 + i / 15))
        places = {(led.row, led.column): points[0] for led, points in scene.on_desk(*p.places[keys.id])}
        return frames, places, net and regions.mesh(d, {}, net)[0]

    def near(at, mm):
        return round((at[1] + 300) / mm) * (1200 // mm + 1) + round((at[0] + 600) / mm)

    def color(frame, id, i):
        return frame[id][3 * i:3 * i + 3]
    apart, counts, wave = {}, [], {"pattern": "wave", "scale": 700}
    for name in native.patterns():
        if name not in ("zones", "map", "heat", *ON_THEIR_WAY):
            frames, places, _ = play({"pattern": name}, 100, ["desk"])
            far = max(abs(a - b) for frame in frames[20:] for (r, c), at in places.items() for a, b in zip(color(frame, keys.id, r * 23 + c), color(frame, scene.NET, near(at, 100))))
            if far > 1:
                apart[name] = far
    for mm in (200, 100, 50, 25):
        frames, places, _ = play(wave, mm, ["desk"])
        counts.append((len({near(at, mm) for at in places.values()}), len({color(frames[-1], keys.id, r * 23 + c) for r, c in places})))
    slow = {"pattern": "wave", "scale": 2000}
    (fine, places, _), (exact, _, _), (other, _, _) = play(slow, 10, ["desk"], ""), play(slow, 10, (), ""), play(slow, 10, ["room"], "")
    beside = max(abs(a - b) for one, two in zip(fine, exact) for a, b in zip(one[keys.id], two[keys.id]))
    row = Device("row", "Row", "strip", 2000, 10, 1, 2001, tuple(Led(0, i, ((float(i), 5.),)) for i in range(2001)))
    alone = native.Engine([row], {}, (-1000, -300, 1000, 300)).render({"tempo": 1., "layers": [slow]}, 5.)["row"]
    steep = max(abs(alone[i] - alone[i + 3 * 12]) for i in range(len(alone) - 3 * 12))
    put = regions.followed({**base, "mesh": {"desk": 10, "room": 500, "effects": ["desk"]}})
    off = max(math.dist(at, put(at)) for at in places.values())
    same_ = all(one[id] == two[id] for one, two in zip(exact, other) for id in (keys.id, pad.id))
    glow, places, _ = play({"pattern": "glow"}, 100, ["desk"])
    together = [r * 23 + c for (r, c), at in places.items() if near(at, 100) == near(places[H], 100)]
    lit = {color(glow[7], keys.id, i) for i in together}
    (there, _, nodes), (free, _, _) = play(wave, 50, ["room"], "room"), play(wave, 50, (), "room")
    points = [p for light in room.lifted({**base}, [lamp])[lamp.id] for p in light]
    x, y, z = regions.in_room(base, points[0][:3])
    node = min(range(len(nodes)), key=lambda i: math.dist(nodes[i][:3], (x, y, z)))
    lamps = all(max(abs(a - b) for a, b in zip(f[lamp.id], color(f, scene.NET, node))) <= 1 for f in there[20:]), any(a[lamp.id] != b[lamp.id] for a, b in zip(there, free))
    strip, d = scene.pieces(Device("t:strip", "Strip", "strip", 3600, 10, 1, 1, (Led(0, 0, tuple((25. + 50 * i, 5.) for i in range(72))),))), copy.deepcopy(base)
    d["desk"]["arrangements"]["My desk"]["devices"] = [{"id": strip.id, "on": True, **desk.around({"width": 1200, "depth": 600}, strip, 3600)}]
    d["mesh"] = {"desk": 100, "room": 500, "effects": ["desk"]}
    looks.add(d, "It", [wave])
    looks.show(d, "It")
    p = player.Player()
    p.listen = lambda wanted: None
    below = {strip.id: tuple(((x, y, -45., x, y),) for _, ((x, y),) in scene.on_desk(*desk.places(d["desk"], [strip])[strip.id]))}
    bent = {round(axis[0]) for (at,) in below[strip.id] for axis in (at[:1],)} >= {-605, 605} and all(abs(at[0]) < 606 and abs(at[1]) < 306 for (at,) in below[strip.id])
    really, room.lifted = room.lifted, lambda data, devices: dict(below)
    try:
        p.arrange(d, [keys, pad, strip], {}, net="desk")
        frames = [p.frames(100 + i / 15) for i in range(30)]
    finally:
        room.lifted = really
    under = max(abs(a - b) for f in frames for i, (at,) in enumerate(below[strip.id]) for a, b in zip(color(f, strip.id, i), color(f, scene.NET, near((min(max(at[0], -600), 600), min(max(at[1], -300), 300)), 100))))
    beyond = [regions.followed(d)(at)[:2] for at in ((1040., 260., -45., 1040., 260.), (1060., 260., -45., 1060., 260.), (640., 10.))]  # off the desk the net goes on
    junk = [regions.clean_mesh({"desk": 50, "room": 500, "effects": e}, []) for e in ("desk", ["sky"], [["desk"]], 5, None, {"desk": 1})]
    fits = all(shown <= held for held, shown in counts) and [shown for _, shown in counts] == sorted({shown for _, shown in counts})
    check("pixels", not apart and fits and off <= 7.08 and beside <= steep and same_ and len(together) > 5 and len(lit) == 1 and any(*lit) and lamps == (True, True) and under <= 1 and bent and beyond == [(1000., 300.), (1100., 300.), (600., 0.)]
          and all("effects" not in one for one in junk) and regions.followed(base) is None,
          f"key and node apart: {apart}; (nodes, colors) at 200, 100, 50, 25 mm: {counts}; at 10 mm {off:.2f} mm and {beside} of 255 beside the exact, which changes by {steep} over 12 mm; desk unchanged by the room's: {same_}; "
          f"{len(together)} keys of H's node show {lit}; a strip below the edge is {under} beside its nodes, off the desk {beyond}; the lamp shows its node, and something else without: {lamps}")


if __name__ == "__main__":
    pixels(), net(), many(), same(), notes(), travel(), water(), meant(), lasting(), separate(), in_room(), on_strip(), touched(), single(), two_keyboards()
    print("Player check:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    sys.exit(bool(failed))
