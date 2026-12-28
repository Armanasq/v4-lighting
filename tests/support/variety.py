"""How different two effects look, whatever their colors: a film of the whole desk, turned into numbers, and the distance between two of them.

    python3 tests/support/variety.py                   the known answers below, and what they say about THRESHOLD
    python3 tests/support/variety.py sheet FILE NAME   a picture of 8 moments of this ready-made profile on the desk

    distance(features(film(layers)), features(film(others)))      0 is the same; more than THRESHOLD is a different effect
    distance(features(shown), ...)                                a model that is no effect yet: `shown` as film() gives it, of values 0 to 1 at KEYS and STRIP

THE FILM. 64 s, 10 pictures a second, by the app's own player and engine on a made-up desk like the owner's: 1200 x 900 mm, a keyboard and a mouse on a
mousepad of one light, a laptop with 99 keys behind them, and a strip of 87 chips around the edge, of which its controller shows 13 pieces. For the first
30 s somebody types 4 letters a second, then nobody does. A song and a processor load that rises and falls are there for what follows them.

COLOR IS LEFT OUT before the film is made, by bare(): a palette becomes always the same grays, so another palette alone is distance 0. Only what a
palette does with light and dark stays: one color alone, a palette that has black in it, and one that multiplies, which is a mask.

THE NUMBERS. Five groups count the same, each number lies about between -1 and 1, and no scale was fitted to anything:
    space    how alike lights are that lie 20 to 430 mm apart, beside and behind each other, in what stays and in what moves
    time     which part of the change is slower than a round of 32, 16, ... .25 s, of single lights and of all together
    motion   whether what is here now is there a little later: sideways, back and forth, outward, and how long a place keeps its light.
             Without a sign, as left or right is only a slider
    shape    how much is dark and bright, how sudden changes are, how it develops over the minute, what a key press does and how far away
    roles    strip, mousepad and mouse against the keyboards: brightness, pace, whether they go together, and what runs along the strip

THE THRESHOLD was fixed on 28 December 2026, before any new profile was measured, see known().
"""
import functools
import math
import multiprocessing
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from v4.core import desk, layout, looks, scene, signals  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.engine import native, player, samples  # noqa: E402
from v4.window import light  # noqa: E402

SECONDS, FPS, TYPED, PIECES = 64, 10, 30, 13
THRESHOLD = 14.7  # by the rule in known(): between 13.6 (Northern Lights with another seed) and 15.8 (Spectrum against Sound on Water)

KEYBOARD, LAPTOP, PAD = scene.BLACKWIDOW_V4, scene.TITAN_KEYBOARD, scene.GOLIATHUS
MOUSE = Device("t:mouse", "Mouse", "mouse", 72, 125, 1, 1, (Led(0, 0, ((36, 100),)),))
CHIPS = Device("t:strip", "Strip", "strip", 4350, 10, 1, 87, tuple(Led(0, i, ((25. + 50 * i, 5.),)) for i in range(87)))
DEVICES = [KEYBOARD, LAPTOP, PAD, MOUSE, CHIPS]


@functools.lru_cache(maxsize=1)
def desk_data():
    data = looks.clean({"looks": [{"name": "Shown", "layers": [{"pattern": "map"}]}]})[0]
    now = data["desk"]["arrangements"][data["desk"]["current"]]
    now.update(width=1200, depth=900)
    now["devices"] = [{"id": KEYBOARD.id, "x": -140, "y": 230, "angle": 0, "on": True}, {"id": LAPTOP.id, "x": 0, "y": -150, "angle": 0, "on": True},
                      {"id": PAD.id, "x": 0, "y": 270, "angle": 0, "on": True}, {"id": MOUSE.id, "x": 290, "y": 260, "angle": 0, "on": True},
                      {"id": CHIPS.id, "on": True, **desk.along(now, CHIPS, CHIPS.width, "desk")}]
    data["desk"], problems = desk.clean(data["desk"])
    assert not problems, problems
    return data


@functools.lru_cache(maxsize=1)
def where():
    """{device id: [(x, y) of each light]} in mm from the middle of the desk."""
    placed = desk.places(desk_data()["desk"], DEVICES, everything=True)
    return {name: [tuple(np.mean(points, axis=0)) for _, points in scene.on_desk(*placed[name])] for name in placed}


KEYS = np.array(where()[KEYBOARD.id] + where()[LAPTOP.id])
STRIP = np.array(where()[CHIPS.id])


# The film

def grey(value):
    return round(value) * 0x10101


def bare(layers):
    """The same layers without color. See above."""
    known, found = native.patterns(), []
    strength = lambda color: max(color >> 16, color >> 8 & 255, color & 255)  # noqa: E731
    for layer in layers:
        pattern, layer = known[layer["pattern"]], dict(layer)
        colors = list(layer.get("colors") or pattern.colors)
        if layer.get("blend") == "multiply" or min(map(strength, colors)) <= 8:
            colors = [grey(strength(color)) for color in colors]
        elif len(set(colors)) == 1:
            colors = [0xFFFFFF]
        else:
            colors = list(map(grey, {"loop": (64, 160, 255, 160), "ramp": (32, 128, 255)}.get(pattern.palette, (85, 170, 255))))
        layer["colors"] = colors
        if "background" in pattern.parameters:
            ground = strength(int(layer.get("background", pattern.parameters["background"].default)))
            if "background" in layer or not found:
                layer["background"] = grey(128 if ground > 96 else 0)
        if "keys" in layer:
            layer["keys"] = {keys: 0xFFFFFF if strength(color) > 8 else 0 for keys, color in layer["keys"].items()}
        found.append(layer)
    return found


def song(now):
    """110 levels as inputs.Analyzer gives them, at 112 beats a minute: a drum, a bass line, a melody that rests now and then, and hi-hats."""
    beat, x = now * 112 / 60, np.arange(110) / 109
    note = lambda middle, wide, level: level * np.exp(-.5 * ((x - middle) / wide) ** 2)  # noqa: E731
    melody = .75 * (int(beat / 4) % 4 < 3) * math.exp(-.8 * (beat * 2 % 1))
    return np.clip(note(.08, .06, .95 * math.exp(-5 * (beat % 1))) + note(.22, .05, .5) + note(.35 + .3 * (.5 + .5 * math.sin(int(beat * 2) * 2.4)), .035, melody)
                   + note(.88, .1, .5 * math.exp(-6 * (beat * 2 % 1))) + .05, 0, 1)


def typing(seed=1, rate=4.):
    rng, now, found = random.Random(seed), 1., []
    letters = [cell for name, cell in layout.NAMES.items() if len(name) == 1 and name.isalpha()]
    while now < TYPED:
        found.append((now, rng.choice(letters)))
        now += rng.uniform(.5, 1.5) / rate
    return found


def layers_of(look):
    return look.get("layers") or [look]


def play(layers, seconds=SECONDS, fps=FPS, tempo=1., presses=None):
    """(time, {device id: colors, lights x 3 bytes}, whether flashing is being calmed) of each picture, as the service would draw it."""
    data = {**desk_data(), "looks": looks.clean({"looks": [{"name": "Shown", "tempo": tempo, "layers": layers}]})[0]["looks"]}
    show = player.Player()
    show.listen = lambda wanted: show.sources.update(sound=SimpleNamespace(bands=(), moment=lambda: light.test_music(now))) if "sound" in wanted else None  # never the user's own keys
    show.arrange(data, DEVICES, {})
    waiting, cells = list(typing() if presses is None else presses), {d.id: [led.row * d.columns + led.column for led in d.leds] for d in DEVICES}
    typed, start, readings, now = 0., 1000., {}, 0.
    for i in range(round(seconds * fps)):
        now = i / fps
        while waiting and waiting[0][0] <= now:
            typed, place = waiting.pop(0)
            show.press(place)
        if "sound" in show.sources:
            show.sources["sound"].bands = song(now)
        readings = i % FPS and readings or {name: signals.reading(name, low + (high - low) * (.5 - .45 * math.cos(2 * math.pi * now / 40))) for name, (_, _, low, high) in signals.COMPUTER.items()}
        frames = show.frames(start + now, now - typed, readings)
        yield now, {name: np.frombuffer(frames[name], np.uint8).reshape(-1, 3)[at] for name, at in cells.items()}, any(e.calming for e in show.engines.values())


def film(layers, seed=None, tempo=1.):
    """{"keys": pictures x lights at KEYS, "strip": the same at STRIP, "mat", "mouse": pictures x 1}, 0 to 1, without color."""
    if seed is not None:
        layers = [{**layer, "seed": seed} if "seed" in native.patterns()[layer["pattern"]].parameters else layer for layer in layers]
    found = [frames for _, frames, _ in play(bare(layers), tempo=tempo)]
    one = {name: np.array([frames[name][:, 0] for frames in found]) / 255. for name in found[0]}
    return {"keys": np.concatenate([one[KEYBOARD.id], one[LAPTOP.id]], axis=1), "strip": one[CHIPS.id], "mat": one[PAD.id], "mouse": one[MOUSE.id]}


# The numbers

FAINT = .02 ** 2  # a variance that nobody sees: whatever divides by one adds this, so that noise in the dark does not look like a pattern
MOST = 160        # pairs of lights for each distance


def _pairs(places, across, along):
    """Pairs (a, b) of lights with b as far to the right and to the front of a as these ranges say."""
    x, y = (places[None, :, n] - places[:, None, n] for n in (0, 1))
    found = np.argwhere((x >= across[0]) & (x <= across[1]) & (y >= along[0]) & (y <= along[1]) & (x ** 2 + y ** 2 > 100))
    return found[np.random.default_rng(1).permutation(len(found))[:MOST]].T


BESIDE = [_pairs(KEYS, (d - 12, d + 12), (-12, 12)) for d in (20, 57, 130, 250, 420)]
BEHIND = [_pairs(KEYS, (-15, 15), (d - 10, d + 10)) for d in (20, 57, 95, 380)]
NEAR = _pairs(KEYS, (-70, 70), (-70, 70))
OUTWARD = NEAR[:, np.abs(np.diff(np.hypot(*np.moveaxis(KEYS[NEAR] - np.array([0, 40]), -1, 0)), axis=0)[0]) > 35]
OUTWARD = np.array([(a, b) if math.dist(KEYS[a], (0, 40)) < math.dist(KEYS[b], (0, 40)) else (b, a) for a, b in OUTWARD.T]).T
LAGS = 1, 3, 7, 13  # pictures
ROUNDS = 32, 16, 8, 4, 2, 1, .5, .25  # seconds


def _slow(moving):
    """The part of the variance of these signals, pictures x lights, that is slower than each of ROUNDS. Each border is two octaves wide, so that a
    pure tone does not jump from one side to the other."""
    power = (np.abs(np.fft.rfft(moving * np.hanning(len(moving))[:, None], axis=0)) ** 2).sum(axis=1)[1:]
    rate = np.arange(1, len(power) + 1) * FPS / len(moving)
    return np.array([(power * np.clip(.5 - np.log2(rate * r) / 2, 0, 1)).sum() for r in ROUNDS]) / (power.sum() + FAINT * len(moving) ** 2 / 100)


def _lagged(moving, pairs, lag, all_):
    a, b = moving[:, pairs[0]], moving[:, pairs[1]]
    return ((a[:-lag] * b[lag:]).mean() - (b[:-lag] * a[lag:]).mean()) / all_


def _alike(a, b):
    a, b = a - a.mean(), b - b.mean()
    return (a * b).mean() / math.sqrt((a.var() + FAINT / 4) * (b.var() + FAINT / 4))


def features(shown):
    """{group: numbers} of a film. See above."""
    keys = shown["keys"]
    strip = np.stack([part.mean(axis=1) for part in np.array_split(shown["strip"], PIECES, axis=1)], axis=1)
    still, middle, top = keys.mean(axis=0), keys.mean(axis=1), max(.05, np.quantile(keys, .998))
    moving, flat = keys - still, still - still.mean()
    all_, own = keys.var() + FAINT, moving.var() + FAINT
    space = [part for pairs in BESIDE + BEHIND for part in ((flat[pairs[0]] * flat[pairs[1]]).mean() / all_, (moving[:, pairs[0]] * moving[:, pairs[1]]).mean() / all_)]
    together = (middle - middle.mean())[:, None]
    time = [*_slow(moving), *(_slow(together) * math.sqrt(together.var() / own)), math.sqrt(together.var() / own)]
    motion = [*(min(1, abs(_lagged(moving, pairs, lag, own))) for pairs in (BESIDE[1], np.hstack(BEHIND[:2]), OUTWARD) for lag in LAGS),
              *((moving[:-lag] * moving[lag:]).mean() / own for lag in LAGS)]

    steps = np.abs(np.diff(keys, axis=0)) / top
    pace = steps.mean(axis=1)
    windows = [part.mean() for part in np.array_split(pace, 8)]
    levels = [part.mean() / top for part in np.array_split(middle, 8)]
    typed = np.array_split(pace, [TYPED * FPS])
    presses = [(round(at * FPS), KEYS[i]) for at, cell in typing() for i in [_CELLS[cell]]]
    away = np.array([np.hypot(*(KEYS - place).T) for _, place in presses])
    answer = []
    for lag in (2, 6):  # .2 and .6 s later, against the moment before
        change = np.array([np.abs(keys[at + lag] - keys[at - 1]) for at, _ in presses]) / top
        usual = np.abs(keys[TYPED * FPS + lag + 20:] - keys[TYPED * FPS + 20:-lag]).mean() / top
        answer += [change[(away >= low) & (away < high)].mean() - usual for low, high in ((0, 12), (40, 80), (120, 200), (300, 900))]
    shape = [*(np.quantile(keys, (.05, .25, .5, .75, .95)) / top), keys.std(axis=1).mean() / top * 2, moving.var() / all_,
             min(1, 8 * pace.mean()), min(1, 2 * np.quantile(steps, .99)), np.sort(pace)[-len(pace) // 20:].sum() / (pace.sum() + 1e-3),
             np.std(windows) / (np.mean(windows) + 1e-3) / 2, min(1, 3 * np.std(levels)),
             (typed[0].mean() - typed[1].mean()) / (typed[0].mean() + typed[1].mean() + 1e-3), *np.multiply(answer, 2)]

    roles = []
    for part in (strip, shown["mat"], shown["mouse"]):
        mean = part.mean(axis=1)
        roles += [part.mean() - keys.mean(), 2 * mean.std() - 2 * middle.std(), _alike(mean, middle), *_slow(part - part.mean(axis=0))[[1, 3, 5]]]
    shift = strip - strip.mean(axis=0)
    spread, around = strip.var() + FAINT, shift.var() + FAINT
    roles += [2 * strip.std(axis=1).mean(), *(((strip - strip.mean()) * np.roll(strip - strip.mean(), n, axis=1)).mean() / spread for n in (1, 3, 6)),
              *(abs((shift[:-lag] * np.roll(shift, -1, axis=1)[lag:]).mean() - (np.roll(shift, -1, axis=1)[:-lag] * shift[lag:]).mean()) / around for lag in (3, 13))]
    return {"space": np.array(space), "time": np.array(time), "motion": np.array(motion), "shape": np.array(shape), "roles": np.array(roles)}


_CELLS = {(led.row, led.column): i for i, led in enumerate(KEYBOARD.leds)}


def parts(a, b):
    """{group: how far apart, 0 to about 100}"""
    return {name: 100 * math.sqrt(((a[name] - b[name]) ** 2).mean()) for name in a}


def distance(a, b):
    return math.sqrt(np.mean(np.square(list(parts(a, b).values()))))


def of(layers, **more):
    return features(film(layers, **more))


# The known answers

SEEDS = "fire", "stars", "rain", "drift", "lightning", "borealis", "fireflies", "comets", "pond", "traffic", "matrix", "lava"
PACES = "wave", "spiral", "plasma", "scanner", "snake", "helix", "breathe", "radar", "ocean", "fire", "rain", "water"
DIFFERENT = (("wave", "water"), ("fire", "stars"), ("rain", "radar"), ("lightning", "breathe"), ("scanner", "plasma"), ("snake", "borealis"),
             ("checker", "gradient"), ("matrix", "ocean"), ("heat", "shockwave"), ("comets", "drift"), ("lava", "steps"), ("music", "splash"))


def _measured(job):
    layers, more = job
    return of(layers, **more)


def many(jobs, processes=2):
    """features() of [(layers, {what else of() takes})], in two processes."""
    with multiprocessing.get_context("spawn").Pool(processes) as pool:
        return pool.map(_measured, jobs, chunksize=1)


def known():
    """One effect with another seed, or half as fast again, must be nearer than effects that everybody calls different. THRESHOLD is halfway between
    the farthest of the first and the nearest of the second. This rule and the lists stood before the first number was seen."""
    names = sorted({*SEEDS, *PACES, *(name for pair in DIFFERENT for name in pair)})
    jobs = [([{"pattern": name}], {}) for name in names] + [([{"pattern": name}], {"seed": 7}) for name in SEEDS] + [([{"pattern": name}], {"tempo": 1.5}) for name in PACES]
    found = many([*jobs, ([{"pattern": "wave", "colors": samples.PALETTES["Ocean"]}], {})])
    usual = dict(zip(names, found))
    same = sorted([(distance(usual[name], other), f"{name}, seed") for name, other in zip(SEEDS, found[len(names):])]
                  + [(distance(usual[name], other), f"{name}, faster") for name, other in zip(PACES, found[len(names) + len(SEEDS):])], reverse=True)
    apart = sorted((distance(usual[a], usual[b]), f"{a} / {b}") for a, b in DIFFERENT)
    return distance(usual["wave"], found[-1]), same, apart


# Pictures to look at

def sheet(path, layers, title="", moments=(2, 9, 17, 26, 34, 42, 51, 59), fps=30):
    """The desk at 8 moments in its real colors, the strip in as many pieces as its controller shows. Typing until second 30."""
    from PIL import Image, ImageDraw, ImageFilter
    from v4.devices.network import banlanx
    scale, wide, high = .4, 1290, 990
    w, h = round(wide * scale), round(high * scale)
    image, left = Image.new("RGB", (4 * w, 2 * h + 18), (30, 30, 33)), list(moments)
    at = lambda x, y: ((x + wide / 2) * scale, (y + high / 2) * scale)  # noqa: E731
    keys = {(r, c): size for _, r, c, _, size, *_ in layout.KEYS}
    for now, frames, _ in play(layers, moments[-1] + 1, fps):
        if not left or now < left[0]:
            continue
        number = len(moments) - len(left)
        left.pop(0)
        one, light = Image.new("RGB", (w, h), (24, 24, 27)), Image.new("RGB", (w, h))
        glow = ImageDraw.Draw(light)
        chips = banlanx.fitted([tuple(map(int, c)) for c in frames[CHIPS.id]], PIECES)
        for (x, y), color in zip(STRIP, chips):
            glow.ellipse([*at(x - 45, y - 45), *at(x + 45, y + 45)], fill=color)
        mat = tuple(map(int, frames[PAD.id][0]))
        glow.rectangle([*at(-470, 113), *at(470, 427)], outline=mat, width=10)
        one = Image.fromarray(
            np.clip(np.asarray(one).astype(int) + (np.asarray(light.filter(ImageFilter.GaussianBlur(10))) * .8).astype(int), 0, 255).astype(np.uint8))
        canvas = ImageDraw.Draw(one)
        for (x, y), color in zip(STRIP, chips):
            canvas.ellipse([*at(x - 24, y - 8), *at(x + 24, y + 8)] if abs(y) > 440 else [*at(x - 8, y - 24), *at(x + 8, y + 24)], fill=color)
        canvas.rectangle([*at(-460, 123), *at(460, 417)], fill=(18, 18, 20), outline=mat, width=3)
        for body, (x, y) in ((KEYBOARD, (-140, 230)), (LAPTOP, (0, -150))):
            canvas.rectangle([*at(x - body.width / 2, y - body.height / 2), *at(x + body.width / 2, y + body.height / 2)], fill=(10, 10, 11))
            for led, (kx, ky), color in zip(body.leds, where()[body.id], frames[body.id]):
                half = 9.5 * keys.get((led.row, led.column), .6) - 1 if body is KEYBOARD and led.row < 6 else 2.5 if body is KEYBOARD else 7.5
                canvas.rectangle([*at(kx - half, ky - 8), *at(kx + half, ky + 8)], fill=tuple(map(int, color)))
        canvas.ellipse([*at(262, 200), *at(318, 320)], fill=(10, 10, 11))
        canvas.ellipse([*at(274, 270), *at(306, 306)], fill=tuple(map(int, frames[MOUSE.id][0])))
        image.paste(one, (number % 4 * w, 18 + number // 4 * h))
        ImageDraw.Draw(image).text((number % 4 * w + 6, 20 + number // 4 * h), f"{now:.0f} s", fill=(230, 230, 230))
    ImageDraw.Draw(image).text((6, 3), title, fill=(255, 255, 255))
    image.save(path)


if __name__ == "__main__":
    if sys.argv[1:2] == ["sheet"]:
        sample = next(s for s in samples.SAMPLES if s["name"] == sys.argv[3])
        sheet(sys.argv[2], layers_of(sample["look"]), sample["name"])
    else:
        recolored, same, apart = known()
        print(f"another palette {recolored:.1f}")
        print("the same effect:", ", ".join(f"{name} {far:.1f}" for far, name in same))
        print("different ones: ", ", ".join(f"{name} {far:.1f}" for far, name in apart))
        middle = (same[0][0] + apart[0][0]) / 2
        print(f"halfway between the farthest of the first and the nearest of the second: {middle:.1f}. THRESHOLD is {THRESHOLD:g}")
        sys.exit(not (recolored == 0 and same[0][0] < THRESHOLD < apart[0][0]))
