#!/usr/bin/env python3
"""Checks the pictures of music in native/music.h, on made songs whose drums, notes and loudness are known. No sound is opened.

    python3 tests/music_scenes_check.py              all parts
    python3 tests/music_scenes_check.py tied ...     some parts

Pass criteria, written before the first run:
drums     hand calculation first: a made song of 4 bars at 120 a minute with a kick on every beat has 16 kicks, half a second apart
tied      two moments that are far apart in the sound are far apart in the picture. The correlation of the two, for the best of four groups of
          values (drums, notes, loudness, side and tone), is higher with the right song than with two others by at least .15 on average.
          Known answers: Spectrum passes too, and the traveling wave, which hears nothing, stays below .05
flashes   the flash limiter of the engine never has to step in for a ready-made profile: 60 s of a song, and 20 s at 140 a minute with 16 hats a bar. Known answer:
          it does step in for a strobe
whole desk  a picture made for a keyboard is on the first one as it is with "Each device", within .02 on average, as the limiter may smooth
          it there, and the keyboard is lit: at least .1 at its brightest light, on average over 8 s. (The first version asked that of a strip behind
          the keyboard too, and failed: a strip that lies in the empty sky above grains or flames is dark)
silence   from 8 s after the last sound, for 10 s: the brightest light is never below .15, the mean light never above .5, and no light
          changes by more than .2 within a tenth of a second
no beat   without tempo, beat and bar all values are finite and the picture still follows: `tied` holds without them for three patterns that use the beat
dance     the dancers arrive on the beat and don't jerk. Songs without drums and as loud all the time, at 96, 120 and 138 a minute, so that only the dance moves them; their beats are known.
          How much the keyboard changes is taken for each twentieth of a beat, over 14 s. The stillest is within .15 of a beat, as a dancer arrives there
          (Burger and others 2014: people turn from down to up at the beat), and moves less than half as much as the liveliest. No key changes
          by more than .25 in a sixtieth of a second. At 180 a minute they take every second beat. A tempo that jumps does not make them jump: the same .25.
          Known answer: the dancers of before, sin(pi * beat), were stillest between two beats, .5 away
build     while a song builds up for 8 bars without its kick, Tension closes within 5 s and stays closed: from then on the picture changes by less
          than .1 on average, and it is at least .1 away from what it was before (added when a review found that it opened after 64 other hits)
keys      one note after the other, on a keyboard. Piano: the 17 white keys from C3 to E5 light 17 places from left to right, each within .8 of a key of where it is on a piano as wide as the keyboard, and are white
          at rest; the 12 black ones light only the upper three rows, and are dark at rest. C2 lights the key of C3, F5 that of F4. Sheet Music: what a book on music says, E4 G4 B4 D5 F5 are
          the five lines from the lowest, which is the row of Z, to the row of F1, and with the bass clef G2 B2 D3 F3 A3 are. F4, between two, lights both
          about as much. Only sharps have a mark
gap       after an hour without a frame the next one takes under 50 ms, and it is a picture
hostile   NaN, infinite and huge values, and counters that run over: every frame is a picture, and 20 s later it is one that moves again
samples   each pattern has a ready-made profile that says in "about" what in the music it follows
preview   the small previews in the window show each of them moving
"""
import math
import sys
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support")]
from made_music import Song  # noqa: E402
from v4.core import scene  # noqa: E402
from v4.core.scene import Device, Led, Place  # noqa: E402
from v4.engine import made, native, samples  # noqa: E402

BAR = Device("bar", "Strip", "strip", 360, 8, 1, 24, tuple(Led(0, c, ((7.5 + 15 * c, 4),)) for c in range(24)))
MOUSE = Device("mouse", "Mouse", "mouse", 72, 125, 1, 1, (Led(0, 0, ((36, 105),)),))
DEVICES, PLACES = [scene.BLACKWIDOW_V4, scene.GOLIATHUS, BAR, MOUSE], {**scene.DESK, "bar": Place(-60, -210), "mouse": Place(250, -20)}
PICTURES = [name for name, pattern in native.patterns().items() if pattern.reacts == "sound" and "gain" not in pattern.parameters and name not in made.SHOWS]
MADE = [name for name, pattern in native.patterns().items() if pattern.reacts == "sound" and name in made.SHOWS]  # those of engine/made.py have checks of their own: here only `hostile` and `preview`
PROFILES = {s["name"]: s["look"] for s in samples.SAMPLES if s["look"].get("pattern") in PICTURES}
LOOKS = {look["pattern"]: look for look in reversed(PROFILES.values())}  # the first one of each pattern
PARTS_OF = (("quiet", 1), ("groove", 3), ("build", 1), ("loud", 2), ("silence", 1), ("groove", 2))
SONGS = [Song(31, parts=PARTS_OF), Song(32, parts=PARTS_OF[2:] + PARTS_OF[:2]), Song(33, parts=PARTS_OF[::-1])]


def film(name, song, seconds, fps=30, every=1, begin=0., engine=None, change=lambda music: None, look=None):
    """moments x lights x 3, from 0 to 1, and for how many frames the limiter was on"""
    engine, seen, calmed = engine or native.Engine(DEVICES, PLACES), [], 0
    lights = {d.id: [led.row * d.columns + led.column for led in d.leds] for d in DEVICES}
    for i in range(round(seconds * fps)):
        now = begin + i / fps
        engine.bands(song.at(now)["bands"].tolist())
        heard = song.moment(now)
        change(heard)
        engine.music(heard)
        frame = engine.render(look or LOOKS.get(name, {"pattern": name}), now)
        calmed += engine.calming
        if i % every == 0:
            seen.append(np.concatenate([np.frombuffer(frame[n], np.uint8).reshape(-1, 3)[at] for n, at in lights.items()]) / 255)
    return np.array(seen), calmed


def apart(values):
    """How far every two moments are from each other."""
    square = (values ** 2).sum(axis=1)
    return np.sqrt(np.maximum(0, square[:, None] + square[None] - 2 * values @ values.T))[np.triu_indices(len(values), 1)]


def groups(song, times):
    at = [song.at(t) for t in times]
    of = lambda *names: np.array([[one[name] for name in names] for one in at])  # noqa: E731
    return [apart(g) for g in (of("kick", "snare", "hat"), np.array([one["chroma"] for one in at]) * of("level"),
                               of("level", "energy", "bass", "middle", "treble"), of("side", "bright") * [2, 1])]


def tie(name, change=lambda music: None, times=np.arange(5, 170) / 10):
    """How much better the picture fits its own song than the other ones."""
    if not hasattr(tie, "sound"):
        tie.sound = [[g for lag in (0, .1) for g in groups(song, times - lag)] for song in SONGS]
    found = np.zeros((len(SONGS), len(SONGS)))
    for i, song in enumerate(SONGS):
        picture = film(name, song, 17, every=3, change=change)[0].reshape(170, -1)[5:]
        views = apart(picture), apart(np.abs(np.diff(picture, axis=0, prepend=picture[:1])))
        found[i] = [max(np.corrcoef(view, g)[0, 1] for view in views for g in sound) for sound in tie.sound]
    right = np.eye(len(SONGS), dtype=bool)
    return found[right].mean() - found[~right].mean()


def drums():
    song = Song(1, bpm=120, parts=(("groove", 4),), drums={"kick": (0, 4, 8, 12), "snare": (4, 12), "hat": ()})
    assert song.moment(7.99).kicks == 16 and song.moment(7.99).snares == 8 and np.allclose(np.diff(song.hits["kick"]), .5)
    assert song.moment(.51).kick > .9 * song.moment(.5).kick > 3 * song.moment(.45).kick
    return "16 kicks and 8 snares in 8 s at 120 a minute"


def tied():
    known = tie("music"), tie("wave")
    assert known[0] >= .15 and known[1] < .05, f"the measure itself: Spectrum {known[0]:+.2f}, the wave {known[1]:+.2f}"
    found = {name: tie(name) for name in PICTURES}
    weak = {name: round(gap, 2) for name, gap in found.items() if gap < .15}
    assert not weak, f"follow another song nearly as well: {weak}"
    least = min(found, key=found.get)
    return f"Spectrum {known[0]:+.2f}, a wave that hears nothing {known[1]:+.2f}; the pictures {found[least]:+.2f} ({least}) to {max(found.values()):+.2f}"


def flashes():
    engine, stepped = native.Engine(DEVICES, PLACES), False
    for i in range(300):
        engine.bands([float(i // 4 % 2)] * 110)
        engine.render({"pattern": "notes", "colors": [0xFFFFFF], "attack": 0, "release": 0}, i / 60)
        stepped |= bool(engine.calming)
    assert stepped, "the limiter does not see a strobe"
    long, fast = Song(5, seconds=60), Song(3, bpm=140, parts=(("groove", 6), ("loud", 6)), drums={"kick": (0, 4, 8, 12), "snare": (4, 12), "hat": range(16)})
    calmed = {name: found for name, look in PROFILES.items() if (found := (film("", long, 60, 60, look=look)[1], film("", fast, 20, 60, look=look)[1])) != (0, 0)}
    assert not calmed, f"frames calmed, song and fast one: {calmed}"
    return f"{len(PROFILES)} profiles, 80 s each, never calmed"


def whole_desk():
    keys, checked = [i for i, led in enumerate(DEVICES[0].leds) if led.row < 6], 0
    for name, look in LOOKS.items():
        engines = [native.Engine(DEVICES, PLACES) for _ in "ab"]
        each, desk = (film(name, SONGS[0], 8, engine=engine, look={**look, "spread": spread})[0] for engine, spread in zip(engines, (1, 0)))
        assert desk[:, keys].max(axis=(1, 2)).mean() > .1, f"{name}: the keyboard stays dark"
        if look.get("spread"):
            far = np.abs(each[:, keys] - desk[:, keys]).max(axis=2).mean()
            assert far < .02, f"{name}: the keyboard shows something else, {far:.3f} apart"
            checked += 1
    return f"{checked} pictures are on the first keyboard as they are on it alone"


def silence():
    song, bad, seen = Song(8, parts=(("groove", 2), ("loud", 2))), {}, []
    for name in PICTURES:
        top = film(name, song, song.seconds + 18, 60)[0][-600:].max(axis=2)
        least, mean, jump = top.max(axis=1).min(), top.mean(axis=1).max(), np.abs(top[6:] - top[:-6]).max()
        seen.append((least, mean, jump))
        if least < .15 or mean > .5 or jump > .2:
            bad[name] = f"brightest {least:.2f}, mean {mean:.2f}, change {jump:.2f}"
    assert not bad, bad
    return f"brightest at least {min(s[0] for s in seen):.2f}, mean at most {max(s[1] for s in seen):.2f}, change at most {max(s[2] for s in seen):.2f}"


def no_beat():
    def deaf(music):
        music.tempo = music.beat = music.bar = music.sure = 0
    found = {name: round(tie(name, deaf), 2) for name in ("dancers", "boombox", "face")}
    assert min(found.values()) >= .15, found
    return f"without a beat {found}"


def dance():
    keys, no_drums, found = len(DEVICES[0].leds), {"kick": (), "snare": (), "hat": ()}, []

    def steady(music):
        music.level, music.middle = .8, .4

    def moved(bpm, change=steady, every=1):
        song = Song(7, bpm=bpm, parts=(("groove", 4), ("loud", 8)), drums=no_drums)
        steps = np.abs(np.diff(film("dancers", song, 16, 60, change=change)[0][:, :keys], axis=0))[120:]
        at = ((np.arange(len(steps)) + 120.5) / 60 * bpm / 60 / every) % 1
        by = np.array([steps[(at * 20).astype(int) == i].mean() for i in range(20)])
        by = (np.roll(by, 1) + by + np.roll(by, -1)) / 3
        still = (by.argmin() + .5) / 20
        return min(still, 1 - still), by.min() / by.max(), steps.max()
    for bpm, every in ((96, 1), (120, 1), (138, 1), (180, 2)):
        off, still, most = moved(bpm, every=every)
        found.append(f"{bpm}: {off:.3f} of a beat off, {still:.2f}, {most:.2f}")

    def jumpy(music, turn=[0]):
        steady(music)
        turn[0] += 1
        music.bar = (music.bar + .37 * (turn[0] // 150)) % 1
    most = moved(120, jumpy)[2]
    values = [[float(v) for v in f.split(": ")[1].replace(" of a beat off", "").split(", ")] for f in found]
    assert all(off <= .15 and still < .5 and high <= .25 for off, still, high in values) and most <= .25, f"{found}, with a jumping bar {most:.2f}"
    return f"{'; '.join(found)}; with a jumping bar {most:.2f}"


def build():
    song = Song(12, bpm=120, parts=(("groove", 2), ("build", 8)), drums={"kick": (0, 4, 8, 12), "snare": (4, 12), "hat": range(16)})
    picture = film("jaws", song, song.seconds, 30)[0][:, :len(DEVICES[0].leds)]
    moment = lambda t: picture[round(30 * (4 + t)) - 15:round(30 * (4 + t))].mean(axis=0)  # noqa: E731
    closed = moment(6)
    stays, moved = max(np.abs(moment(t) - closed).mean() for t in range(7, 16)), np.abs(moment(0) - closed).mean()
    assert stays < .1 <= moved, f"closed it changes by {stays:.2f}, and it was {moved:.2f} away before"
    return f"closed it changes by {stays:.2f}, and it was {moved:.2f} away before"


def keys():
    leds = scene.BLACKWIDOW_V4.leds
    x, y = np.array([led.points[0] for led in leds]).T / 19.05
    rows = [np.flatnonzero((abs(y - at) < .05) & (x > .5) & (x < 24)) for at in (1.36, 2.61, 3.61, 4.61, 5.61, 6.61)]
    assert [len(row) for row in rows] == [21, 22, 22, 17, 18, 14], "the keyboard is another one"

    def lit(pattern, midi, wait=.12):
        """What a note adds to the light, for each key."""
        engine, pictures = native.Engine([scene.BLACKWIDOW_V4], scene.DESK), []
        for i in range(41 + round(wait * 60)):
            on, heard = i >= 40, native.Music(level=.6, energy=.5)
            heard.key[midi - 36], heard.presses[midi - 36] = float(on), int(on)
            engine.music(heard)
            frame = engine.render({"pattern": pattern}, i / 60)
            if i in (39, 40 + round(wait * 60)):
                pictures.append(np.frombuffer(frame[scene.BLACKWIDOW_V4.id], np.uint8).reshape(-1, 3)[[led.row * scene.BLACKWIDOW_V4.columns + led.column for led in leds]] / 255.)
        return pictures[1] - pictures[0]
    strong = lambda picture: np.abs(picture).max(axis=1)  # noqa: E731
    middle, places = {True: [], False: []}, {True: [], False: []}
    for midi in range(48, 77):
        now, black = strong(lit("piano", midi)), midi % 12 in (1, 3, 6, 8, 10)
        front, back = now[np.concatenate(rows[3:])].max(), now[np.concatenate(rows[:3])].max()
        assert back > .4 and front < .02 if black else front > .4, f"key {midi}: {front:.2f} in front, {back:.2f} behind"
        middle[black].append(np.average(x, weights=now * (now > .1) * np.isin(np.arange(len(x)), np.concatenate(rows))))  # the others only breathe
        places[black].append((midi - 48) // 12 * 7 + (.5, 1, 1.5, 2, 2.5, 3.5, 4, 4.5, 5, 5.5, 6, 6.5)[midi % 12])
    for black in (True, False):  # the 17 white keys share the 23.75 key widths from a half before the first light to a half behind the last one
        off = np.abs(np.array(middle[black]) - (.36 + np.array(places[black]) * 23.75 / 17))
        assert (np.diff(middle[black]) > 0).all() and off.max() < .8, f"not from left to right, or {off.max():.2f} off: {np.round(middle[black], 1)}"
    for midi, side in ((48, 0), (76, 24.46)):  # the light strips at the edges belong to the end of the keyboard they are at
        now = strong(lit("piano", midi))
        assert now[(x < .5) | (x > 24)].max() < .02 or abs(x[(x < .5) | (x > 24)][now[(x < .5) | (x > 24)].argmax()] - side) < .1, f"key {midi} lights the strip at the other end"
    assert np.allclose(lit("piano", 36), lit("piano", 48), atol=.25) and strong(lit("piano", 36)).argmax() == strong(lit("piano", 48)).argmax(), "C2 is not at C3"
    assert strong(lit("piano", 77)).argmax() == strong(lit("piano", 65)).argmax(), "F5 is not at F4"
    for lines in ((64, 67, 71, 74, 77), (43, 47, 50, 53, 57)):
        for row, midi in zip((4, 3, 2, 1, 0), lines):
            each = [strong(lit("sheet", midi))[at].max() for at in rows]
            assert int(np.argmax(each)) == row and sorted(each)[-2] < .4 * max(each), f"note {midi} is on row {row}: {np.round(each, 2)}"
    each = [strong(lit("sheet", 65, .9))[at].max() for at in rows]  # by then it is on the number pad, where both rows have keys
    assert set(np.argsort(each)[-2:]) == {3, 4} and min(each[3:5]) > .6 * max(each) and max(each[:3]) < .1, f"F4 is between the two lowest lines: {np.round(each, 2)}"
    pink = [lit("sheet", midi, .6) @ [1, -1, 0] for midi in (77, 78)]  # F and F sharp, which stand at one height
    head = x[(lit("sheet", 78, .6) @ [-1, 1, 1]).argmax()]
    assert pink[1].max() > 2 * max(.05, pink[0].max()) and .5 < head - x[pink[1].argmax()] < 3.5, f"only the sharp has a mark, before it: {pink[0].max():.2f}, {pink[1].max():.2f} at {x[pink[1].argmax()]:.1f}, the note at {head:.1f}"
    return "29 keys of the piano and 11 notes on the lines are where they belong"


def gap():
    slowest = 0.
    for name in PICTURES:
        engine = native.Engine(DEVICES, PLACES)
        film(name, SONGS[0], 5, engine=engine)
        begin = time.perf_counter()
        picture = film(name, SONGS[0], .034, begin=3605., engine=engine)[0]
        slowest = max(slowest, time.perf_counter() - begin)
        assert picture.max() > .1, f"{name}: nothing after an hour"
    assert slowest < .05, f"{1000 * slowest:.0f} ms"
    return f"the frame after an hour takes at most {1000 * slowest:.1f} ms"


def hostile():
    values = [math.nan, math.inf, -math.inf, 1e300, -1e300, 5e-324, -1.]
    for name in PICTURES + MADE:
        engine = native.Engine(DEVICES, PLACES)

        def spoil(music, turn=[0]):
            turn[0] += 1
            for i, (field, kind) in enumerate(music._fields_):
                bad = values[(turn[0] + i) % len(values)]
                if kind is native.c_double:
                    setattr(music, field, bad)
                elif kind is native.c_uint32:
                    setattr(music, field, 2 ** 32 - 3 + turn[0])
                else:
                    getattr(music, field)[:] = [bad if kind._type_ is native.c_double else 2 ** 32 - 3 + turn[0]] * len(getattr(music, field))
        film(name, SONGS[0], 3, engine=engine, change=spoil)
        after = film(name, SONGS[0], 12, begin=10., engine=engine)[0]
        assert after.std(axis=0).max() > .05, f"{name}: stands still after bad values"
    return f"{len(PICTURES + MADE)} patterns get over it"


def samples_():
    named = {s["look"].get("pattern"): s for s in samples.SAMPLES if s["category"] in ("Music", "Wonders") and s.get("about")}
    missing = [name for name in PICTURES if name not in named]
    assert PICTURES and not missing, f"no profile that explains itself: {missing}"
    assert len({s["name"] for s in samples.SAMPLES}) == len(samples.SAMPLES), "two profiles have one name"
    return f"{len(PICTURES)} patterns"


def preview():
    from v4.window import light
    for name in PICTURES + MADE:
        shown = light.Preview({"groups": {}}, [{"pattern": name}], DEVICES[:2], scene.DESK)
        seen = np.array([shown.draw(i / 20) for i in range(100)], float)
        assert seen.std(axis=0).max() > .05 * max(1., seen.max()), f"{name} does not move"
        kicks = [light.test_music(i / 20).kicks for i in range(800)]
    assert set(np.diff(kicks)) == {0, 1}, "the drums of the preview jump"
    return f"{len(PICTURES + MADE)} previews move"


PARTS = {"drums": drums, "tied": tied, "flashes": flashes, "whole desk": whole_desk, "silence": silence, "no beat": no_beat, "dance": dance, "build": build, "keys": keys, "gap": gap, "hostile": hostile, "samples": samples_, "preview": preview}

if __name__ == "__main__":
    failed = 0
    for name, part in PARTS.items():
        if len(sys.argv) > 1 and name.split()[0] not in sys.argv[1:]:
            continue
        try:
            print(f"{name:9} PASS  {part()}", flush=True)
        except Exception:
            failed += 1
            print(f"{name:9} FAIL", flush=True)
            traceback.print_exc()
    print("Music scenes check:", "FAIL" if failed else "PASS")
    sys.exit(bool(failed))
