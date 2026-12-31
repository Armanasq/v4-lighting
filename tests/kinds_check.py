#!/usr/bin/env python3
"""The kinds of ambient light (v4/engine/kinds.py), measured on the made-up desk of v4/window/kinds.py: a 27 inch monitor with 32 lights behind it, 46 round the desk,
a keyboard and a lamp in the room. No window, no sound card, no real screen. About half a minute.

    python3 tests/kinds_check.py          V4_SHOTS=/some/folder also saves all kinds side by side

What each is for and how it must behave. Light is the strongest color part of what is sent, as linear light, 1 for all it can give. "falls" is how long a cut from white to
black takes until a tenth of the light is left, "sat" how strong the color of sRGB (200, 80, 80) comes out, 1 - least / most part. Shares count as sent, 1 for as bright as
behind the monitor. All worked out by hand from what is written in kinds.py and in sources, see below, before the first run;
what was wrong in that is said at the end:

  kind               light from  for                              white  black  falls s  sat   desk  keys  room   and unlike the one next to it
  Cinema             nothing     films as they were graded        .10    .10    never    0     0     0     0      does not follow the film
  Movie              screen      films and series                 .69    0      .12      .86   .53   0     .41    a cut is soft but not late, the keyboard is dark
  Game               screen      most games                       1      0      .05      .93   1     .8    1      at once, stronger colors, all lights
  Competitive        screen      shooters                         .26    0      1.49     .62   0     map   0      dim and slow: a flash does not reach the wall
  Sport              screen      football, racing                 1      .036   .20      .83   .9    .4    .7     steady when the camera pans, never black
  Office             the hour    working by day                   .55    .55    never    .38   .6    .5    1      follows the clock, nothing else
  Ambient Focus      the clock   50 minutes of work              see focus_check.py                               one day over the desk, bright from morning to evening; then the moon and the stars
  Coding at Night    nothing     working in the dark              .08    .08    never    .97   0     .75   0      little and warm, the keys can be read
  Reading            nothing     paper on the desk                1      1      never    .85   1     .35   1      much and warm, everywhere
  Music and Picture  both        music videos, concerts           .12    .01    -        .92   1     1     1      the screen's colors, moved by the bass
  Spatial Music      sound       listening                        see spatial_check.py                            each sound where it is heard. Without music it stands still, dim
  Party              sound       parties                          moves  moves  never    -     1     1     1      strong colors that nothing on the screen changes
  Relax              nothing     doing nothing                    -      as it  never    -     .88   .44   .88    colors that wander in a minute
  Video Call         nothing     being seen                       1      1      never    -     0     .25   1      only from in front, neutral, the desk dark

By hand:
  light   89 / 255 as sent is .0999 of the light (sRGB), a tenth of white as ITU-R BT.2035 has it behind the monitor of a film's maker; 217 / 255 is .694; 140 / 255 is .262
  falls   the light goes to its aim by 1 / e in `ease` x ease / 1.2 seconds, counted in its square root. A tenth of the light is .316 of the root: ln(1 / .316) = 1.151 times that, so
          .35 s (.102) and 1.2 give .12 and 1.38. Sport, .36 (.108), stops at its glow, .19 of the root: ln(.81 / .126) x .108 = .20 s. Music and Picture stops so near to a tenth that it says nothing
  sat     (200, 80, 80) is (.578, .080, .080) of light, of which the gray is .186. Times 1.3 away from that gray it is (.695, .048, .048), so 1 - .069 = .93; times .5 .65; .9 .83; 1.4 .95. Of the whites as published: ffe4ce 1 - .62, ff932c 1 - .025, ffb46b 1 - .15
  layers  a place that gets .55 of the light gets it as sent, and sRGB is not a pure power: a tenth of the light then is .084 and not .1 of what the screen's layer gives, so
          1.38 becomes 1.49 and .12 stays .12, and .65 of color becomes .62, .95 becomes .92 (under .376 of the light)
  black   glow .6 of ambient.GLOW, .06, is .036
Pass criteria:
  table   every number above within .03, "falls" within .06 s, shares within .03
  steady  a page of text that stands still: after 6 s every kind but Party, Relax and Ambient Focus, which move by themselves, sends the same bytes, so the service rests
  grain   a dark film with grain, (30, 30, 30) and noise of 12 for each pixel, another one 24 times a second: no light of any kind changes by more than .02 (OKLab, about what
          one can just see) from one picture to the next
  flash   a white flash of .1 s on black: by hand (1 - e^(-.1 / 1.2))^2 = .64 % of the light of its white with Competitive and (1 - e^(-.1 / .102))^2 = 39 % with Movie, with the layers above 1.2 % and
          39 %, within a quarter of that; and all of it with Game
  pan     stripes 75 mm wide that pass at a picture's width a second: the lights behind move with Sport at most a third as much as with Game
  sound   music on a black screen: Music and Picture and Party move, by at least .1 of lightness, and every other kind sends what it sends in silence
  strobe  white and black 5 times a second, and music: at most 3 flashes a second with any kind, by the reading of WCAG 2.3.1 in tests/native/engine_check.py
  clock   Office: at noon 5000 K and .55 of the light, at 22 h 2200 K and .07 (published for 2200 K: ff932c, for 5000 K: ffe4ce, which hold to 6 of 255), and no step of five
          minutes is larger than .02
  apart   any two kinds differ by at least .1, five times what one can just see, for a fifth of a second in one of these scenes, at one of the four places
  places  which lights are behind, round the desk, in the room, keyboard: counted. Without a strip behind the monitor the one round the desk takes its part, and without any strip
          the keyboard does, so that no kind leaves everything dark. A group of the user's own called "behind" stays theirs. A profile in a file keeps its places
  all     a desk as somebody has it: a strip of 87 lights, on the upright edge at the back and below the other sides, and one of 112 behind a 27 inch monitor, 70 mm from the wall,
          which was given its own profile before. Each kind lights both strips and the keyboard with the very bytes that they get when nothing is on its own, the 112 count as
          behind and the 87 as round the desk, and with the next profile the strip shows its own again
  before  what showed before the first of these kinds is kept, over two kinds, a rename and a restart, is not tidied away, and is gone once another profile was chosen
  copied  a kind that was changed: the ready-made one is the same as before, and one can be reset
  dials   the sliders of ambient light (v4/core/dials.py). Movie with brightness, speed and the monitor at 1: a dark red picture, (60, 20, 20), is (.0452, .0070, .0070) of light, the
          root of .0452 is .213, which 1 - (1 - .213)^2 makes .381, .145 of light, within .02, and .155 as much green as red, within .03. Gray of 16, 51, 128 and 255 comes out as 38, 92,
          191 and 255, within 3: what is darker stays darker, and a dark scene stays lit (16 is .0052 of light, the root of it .072, which becomes .139, .0193 of light). At a Speed of .59 a cut has nine tenths of its way behind it after at most .1 s. A black picture stays black. A cut to
          black is over after two pictures at 60 a second. There are at most 3 flashes a second, grain makes no step over .02, and a page that stands still lets the service
          rest. At brightness 0 nothing is lit. Cinema at 1 gives all its white, and at .35 again what it gave before (89 / 255), within 1 of 255. A slider that is set to what it
          shows changes no kind's light by more than 1 of 255, and each shows what it was set to, within .01
What was wrong in these criteria, found at the first run: falls, sat and flash had been worked out without "layers" and without the glow (Competitive 1.38 s, .65 and at most 1 %,
Sport .17 s, Music and Picture .95), three whites had a "sat" from memory, and "steady" had Music and Picture among those that move, which rests in silence. "sound" was right and failed: that kind moved
by .06 of lightness only, until its rings got a darker rest and a brighter middle.
Changed on 31 December 2026, after its user found the light late and not true to the picture: until then `ease` counted in full (Movie .41 s, Sport .28 s, a flash 6.5 % with Movie), and "dials" asked that
at full brightness a dark red of 60 gives all that a light can, by which 51 and 255 looked the same. Later that day 16 came to the grays: it was put out as too dark for an LED before it was made brighter, and with it half of a dark film.
"""
import copy
import importlib.util
import json
import multiprocessing
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from v4.core import desk, dials, looks, pictures, regions, scene, signals  # noqa: E402
from v4.core.palettes import white  # noqa: E402
from v4.engine import kinds, samples  # noqa: E402
from v4.engine.player import Player  # noqa: E402
from v4.system import screen  # noqa: E402
from v4.window import kinds as stage  # noqa: E402
from v4.window import light  # noqa: E402

N = None  # not measured
TABLE = {  # white, black, falls, sat, desk, keys, room
    "Cinema": (.10, .10, N, 0, 0, 0, 0), "Movie": (.694, 0, .12, .861, .53, 0, .41), "Game": (1, 0, 0, .931, 1, .8, 1), "Competitive": (.262, 0, 1.49, .622, 0, N, 0),
    "Sport": (1, .036, .20, .832, .9, .4, .7), "Office": (.55, .55, N, .38, .6, .5, 1), "Ambient Focus": (N, N, N, N, N, N, N), "Coding at Night": (.08, .08, N, .975, 0, .75, 0), "Reading": (1, 1, N, .853, 1, .35, 1),
    "Music and Picture": (.117, .010, N, .918, 1, 1, 1), "Spatial Music": (N, N, N, N, N, N, N), "Party": (N, N, N, N, N, N, N), "Relax": (N, N, N, N, N, N, N), "Video Call": (1, 1, N, N, 0, .25, 1)}
MOVING, HEARS = {"Party", "Relax", "Ambient Focus"}, {"Music and Picture", "Spatial Music", "Party"}
FPS, MONITOR = 30, screen.Monitor(0, 0, 1920, 1080, 597, 336)
COLUMNS, ROWS = MONITOR.grid
X, Y = np.meshgrid((np.arange(COLUMNS) + .5) / COLUMNS, (np.arange(ROWS) + .5) / ROWS)


def picture(color):
    return np.broadcast_to(np.asarray(color, float), (ROWS, COLUMNS, 3))


def grain(t):
    dice = np.random.default_rng(int(t * 24))
    return np.clip(30 + 12 * dice.standard_normal((ROWS, COLUMNS, 1)), 0, 255) * (1, 1, 1)


def page(t):
    return np.where(((Y * 40 % 1 < .5) & (X * 90 % 1 < .7) & (X > .15) & (X < .8))[..., None], (40, 40, 40), (250, 250, 250))


# {name: (seconds, pictures in a second, what is on the screen, whether music plays)}
SCENES = {
    "white": (5, FPS, lambda t: picture((255, 255, 255)), False), "cut": (8, 60, lambda t: picture((255, 255, 255) if t < 4 else (0, 0, 0)), False),
    "red": (5, FPS, lambda t: picture((200, 80, 80)), False), "dark red": (5, FPS, lambda t: picture((60, 20, 20)), False), "16": (2, FPS, lambda t: picture((16,) * 3), False), "51": (2, FPS, lambda t: picture((51,) * 3), False), "128": (2, FPS, lambda t: picture((128,) * 3), False), "fade": (8, FPS, lambda t: picture([255 * max(0, 1 - t / 6)] * 3), False),
    "grain": (6, 60, grain, False), "page": (8, FPS, page, False), "flash": (5, 60, lambda t: picture((255, 255, 255) if 4 <= t < 4.099 else (0, 0, 0)), False),
    "pan": (6, FPS, lambda t: np.where((((X + t) * 597 / 75).astype(int) % 2)[..., None], (230, 200, 40), (20, 60, 200)), False),
    "sound": (8, FPS, lambda t: picture((0, 0, 0)), True), "strobe": (6, 60, lambda t: picture((255, 255, 255) if int(t * 10) % 2 else (0, 0, 0)), True)}
bad = []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


def shown(colors):
    count, last, seen = 0, None, None
    while True:
        raw = np.zeros((ROWS, COLUMNS, 4), np.uint8)
        raw[..., :3] = colors[..., ::-1]
        if (now := raw.tobytes()) != last:
            count, last = count + 1, now
            seen = screen.Seen((MONITOR,), (now,), 0., count)
        colors = yield seen


def play(job):
    """[(pictures, 3) of the mean light, by place, as linear light], [(pictures, lights, 3) as sent of the strip behind and of all lights]"""
    layers, name, hour = job
    seconds, fps, draw, loud = SCENES[name]
    desk, film, reel = stage.Small(layers), [], None
    for n in range(int(seconds * fps)):
        t = n / fps
        seen = next(reel := shown(draw(t))) if reel is None else reel.send(draw(t))
        found = desk.lights(1000 + t, seen, light.test_music(t) if loud else None, hour)
        film.append(np.concatenate([found[stage.BACK.id], found[stage.ROUND.id], found[stage.KEYS.id], found[stage.LAMP.id]]))
    return np.round(np.array(film) * 255).astype(np.uint8)


PLACES = {"behind": np.s_[:32], "desk": np.s_[32:78], "keys": np.s_[78:-1], "room": np.s_[-1:]}


def linear(film):
    return pictures.linear(film / 255.)


def lab(film):
    """The mean light of each place: (pictures, places, 3)."""
    return pictures.oklab(np.stack([linear(film[:, part]).mean(axis=1) for part in PLACES.values()], axis=1))


def flashes(film):
    spec = importlib.util.spec_from_file_location("engine_check", ROOT / "tests/native/engine_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return max(max(module.flashes(film[:, part], 60)) for part in (PLACES["behind"], PLACES["desk"], PLACES["keys"]))


def measured(films):
    """{what: number} as in TABLE."""
    white_, cut = films["white"][-1], linear(films["cut"][:, PLACES["behind"]]).max(axis=2).mean(axis=1)
    most = lambda part: linear(white_[PLACES[part]]).max(axis=1).mean()  # noqa: E731
    sent = {part: white_[PLACES[part]].max(axis=1).mean() for part in PLACES}
    red = linear(films["red"][-1][PLACES["behind"]]).mean(axis=0)
    left = np.flatnonzero(cut[240:] <= .1 * cut[239])
    return {"white": most("behind"), "black": cut[-1], "falls": left[0] / 60 if len(left) else None, "sat": 1 - red.min() / red.max(),
            **{part: sent[part] / sent["behind"] for part in ("desk", "keys", "room")}}


def behave(films):
    wrong = []
    print(f"      {'':18}" + "".join(f"{key:>8}" for key in ("white", "black", "falls", "sat", "desk", "keys", "room")))
    for name, wanted in TABLE.items():
        found = measured(films[name])
        print(f"      {name:18}" + "".join("   never" if value is None else f"{value:8.3f}" for value in found.values()))
        wrong += [f"{name}: {key} {value} instead of {want}" for (key, value), want in zip(found.items(), wanted)
                  if want is not N and (value is None or abs(value - want) > (.06 if key == "falls" else .03))]
        wrong += [f"{name} goes out"] if name in ("Cinema", "Office", "Coding at Night", "Reading", "Party", "Relax", "Video Call") and found["falls"] is not None else []
    check("table", not wrong, "; ".join(wrong))
    still = {name: bool((film["page"][6 * FPS:] == film["page"][-1]).all()) for name, film in films.items()}
    check("steady", {name for name, one in still.items() if not one} == MOVING, f"move: {[name for name, one in still.items() if not one]}")
    steps = {name: np.linalg.norm(np.diff(pictures.oklab(linear(film["grain"][120:])), axis=0), axis=2).max() for name, film in films.items() if name not in MOVING}
    check("grain", max(steps.values()) <= .02, f"largest step {max(steps.values()):.4f} with {max(steps, key=steps.get)}")
    behind = lambda name, scene_: linear(films[name][scene_][:, PLACES["behind"]]).max(axis=2).mean(axis=1)  # noqa: E731
    reach = {name: behind(name, "flash")[240:].max() / behind(name, "white")[-1] for name in ("Competitive", "Movie", "Game")}
    check("flash", abs(reach["Competitive"] - .012) <= .003 and abs(reach["Movie"] - .39) <= .1 and reach["Game"] > .95, " ".join(f"{name} {100 * value:.1f} %" for name, value in reach.items()))
    pan = {name: pictures.oklab(linear(films[name]["pan"][60:, PLACES["behind"]])).std(axis=0).mean() for name in ("Movie", "Game", "Competitive", "Sport")}
    check("pan", pan["Sport"] <= pan["Game"] / 3, " ".join(f"{name} {value:.3f}" for name, value in pan.items()))
    moves = {name: np.ptp(lab(films[name]["sound"][60:])[..., 0], axis=0).max() for name in films if name not in MOVING - HEARS}
    check("sound", all(value >= .1 if name in HEARS else value == 0 for name, value in moves.items()), " ".join(f"{name} {value:.2f}" for name, value in moves.items() if value))
    quick = {name: flashes(film["strobe"]) for name, film in films.items()}
    check("strobe", max(quick.values()) <= 3, f"at most {max(quick.values())} in a second, {quick}")
    far = sorted((max(np.sort(np.linalg.norm(lab(films[a][s]) - lab(films[b][s]), axis=2), axis=0)[-SCENES[s][1] // 5].max() for s in films[a]), a, b)
                 for i, a in enumerate(films) for b in list(films)[:i])
    check("apart", far[0][0] >= .1, "nearest: " + ", ".join(f"{a} and {b} {d:.2f}" for d, a, b in far[:4]))


def clock():
    def at(hour):
        return stage.Small(kinds.office()).lights(1000., light.test_screen(0), None, hour)[stage.BACK.id][0]
    noon, late = (linear(255 * at(hour)) for hour in (12, 22))
    parts = [[(white(kelvin) >> n & 255) - published for n, published in zip((16, 8, 0), found)] for kelvin, found in ((2200, (255, 147, 44)), (5000, (255, 228, 206)))]
    warm = [linear(np.array([white(kelvin) >> n & 255 for n in (16, 8, 0)])) for kelvin in (5000, 2200)]
    like = [np.abs(found / found.max() - want).max() for found, want in zip((noon, late), warm)]
    day = np.array([at(n / 12) for n in range(289)])
    step = np.linalg.norm(np.diff(pictures.oklab(linear(255 * day)), axis=0), axis=1).max()
    check("clock", abs(noon.max() - .55) < .01 and abs(late.max() - .07) < .005 and max(like) < .03 and max(abs(v) for one in parts for v in one) <= 6 and step <= .02,
          f"noon {noon.max():.3f}, 22 h {late.max():.3f}, colors off by {max(like):.3f}, from the published {parts}, largest step {step:.4f}")


def places():
    data, found, _, where = stage.stage()
    count = lambda found: {name: {part["device"]: len(part["cells"]) for part in found.get(("place", name), [])} for name in regions.PLACES}  # noqa: E731
    back, round_, keys, lamp = stage.BACK.id, stage.ROUND.id, stage.KEYS.id, stage.LAMP.id
    all_ = count(found) == {"behind": {back: 32}, "desk": {round_: 46}, "gear": {keys: 132}, "room": {lamp: 1}, "facing": {back: 32, lamp: 1}}
    without = lambda *gone: count(regions.lights(data, {name: some for name, some in where.items() if name not in gone}, {back, round_}))  # noqa: E731
    one, none = without(back), without(back, round_, lamp)
    fall = one["behind"] == {round_: 46} == {key: value for key, value in one["facing"].items() if key != lamp} and not one["desk"] and none["behind"] == {keys: 132} and not none["gear"]
    layer = {"pattern": "sync", "lights": [{"group": "behind"}]}
    mine, _ = looks.clean({"looks": [{"name": "x", "layers": [layer]}], "groups": {"behind": [{"device": keys}]}})
    own = looks.drawable(mine, mine["looks"][0], found=found)["layers"][0]["lights"] == [{"device": keys}]
    theirs, _ = looks.clean({"looks": [{"name": "x", "layers": [layer]}]})
    filed = looks.exported(theirs, ["x"])["looks"][0]["layers"][0]["lights"] == [{"group": "behind"}]
    check("places", all_ and fall and own and filed, f"{all_} {fall} {own} {filed}")


def all_lights():
    def strip(id, count, length):
        return scene.Device(id, "Strip", "strip", length, 10., 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))
    round_, back, keys = strip("t:desk", 87, 4350.), strip("t:screen", 112, 1867.), scene.BLACKWIDOW_V4
    first = {"id": round_.id, "x": 0, "y": 0, "angle": 0, "on": True, "length": 4350}
    now = {"width": 1600, "depth": 800, "devices": [{"id": keys.id, "x": 0, "y": 200}]}
    desk.lay(now, round_, first, {"edge": "under", "clockwise": True, "start": ["back left", 0]})
    desk.set_faces(now, round_, first, ["back"])
    second = {"id": back.id, "x": 0, "y": 0, "angle": 0, "on": True}
    desk.take_way(second, desk.behind_screen(now, back, size=[600, 330], inset=0, wall=70, wall_color=0xFFFFFF))
    now["devices"] += [first, second]
    given = {"looks": [{"name": "Plain", "layers": [{"pattern": "sync", "colors": [0x0000FF]}]}], "desk": {"current": "D", "arrangements": {"D": now}}}
    reel, wrong, count = shown(SCENES["pan"][2](0)), [], {}
    seen = next(reel)

    def film(data):
        player = Player()
        player.arrange(data, [keys, round_, back], {})
        for n in range(90):
            frames = player.frames(100 + n / 30, readings={"hour": signals.reading("hour", 12.)}, screen=lambda: seen)
        count.update({name: {part["device"]: len(part["cells"]) for part in player.regions.get(("place", name), [])} for name in ("behind", "desk", "gear")})
        return {id: bytes(frames[id]) for id in (keys.id, round_.id, back.id)}
    for name, *_ in kinds.KINDS:
        sample, got = next(s for s in samples.SAMPLES if s["name"] == name), []
        for alone in (False, True):
            data, problems = looks.clean(copy.deepcopy(given))
            if alone:
                looks.set_device(data, back.id, mode="own", look=looks.for_devices(data, "Plain", "strip"))
            before_ = copy.deepcopy(data["devices"])
            looks.find(data, looks.add(data, name, sample["look"]["layers"], sample["category"]))["whole_desk"] = sample.get("whole_desk")
            looks.show(data, name)
            got.append(film(data))
        looks.show(data, "Plain")
        own = looks.shown(data, [back.id])[back.id][0]["name"]
        wrong += [name] * (problems != [] or got[0] != got[1] or not any(got[1][back.id]) or own != "Plain (strip)" or data["devices"] != before_)
    places_ = count == {"behind": {back.id: 112}, "desk": {round_.id: 87}, "gear": {keys.id: 132}}
    check("all", not wrong and places_, f"{len(kinds.KINDS)} kinds reach the strip that was on its own; not: {wrong}; {count}")


def before():
    data, _ = looks.clean({"looks": [{"name": "Night", "layers": [], "tried": True}, {"name": "Day", "layers": []},
                                     *({"name": name, "category": looks.AMBIENT, "layers": []} for name in ("Movie", "Game"))]})
    looks.show(data, "Night"), looks.show(data, "Movie"), looks.show(data, "Game")
    kept = data["showing"].get("before") == "Night"
    looks.tidy(data, "Night"), looks.rename(data, "Night", "Late")
    data, problems = looks.clean(json.loads(json.dumps(data)))
    kept = kept and data["showing"].get("before") == "Late" and looks.find(data, "Late") and not problems
    looks.show(data, "Late")
    gone = "before" not in data["showing"]
    odd = looks.clean({**data, "showing": {"look": "Day", "before": 7}})
    check("before", kept and gone and odd[1] == ["showing.before"] and "before" not in odd[0]["showing"], f"{bool(kept)} {gone} {odd[1]}")
    sample = next(s for s in samples.SAMPLES if s["name"] == "Movie")
    fresh = copy.deepcopy(sample)
    first, _ = looks.clean({"looks": [{"name": "x", "layers": []}]})
    name = looks.add(first, "Movie", sample["look"]["layers"], sample["category"])
    second = copy.deepcopy(first)
    looks.find(second, name)["layers"][0]["vivid"] = 2
    looks.keep_defaults(first, second)
    changed = looks.changed(looks.find(second, name))
    looks.reset(second, name)
    check("copied", sample == fresh and changed and looks.find(second, name)["layers"] == looks.find(first, name)["layers"], "the ready-made one stays, and reset brings it back")


def sliders(pool):
    def set_(make, **parts):
        layers = make()
        for what, part in parts.items():
            dials.turn(layers, what, part)
        return layers
    kind = {name: make for name, _, make in kinds.KINDS}
    full = {"light": 1., "speed": 1., "behind": 1.}
    layers = {"full": set_(kind["Movie"], **full), "off": set_(kind["Movie"], light=0.), "white": set_(kind["Cinema"], light=1.), "back": set_(lambda: set_(kind["Cinema"], light=1.), light=.35),
              "medium": set_(kind["Movie"], speed=.59)}
    jobs = [("full", name) for name in ("dark red", "sound", "cut", "strobe", "grain", "page", "flash")] + [("off", "white"), ("white", "white"), ("back", "white"), ("full", "16"), ("full", "51"), ("full", "128"), ("full", "white"), ("medium", "cut")]
    film = dict(zip(jobs, pool.map(play, [(layers[name], scene_, 12.) for name, scene_ in jobs])))
    behind = {job: linear(one[:, PLACES["behind"]]) for job, one in film.items()}
    red, cut, page_ = behind["full", "dark red"][-1].mean(axis=0), behind["full", "cut"].max(axis=(1, 2)), film["full", "page"]
    grains = np.linalg.norm(np.diff(pictures.oklab(behind["full", "grain"][120:]), axis=0), axis=2).max()
    quick = max(flashes(film["full", name]) for name in ("strobe", "flash"))
    odd = [f"dark red {red.round(3)}"] * (abs(red[0] - .145) > .02 or abs(red[1] / red[0] - .155) > .03) + ["black is not black"] * bool(film["full", "sound"][-1].any())
    odd += [f"cut {cut[240:244].round(3)}"] * (cut[242] > .1) + [f"{quick} flashes"] * (quick > 3) + [f"grain {grains:.3f}"] * (grains > .02)
    grays = [int(film["full", name][-1][PLACES["behind"]].max()) for name in ("16", "51", "128", "white")]
    odd += [f"grays {grays}"] * (max(abs(a - b) for a, b in zip(grays, (38, 92, 191, 255))) > 3)
    way = film["medium", "cut"][:, PLACES["behind"]].max(axis=2).mean(axis=1)
    late = int(np.flatnonzero(way[240:] <= .1 * way[239])[0]) / 60
    odd += [f"a cut at Speed .59 takes {late:.2f} s"] * (late > .1)
    odd += ["never rests"] * bool((page_[6 * FPS:] != page_[-1]).any()) + ["not off"] * bool(film["off", "white"][-1].any())
    odd += [f"Cinema {film[name, 'white'][-1][0]}" for name, want in (("white", 255), ("back", 89)) if abs(film[name, "white"][-1][PLACES["behind"]].astype(int) - want).max() > 1]
    for name, make in kind.items():
        now = dials.dials(make())
        for what, part in [("light", now["light"]), *([("speed", now["speed"])] if now["speed"] is not None else []), *now["places"].items()]:
            for to in (part, 0., .3, 1.):
                found = dials.dials(set_(make, **{what: to}))
                if abs(({**found, **found["places"]})[what] - to) > .01:
                    odd.append(f"{name}: {what} set to {to:.2f}")
    check("dials", not odd, "; ".join(odd) or f"dark red gives {red.round(3)}, grays {grays}, a cut at Speed .59 takes {late:.2f} s, grain at most {grains:.4f}, {quick} flashes")


def side_by_side(folder):
    from PIL import Image, ImageDraw
    names = {"sunset": None, "white": "white", "black": "sound", "red": "red", "page": "page", "pan": "pan"}
    (wide, high), left = stage.SIZE, 120
    sheet = Image.new("RGB", (left + len(names) * (wide + 6), 20 + len(kinds.KINDS) * (high + 6)))
    draw = ImageDraw.Draw(sheet)
    for row, (name, _, make) in enumerate(kinds.KINDS):
        draw.text((4, 80 + row * (high + 6)), name, fill="white")
        for column, (title, scene_) in enumerate(names.items()):
            desk, reel = stage.Small(make()), None
            for n in range(130):
                t = n / FPS
                if scene_:
                    seen = next(reel := shown(SCENES[scene_][2](t))) if reel is None else reel.send(SCENES[scene_][2](t))
                else:
                    seen = light.test_screen(30)
                last = desk.lights(1000 + t, seen, light.test_music(t))
            last = stage.drawn(np.concatenate([last[device.id] for device in desk.devices]), seen)
            sheet.paste(Image.fromarray(last), (left + column * (wide + 6), 20 + row * (high + 6)))
            draw.text((left + column * (wide + 6) + 4, 4), title, fill="white")
    sheet.save(Path(folder) / "kinds.png")


def films(layers, pool):
    """{name: {scene: what the lights got}} of these {name: layers}."""
    jobs = [(name, scene_) for name in layers for scene_ in SCENES if scene_ not in ("dark red", "16", "51", "128")]
    found = {name: {} for name in layers}
    for (name, scene_), film in zip(jobs, pool.map(play, [(layers[name], scene_, 12.) for name, scene_ in jobs], chunksize=2)):
        found[name][scene_] = film
    return found


def main():
    assert list(TABLE) == [name for name, *_ in kinds.KINDS], "each kind has its row"
    with multiprocessing.get_context("spawn").Pool(2) as pool:
        behave(films({name: make() for name, _, make in kinds.KINDS}, pool))
        sliders(pool)
    clock(), places(), all_lights(), before()
    if os.environ.get("V4_SHOTS"):
        side_by_side(os.environ["V4_SHOTS"])
    print("FAILED: " + ", ".join(bad) if bad else "All kinds do what their row says.")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
