#!/usr/bin/env python3
"""What the Music Leaves, Somewhere Else and The Sealed Letter: what they do, with answers worked out by hand, in the room of tests/support/seen_from_chair.py (a strip of 87 lights on the
desk, one of 112 behind a monitor, a keyboard, a mousepad). No service, no device, no sound card. About two minutes.

    python3 tests/echo_check.py [part ...]

Pass criteria, written before the first run.

What the Music Leaves (S.: the silence after it)
over      a song of 88 s ends: 1 s later no light has more than 3 of 255. 1.5 s after the end, give or take a picture (.04 s), it opens: first the middle area of the desk's strip, and all of what
          the loudest moment reaches within 14 % of the time set. The last light is in the area of the loudest moment, and from 27 to 28.4 s after the end all is dark (at most 3), before the low light comes back
hand      110 s of the seven notes of C major, all as strong, and 12 dB louder from 60 to 70 s: that is area 65 / 110 * 11 = 6 of 0 to 10. On the circle of fifths they are places -1 to 5,
          the middle is 2, opposite is 8 of 12: .667 (within .005). In G major, one fifth on: .75. Half as loud: the same numbers
known     12 made songs. Each once more, 9 dB quieter, begun .4 s late, in other steps of time and with some noise: of the 12 pictures its own is the nearest, 12 times of 12
pause     a rest of 1 s within a song shows nothing but the dark, and light is back within .1 s. Pause for 8 s after 60 s: the song so far is shown; it goes on, and at the end the plate
          holds all of it (within 2 s). Another song after a gap of 3 s: its plate has nothing of the first
endless   3 hours without a gap: at most 96 moments kept, and all 10800 s in them. When it is stopped then, it is shown
speech    two minutes read by a voice, with the app's own ear: nothing is shown. The same with a made song: shown. Needs espeak-ng, says SKIP without
ping      a sound of .4 s during what is shown changes nothing, one of 1 s ends it, and it does not come again for that
keep      off: no file. On: one song in the file, only whole numbers, readable by its user alone. 30 songs: the last 24. Damaged in ten ways: no error, and what is whole is there. Forget: none
again     a song that was kept is shown again with the same areas (within 1 of 100)

Somewhere Else
still     hands at work for 10 minutes, then none: from 1.55 s after the last key every light has the same bytes for a minute. A key now and then, each 5 s: never one other byte. The same for 10 minutes of typing if nobody
          tells how long the hands rest
slow      no area changes faster than .003 a second in OKLab at the usual speed, and at the fastest setting by less than .005. Both limits are our own choice, see elsewhere.py: no person was asked.
          (New) counted on the wall, in the light of the LEDs, before it is cut into their steps
steps     (new) no area jumps on the wall by more than .02, which one just notices, within .25 s of any moment: on all five ways, with and without the small light at their end or their start,
          at the usual speed and the fastest. (.058 before.) And with its steps no area goes farther in 30 s than .003 a second and one step: .11 at the usual speed.
          Night stays night: what got more light for that has at most 5 % of white
arrive    after 15 minutes of work (within 5 %) it is the next place, to the byte; after five times that it is the first again
apart     in no second do more than 60 % of the areas change by more than a third of the most
caught    three looks up within 90 s: then 4 minutes of typing change nothing. In the next place there is one area more than usual that shines, and in the one after not

The Sealed Letter
answer    what the hands do shows on the wall at once: 85 to 90 % of the way after .32 s (by hand 1 - e^-2 = 86.5 %)
hands     3 keys a second: log2(2) / log2(4) = .5 fast. Gaps of .1 and .3 s in turn: uneven by .5, so 1 - .5 / .7 = .286. Hands at rest for 3 s: ln 10 / ln 30 = .677. 10 s without a pause: .5.
          The pointer .6 of the screens a second: .5; straight on: 0; around a circle of radius .04: .02 / .04 = .5
which     the same moments with other keys: the same bytes, so the light says nothing of what is typed
luck      hands that do not care, for 300 calls: the amber place comes first as often as the hidden one (within what chance does 99 times of 100). luck(): 5 of 5 is 1 / 32, 8 of 10 is 56 / 1024
learn     a learner that knows nothing and only keeps to what brought the light nearer: at least 28 of 40 calls that are decided. The same learner and a light that follows somebody else: no more
          than chance (at most 28 of 40, 1 time in 100)
letter    six signals are drawn, each about as often. Without the pointer only four, and two where nobody tells how long the hands rest. What is shown on the letter is what sha256sum says. Before it is open the window's words name no signal more than
          the others, and nothing of it is in looks.json or in an exported profile

All three
white     (new, 31 Dec, as is all with a strip's LEDs below) where white is meant, a white wall has the white of a screen, D65: .1978, .4683 in the u'v' diagram, within .005. Read from what is sent,
          with the steps and the places in the CIE diagram of the LEDs (support/chair.py)
tell      The Sealed Letter: blue and amber are at least as far apart on the wall as when they were sent unchanged (.548 in OKLab), and each has the hue it has on a screen within 5 degrees.
          One on the other they are the white that then climbs around the monitor, within .01 in the u'v' diagram
areas     never more than 13 colors in a row on either strip, in every picture of all of the above that is taken through the player, and never more than 3 flashes a second
note      what the window leaves for the service brings a kept song back, and eleven wrong ones do nothing and are no error
gone      while another profile shows, none of their code runs, and no sound, key or pointer is asked for
cost      a picture for these 332 lights takes less than 3 ms on the mean, all of the engine's work included
"""
import json
import math
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import types
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tests/native"), str(ROOT / "tests/support")]
TMP = Path(tempfile.mkdtemp())
os.environ.update(V4_DATA=str(TMP / "data"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
os.environ.setdefault("V4_INSTANCE", f"echo-{os.getpid()}")

import chair  # noqa: E402
import made_music  # noqa: E402
import seen_from_chair  # noqa: E402
from v4.core import keepsakes, looks, pictures, secrets  # noqa: E402
from v4.engine import elsewhere, made, native, player, sealed, silence  # noqa: E402

ONLY, bad, most = sys.argv[1:], [], {"runs": 0}
DATA, DEVICES = seen_from_chair.home()
MAJOR = [float(n in (0, 2, 4, 5, 7, 9, 11)) for n in range(12)]
PARTS = (("quiet", 5), ("groove", 8), ("build", 2), ("loud", 9), ("quiet", 4), ("build", 2), ("loud", 12), ("quiet", 2))


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:9} {text}", flush=True)
    bad.extend([] if good else [name])


def stage():
    return played([{"pattern": "sync"}]).engines["desk"].stage()


def played(layers):
    """A player that shows these layers, hears and sees nothing of this computer, and is told."""
    data = seen_from_chair.home(layers)[0]
    one = player.Player()
    one.listen = lambda wanted: one.sources.update({kind: Told() for kind in wanted if kind not in one.sources}) or [one.sources.pop(kind) for kind in set(one.sources) - set(wanted)]
    one.arrange(data, DEVICES, {})
    return one


class Told:
    """In place of inputs.Sound and inputs.Keys."""
    def __init__(self):
        self.now, self.bands, self.pressed, self.info = native.Music(), np.zeros(110), [], ""

    def moment(self):
        return self.now


def show(module, real=True, **values):
    pattern = native.patterns()[{silence: "silence", elsewhere: "elsewhere", sealed: "sealed"}[module]]
    one = module.Show(STAGE)
    one.real = real
    one.tell({**{p.name: p.default for p in pattern.parameters.values()}, **values}, pattern.colors, 1.)
    return one


def sound(notes=MAJOR, decibels=-20., bands=None, sure=.9, tempo=120., kicks=0):
    """What the ear says of a steady sound this loud."""
    level = np.clip(1 + (decibels + (np.zeros(24) if bands is None else bands)) / 68, 0, 1) if decibels > -68 else np.zeros(24)
    return native.Music(level=.5, sure=sure, tempo=tempo, kicks=kicks, chroma=tuple(notes), left=tuple(level), right=tuple(level))


def fed(one, moments, step=.04, start=0.):
    """Pictures of a Show while it hears moments(seconds)."""
    n = 0
    while (heard := moments(n * step)) is not None:
        one.music(heard)
        yield start + n * step, one.colors(start + n * step, False)
        n += 1


def on(place):
    return STAGE.on(place)


def runs(colors):
    sent = np.round(255 * colors[:, :3]).astype(int)
    return max(1 + int((np.diff(sent[np.array([i for i, id in enumerate(STAGE.ids) if id == strip])], axis=0) != 0).any(1).sum()) for strip in ("t:desk", "t:ring"))


def of(song, after=30.):
    return lambda t: song.moment(t) if t < song.seconds + after else None


# What the Music Leaves

def over():
    song, one, dark, begun, first, full, last, areas, end = made_music.Song(seed=3, bpm=120, parts=PARTS), show(silence), None, None, None, 0, None, 0, 0
    wall = on(made.WALL)
    for t, colors in fed(one, of(song)):
        since = t - song.seconds
        areas = max(areas, runs(colors))
        if abs(since - 1) < .021:
            dark = colors[:, :3].max() * 255
        if one.state == "after":
            begun = since if begun is None else begun
            lit = np.flatnonzero(colors[wall, :3].max(1) > .05)
            if first is None and len(lit):
                first = sorted(set(one.column[wall[lit]]))
            if since - begun < .14 * 24:
                full = max(full, len(set(one.column[wall[lit]])))
            if len(lit):
                last = sorted(set(one.column[wall[lit]]))
        if 27 <= since < 28.4:
            end = max(end, colors[:, :3].max() * 255)
    peak, count = int(np.argmax(one.wall[0])), int((one.wall[0] > .45).sum())
    check("over", dark <= 3 and abs(begun - 1.5) <= .041 and first == [5] and full >= count and last == [peak] and end <= 3 and one.state == "still" and areas <= 13,
          f"1 s after: {dark:.0f} of 255; opens after {begun:.2f} s in area {list(map(int, first))}, {full} areas lit by 14 %, the last in {list(map(int, last))}, loudest {peak}; at most {areas} areas")


def by_hand():
    found = []
    for notes, quieter in ((MAJOR, 0), (np.roll(MAJOR, 7).tolist(), 0), (MAJOR, 6)):
        one = show(silence)
        list(fed(one, lambda t: sound(notes, (-8. if 60 <= t < 70 else -20.) - quieter) if t < 110 else sound(notes, -99.) if t < 112 else None))
        found.append((int(np.argmax(one.wall[0])), one.wall[1].mean(), np.ptp(one.wall[1])))
    good = all(peak == 6 for peak, _, _ in found) and all(abs(got - want) < .005 for (_, got, _), want in zip(found, (.6667, .75, .6667))) and max(f[2] for f in found) < .005
    check("hand", good, "loudest area and place on the circle: " + ", ".join(f"{peak} at {at:.4f}" for peak, at, _ in found))


def made_song(seed):
    rng = np.random.default_rng(seed)
    parts = [(str(kind), int(rng.integers(3, 9))) for kind in rng.choice(["quiet", "groove", "loud", "build"], 9)]
    return made_music.Song(seed=seed, parts=tuple(parts) + (("loud", 6), ("quiet", 2)))


def known():
    def numbers(one):
        loud, at, clear = one.wall[:3]
        return np.concatenate([loud, 1.5 * np.cos(2 * np.pi * at), 1.5 * np.sin(2 * np.pi * at)])
    first, again = [], []
    for seed in range(12):
        song, rng = made_song(100 + seed), np.random.default_rng(seed)
        one = show(silence)
        list(fed(one, of(song, 3), .05))
        first.append(numbers(one))

        def otherwise(t):
            if t > song.seconds + 3:
                return None
            now = song.moment(t + .4)
            for side in (now.left, now.right):
                side[:] = [max(0., level - 9 / 68 + rng.normal(0, .01)) if level else 0. for level in side]
            now.chroma[:] = [min(1., max(0., v + rng.normal(0, .05))) for v in now.chroma]
            return now
        one = show(silence)
        list(fed(one, otherwise, .031))
        again.append(numbers(one))
    away = np.array([[np.linalg.norm(a - b) for b in first] for a in again])
    right = int((away.argmin(1) == np.arange(12)).sum())
    others = away[~np.eye(12, dtype=bool)]
    check("known", right == 12, f"{right} of 12. The same song is {np.diag(away).mean():.2f} away, at most {np.diag(away).max():.2f}, others {others.mean():.2f}, at least {others.min():.2f}")


def pause():
    song, one, wrong, back = made_music.Song(seed=3, bpm=120, parts=PARTS), show(silence), [], None
    rested = lambda t: sound(decibels=-99.) if 50 <= t < 51 else song.moment(t if t < 50 else t - 1) if t < 60 else None  # noqa: E731
    for t, colors in fed(one, rested):
        if one.state == "after":
            wrong.append("a rest was taken for the end")
        if 50.95 <= t < 51:
            wrong += ["not dark in a rest"] * int(colors[:, :3].max() > .05)
        if t >= 51 and back is None and colors[:, :3].max() > .05:
            back = t - 51
    paused, one, seen = lambda t: sound(decibels=-99.) if 60 <= t < 68 else song.moment(t if t < 60 else t - 8) if t < song.seconds + 11 else None, show(silence), False  # noqa: E731
    for t, _ in fed(one, paused):
        seen |= one.state == "after" and 61 < t < 68
    whole = one.plate.sound
    other = made_song(105)
    two = lambda t: song.moment(t) if t < song.seconds + 3 else other.moment(t - song.seconds - 3) if t < song.seconds + 3 + 60 else None  # noqa: E731
    one = show(silence)
    list(fed(one, two))
    check("pause", not wrong and back is not None and back <= .1 and seen and abs(whole - song.seconds) < 2 and abs(one.plate.sound - 60) < 2,
          f"{sorted(set(wrong))} light is back after {back if back is None else round(back, 2)} s; the whole plate {whole:.1f} of {song.seconds:.0f} s; the next song's {one.plate.sound:.1f} of 60 s")


def endless():
    one = show(silence)
    list(fed(one, lambda t: sound(np.roll(MAJOR, int(t // 300) * 7).tolist(), -20 + 6 * math.sin(t / 200)) if t < 10800 else sound(decibels=-99.) if t < 10803 else None, .2))
    check("endless", one.state == "after" and one.plate.count < 96 and abs(one.plate.time.sum() - 10800) < 1 and one.plate.time.shape == (96,), f"{one.plate.count + 1} moments of {one.plate.long:.0f} s hold {one.plate.time.sum():.0f} s")


TEXT = ("The old harbour master walked down to the water every evening, whatever the weather was. Did he expect somebody? No one ever asked him. In spring, the boats came back, one after "
        "another; and with them came the noise, the smell of tar, and the children. He counted them. Twelve, thirteen, fourteen. Then he turned around, and went home without a word. ")


def heard(samples, rate):
    from v4.engine.music import Listener
    ear, one, n = Listener(rate, 2), show(silence), round(rate * .03)
    both = np.repeat(samples[:, None], 2, axis=1).astype(np.float32)
    for i in range(0, len(both) - n, n):
        one.music(ear.hear(both[i:i + n]))
        one.colors(i / rate, False)
    return one


def speech():
    import music_check
    song = music_check.song(118, 60, 5)
    song = np.asarray(song[0] if isinstance(song, tuple) else song, np.float32)
    song = song.mean(axis=1) if song.ndim > 1 else song
    rate = 48000
    music = heard(np.concatenate([song, np.zeros(3 * rate, np.float32)]), rate)
    program = shutil.which("espeak-ng")
    if not program:
        print("SKIP  speech    espeak-ng is not there")
        return check("speech", music.state == "after", "only the made song")
    subprocess.run([program, "-s", "150", "-w", str(TMP / "voice.wav"), TEXT * 6], check=True)
    with wave.open(str(TMP / "voice.wav")) as file:
        voice, rate = np.frombuffer(file.readframes(file.getnframes()), np.int16) / 32768, file.getframerate()
    voice = np.interp(np.arange(0, len(voice), rate / 48000), np.arange(len(voice)), voice)
    read = heard(np.concatenate([voice, np.zeros(3 * 48000)]), 48000)
    # what a film has under its voices all the time: a room that hums
    room = heard(np.concatenate([voice + np.random.default_rng(1).normal(0, .01, len(voice)), np.zeros(3 * 48000)]), 48000)
    check("speech", music.state == "after" and read.state != "after" and room.state != "after",
          f"music {music.plate.steady / music.plate.sound:.0%} steady of {music.plate.sound:.0f} s; a voice {read.plate.steady / max(read.plate.sound, .01):.0%} of {read.plate.sound:.0f} s, with noise {room.plate.steady / max(room.plate.sound, .01):.0%}")


def ping():
    found = []
    for long in (.4, 1.):
        one = show(silence)
        list(fed(one, lambda t: sound(decibels=-20. if t < 60 or 66 <= t < 66 + long else -99.) if t < 70 else None))
        found.append(one.state)
    check("ping", found[0] == "after" and found[1] != "after", str(found))


def keep():
    path, wrong = secrets.folder() / keepsakes.FILE, {}
    path.unlink(missing_ok=True)
    def one_song(**values):
        one = show(silence, **values)
        list(fed(one, lambda t: sound(decibels=-20. - 5 * (t > 30)) if t < 60 else sound(decibels=-99.) if t < 62 else None, .1))
        return one
    one_song()
    wrong.update({"off": 1} if path.exists() else {})
    one = one_song(keep=1.)
    said = json.loads(path.read_text())
    whole = [v for song in said["songs"] for values in song.values() for v in values]
    wrong.update({} if len(said["songs"]) == 1 and len(whole) == 33 and all(type(v) is int for v in whole) else {"on": said})
    wrong.update({} if os.name == "nt" or stat.S_IMODE(path.stat().st_mode) == 0o600 else {"mode": path.stat().st_mode})
    before = one.wall
    one = show(silence)
    one.colors(5., False)
    one.ask({"pattern": "silence", "again": 0})
    same = one.state == "after" and all(np.abs(a - b).max() < .011 for a, b in zip(one.wall[:3], before[:3]))
    for _ in range(29):
        keepsakes.keep(np.linspace(0, 1, 11), np.linspace(0, 1, 11), np.ones(11))
    count, good = len(keepsakes.read()["songs"]), {"loud": [1] * 11, "notes": [2] * 11, "clear": [3] * 11}
    letter = {"signal": "even", "salt": "0" * 16, "opens": 1, "won": 0, "lost": 0, "guess": "", "opened": False}
    for raw in ({"songs": 5}, {"songs": [good, {"loud": [1] * 11}]}, {"songs": [good, {**good, "loud": [101] * 11}]}, {"songs": [good, {**good, "notes": [1.5] * 11}]}, {"songs": [good, {**good, "title": "x"}]},
                {"songs": [good, None, []], "letter": []}, {"songs": [good], "letter": {**letter, "signal": ["even"]}}, {"songs": [good], "letter": {**letter, "salt": "../"}},
                {"songs": [good], "letter": {**letter, "won": True}}, {"songs": [good], "letter": {**letter, "guess": {}}}):
        path.write_text(json.dumps(raw))
        data = keepsakes.read()
        if data["letter"] is not None or data["songs"] != ([good] if raw["songs"] != 5 else []):
            wrong[json.dumps(raw)[:60]] = data
    path.write_text("{")
    wrong.update({"cut off": 1} if keepsakes.read() != {"songs": [], "letter": None} else {})
    path.write_text(json.dumps({"songs": [good] * 3, "letter": letter}))
    keepsakes.forget()
    left = keepsakes.read()
    wrong.update({} if left == {"songs": [], "letter": letter} else {"forget": left})
    check("keep", not wrong and count == 24, f"{count} of 30 {wrong}")
    check("again", same, "")


# Somewhere Else

def work(one, seconds, start=0., gap=.3, step=.1, idle=None):
    """Somebody types, or rests with `idle` counting up from there. Gives (time, colors)."""
    for n in range(round(seconds / step)):
        now = start + n * step
        one.hands(now % gap if idle is None else idle + n * step, now)
        yield now, one.colors(now, False)


def sent(colors):
    return np.round(255 * colors[:, :3]).astype(np.uint8)


def still():
    one, last = show(elsewhere, place=1.), None
    for _, colors in work(one, 600):
        last = sent(colors)
    begun = sent(show(elsewhere, place=1.).colors(0, False))
    after = [(t - 600, sent(colors)) for t, colors in work(one, 62, 600., step=.05, idle=0.)]
    quiet = [s for t, s in after if t >= 1.55]
    seldom = [sent(colors) for _, colors in work(show(elsewhere, place=1.), 300, gap=5.)]
    unknown = show(elsewhere, place=1.)
    for n in range(2400):
        unknown.touch(0, 0, 0, 1., n / 4)
        unknown.hands(None, n / 4)
        blind = sent(unknown.colors(n / 4, False))
    check("still", (blind == begun).all() and (last != begun).any() and all((s == quiet[0]).all() for s in quiet) and all((s == seldom[0]).all() for s in seldom),
          f"{len(quiet)} pictures of a minute alike, and {len(seldom)} with a key each 5 s")


def slow():
    said, good, strips = [], True, np.array(STAGE.kinds) == "strip"
    lab = lambda colors: pictures.oklab(np.where(strips[:, None], pictures.linear(colors[:, :3]) @ chair.STRIP.T, pictures.linear(colors[:, :3])))  # noqa: E731
    for pace, limit in ((1., .003), (1.5, .005)):
        one, before, fastest, busy, rows = show(elsewhere, place=1., pace=pace), None, 0., 0., 0
        one.stepped = lambda areas, now: made.on_wall(np.clip(pictures.from_oklab(areas), 0, 1))
        for t, colors in work(one, 920 / pace, step=.25):
            rows = max(rows, runs(colors))
            if round(t / .25) % 4 == 0:
                now = lab(colors)
                if before is not None:
                    fast = np.linalg.norm(now - before, axis=1)
                    fast = fast[~one.lies]
                    fastest = max(fastest, float(fast.max()))
                    areas = {area: v for area, v in zip(one.area[~one.lies], fast)}
                    busy = max(busy, np.mean([v > .001 * pace for v in areas.values()]))
                before = now
        good &= fastest < limit * 1.01 and rows <= 13
        said.append(f"{fastest:.4f} a second at {pace:g} times")
        if pace == 1:
            check("apart", busy <= .6, f"at most {busy:.0%} of the areas at once")
    check("slow", good, ", ".join(said) + f"; {rows} areas")


def steps():
    jump, far, light, count = 0., 0., 0., elsewhere.COLUMNS + elsewhere.RING + 1
    for pace in (1., 1.5):
        one, now = show(elsewhere, place=1.), 0.
        one.moving, one.area, one.lies = True, np.arange(count), np.zeros(count, bool)
        one.stage = types.SimpleNamespace(shines=np.full(count, made.WALL))  # one light of a strip for each area
        for way in range(15):                                         # three times around: each way without a small light, to one and from one
            one.owed = way % 3 == 1
            one.arrive() if way else None
            wall = []
            for one.done in np.arange(0, one.long, .125 * pace):
                now += .125
                wall.append(pictures.oklab(chair.on_wall(one.colors(now, False)[:, :3])))
            wall = np.array(wall)
            jump = max(jump, *(float(np.linalg.norm(wall[n:] - wall[:-n], axis=2).max()) for n in (1, 2)))
            far = max(far, float(np.linalg.norm(wall[240:] - wall[:-240], axis=2).max()) / pace)
    for place in elsewhere.PLACES.values():
        found, was = elsewhere.areas(place, False), elsewhere.lab([*place["ground"], *place["low"], place["left"], place["right"], *place["top"], place["floor"]])
        light = max(light, (pictures.from_oklab(found) @ (.2126, .7152, .0722))[found[:, 0] > was[:, 0] + 1e-6].max())
    check("steps", jump <= .02 and far <= 30 * .003 + .02 and light <= .05, f"at most {jump:.4f} on 30 ways, {far:.3f} in 30 s; night has at most {light:.1%} of white")


def arrive():
    one, first, times = show(elsewhere, place=1.), None, []
    first = sent(one.colors(0, False))
    at, wrong = one.at, []
    for t, _ in work(one, 5 * 960):
        if one.at != at:
            at = one.at
            times.append(t)
            shown, there = sent(one.colors(t, False)), sent(show(elsewhere, place=at + 1.).colors(0, False))
            wrong += [at] * (not (shown == there).all())
            if len(times) == 5:
                wrong += ["not the first again"] * (not (shown == first).all())
                break
    gaps = np.diff([0, *times])
    check("arrive", len(times) == 5 and not wrong and all(abs(gap - 900) <= 45 for gap in gaps), f"after {np.round(gaps)} s {wrong}")


def caught():
    one, now = show(elsewhere, place=2.), 0.
    for t, _ in work(one, 120):
        now = t
    for _ in range(3):
        for t, _ in work(one, 3, now + .1, idle=0.):
            now = t
        for t, colors in work(one, 10, now + .1):
            now = t
    held = sent(colors)
    wrong, until = [], now + 225
    for t, colors in work(one, 225, now + .1):
        now = t
        wrong += ["moved"] * int((sent(colors) != held).any())
    guests = []
    for _ in range(3):
        at = one.at
        while one.at == at:
            for t, colors in work(one, 5, now + .1):
                now = t
        plain = show(elsewhere, place=one.at + 1.)
        guests.append(sorted(set(one.area[(sent(one.colors(now, False)) != sent(plain.colors(0, False))).any(1)])) if one.done < 20 else "late")
    print("      areas that differ from the place alone:", guests, until and "")
    has = [elsewhere.PLACES[name]["guest"][0] for name in elsewhere.PLACES]
    check("caught", not wrong and sum(g == [h] for g in guests for h in has if g) == 1 and guests[-1] == [], f"stood still for 225 s {sorted(set(wrong))}")


# The Sealed Letter

def hands():
    def typed(times):
        one = sealed.Hands()
        for t in times:
            one.press(t)
        return one, times[-1]
    def moved(way, seconds=3.):
        one = sealed.Hands()
        for n in range(round(seconds / .02)):
            one.point(way(n * .02), n * .02)
        return one, seconds
    alternate = np.cumsum([0] + [.1, .3] * 6)
    one = sealed.Hands()
    one.rest(5., 0.), one.rest(0., .001), one.rest(.1, 10.001)
    found = {"pace": (typed(np.arange(12) / 3)[0].value("pace", 4), .5), "even": (typed(alternate[:9])[0].value("even", 4), .286), "taps": (typed(np.arange(12) / 5)[0].value("even", 4), 1.),
             "steady": (one.value("steady", 10.001), .5), "quick": (moved(lambda t: (.1 + .6 * t % 1, .5), 1.3)[0].value("quick", 0), .5),
             "straight": (moved(lambda t: (.1 + .2 * t, .5))[0].value("turn", 0), 0.),
             "circle": (moved(lambda t: (.5 + .04 * math.cos(8 * t), .5 + .04 * math.sin(8 * t)))[0].value("turn", 0), .5)}
    one = sealed.Hands()
    one.rest(3., 0.)
    found["rest"] = one.value("rest", 0), .677
    check("hands", all(abs(got - want) < .02 for got, want in found.values()), ", ".join(f"{name} {got:.3f} ({want})" for name, (got, want) in found.items()))


def follows(signal, **values):
    keepsakes.tear()
    keepsakes.seal()
    data = keepsakes.read()
    data["letter"]["signal"] = signal
    secrets.write(keepsakes.FILE, data)
    return show(sealed, **values)


def answer():
    one = follows("rest", calls=3600.)
    for n in range(200):
        one.hands(.1, n * .02)
        one.colors(n * .02, False)
    before, wanted = one.p, .06 + .88 * math.log(100 / .3) / math.log(30)
    wanted = min(wanted, .94)
    for n in range(16):
        one.hands(100., 4 + n * .02)
        one.colors(4 + n * .02, False)
    share = (one.p - before) / (wanted - before)
    check("answer", .85 <= share <= .9, f"{share:.1%} of the way after .32 s")


def which():
    films = []
    for keys in ((-200, -100), (150, 50)):
        one = follows("even", calls=20.)
        one.rng = np.random.default_rng(1)
        rng, shown, following = np.random.default_rng(2), [], 0.
        for n in range(1500):
            now = n * .02
            if now >= following:
                one.touch(*keys, 0, 1., now)
                following = now + rng.uniform(.08, .4)
            one.hands(.1, now)
            shown.append(sent(one.colors(now, False)))
        films.append(np.array(shown))
    check("which", (films[0] == films[1]).all() and len(np.unique(films[0].reshape(len(films[0]), -1), axis=0)) > 100, "")


def calls(count, act, seed, yoked=None):
    """(won, lost) after so many decided calls. act(light, call or None, moved) gives the time to the next key; a yoked light follows `yoked` in place of the hands."""
    one = follows("pace", calls=20.)
    one.rng, now, following = np.random.default_rng(seed), 0., 0.
    if yoked:
        one.hands_.value = lambda name, now: yoked(now)
    before, shown = (0, 0), 0
    while sum(before) < count and now < 60000:
        while now >= following:
            one.touch(0, 0, 0, 1., following)
            following += act(one.p, one.call)
        one.hands(.1, now)
        one.step(now)
        now += .05
        letter = one.letter
        before = letter["won"], letter["lost"]
        shown += 1
    return before


def luck():
    rng = np.random.default_rng(5)
    drift = {"at": .4}

    def careless(p, call):
        drift["at"] = float(np.clip(drift["at"] * math.exp(rng.normal(0, .12)), .15, .7))
        return drift["at"]
    won, lost = calls(300, careless, 7)
    chance = min(keepsakes.luck(won, lost), keepsakes.luck(lost, won)) * 2
    sums = keepsakes.luck(5, 0), keepsakes.luck(8, 2)
    check("luck", won + lost == 300 and chance > .01 and sums == (1 / 32, 56 / 1024), f"{won} to {lost}, by chance as uneven {min(chance, 1):.0%} of the time")


def learner(seed):
    """Knows nothing but how far the light is from the call: a change of its hands that brought it nearer is kept, else it goes the other way."""
    state = {"gap": .3, "way": 1., "far": 1., "keys": 0}

    def act(p, call):
        state["keys"] += 1
        if call is None:
            state["far"] = 1.
        elif state["keys"] % 6 == 0:  # it looks up every sixth key
            far = abs(p - call)
            if far > sealed.NEAR * .7:
                if far > state["far"]:
                    state["way"] *= -1
                state["gap"] = float(np.clip(state["gap"] * math.exp(state["way"] * min(.25, far)), .15, .7))
            state["far"] = far
        return state["gap"]
    return act


def learn():
    won, lost = calls(40, learner(1), 11)
    rng = np.random.default_rng(3)
    steps = np.clip(np.cumsum(rng.normal(0, .02, 2_000_000)) % 2, 0, 2)
    steps = np.where(steps > 1, 2 - steps, steps)
    other = calls(40, learner(1), 11, lambda now: steps[int(now * 20)])
    check("learn", won >= 28 and other[0] <= 28, f"{won} of {won + lost}; with a light that follows somebody else {other[0]} of {sum(other)}")


def letter():
    counts, wrong = {}, []
    for _ in range(1200):
        name = keepsakes.seal()["signal"]
        counts[name] = counts.get(name, 0) + 1
    few = {keepsakes.seal(pointer=False)["signal"] for _ in range(200)}
    wrong += [] if set(counts) == set(keepsakes.SIGNALS) and all(150 < n < 250 for n in counts.values()) else [counts]  # 200 each, give or take 4 times 12.9
    wrong += [] if few == set(keepsakes.SIGNALS) - set(keepsakes.POINTER) else [few]
    blind = {keepsakes.seal(False, False)["signal"] for _ in range(100)}
    wrong += [] if blind == {"pace", "even"} else [blind]
    keepsakes.seal()
    one = keepsakes.read()["letter"]
    if shutil.which("sha256sum"):
        said = subprocess.run(["sha256sum"], input=(one["salt"] + one["signal"]).encode(), capture_output=True).stdout.decode()
        wrong += [] if keepsakes.sign(one).replace(" ", "").lower() == said[:8] else [said]
    data = seen_from_chair.home([{"pattern": "sealed"}])[0]
    wrong += [f"{word} is in it" for word in (one["salt"], '"' + one["signal"] + '"') if word in json.dumps(data) or word in json.dumps(looks.exported(data, ["Shown"]))]
    from v4.window import wonders
    from PySide6.QtCore import QObject, Signal

    class Bridge(QObject):
        ticked = Signal()
    told = wonders.Wonders(Bridge())
    words = json.dumps(told.letter)
    wrong += [] if all(words.count(f'"name": "{name}"') == 1 and words.count(label) == 1 for name, label in keepsakes.SIGNALS.items()) else ["one signal is named more often than the others"]
    wrong += ["the truth is told"] * ("truth" in told.letter) + ["it opens before its day"] * bool(told.letter["ready"])
    told.open(one["signal"])  # not yet: nothing happens
    wrong += ["opened early"] * told.letter["opened"]
    told.now()
    told.open(one["signal"])
    wrong += ["wrong when opened"] * (told.letter.get("truth") != "It followed h" + keepsakes.SIGNALS[one["signal"]][1:] + "." or told.letter["said"] != "You guessed right.")
    check("letter", not wrong, f"{counts} {wrong}")


# All three

def areas():
    import engine_check
    wide, flashed, spent = 0, 0, {}
    song = made_music.Song(seed=4, bpm=120, parts=(("groove", 6), ("loud", 12), ("quiet", 4)))
    for pattern in ("silence", "elsewhere", "sealed"):
        keepsakes.tear()
        one, film = played([{"pattern": pattern, "calls": 20., "seconds": 12.} if pattern != "elsewhere" else {"pattern": pattern}]), []
        rng, following, count = np.random.default_rng(1), 0., round((song.seconds + 16) * 24)
        for n in range(count):
            now = n / 24
            if "sound" in one.sources:
                one.sources["sound"].now = song.moment(now)
            if now >= following:
                one.touch((0, 0))
                following = now + rng.uniform(.1, .4)
            begins = time.perf_counter()
            frames = one.frames(now, 0., pointer=lambda: (.5 + .3 * math.sin(now), .5))
            spent[pattern] = spent.get(pattern, 0) + (time.perf_counter() - begins) / count
            strips = [np.frombuffer(frames[id], np.uint8).reshape(-1, 3) for id in ("t:desk", "t:ring")]
            wide = max(wide, *(1 + int((np.diff(s.astype(int), axis=0) != 0).any(1).sum()) for s in strips))
            film.append(np.concatenate([np.frombuffer(frames[d.id], np.uint8).reshape(-1, 3) for d in DEVICES]))
        flashed = max(flashed, int(np.max(engine_check.flashes(np.array(film, float), 24))))
        one.close()
    check("areas", wide <= 13 and flashed <= 3, f"{wide} areas, {flashed} flashes a second at most")
    check("cost", max(spent.values()) < .003, ", ".join(f"{name} {1000 * took:.2f} ms" for name, took in spent.items()))


def gone():
    one = played([{"pattern": "silence"}])
    before = set(one.sources), len(one.engines["desk"]._made)
    one.frames(1.)
    during = set(one.sources), len(one.engines["desk"]._made)
    data = seen_from_chair.home([{"pattern": "sync"}])[0]
    one.arrange(data, DEVICES, {})
    asked = []
    for n in range(20):
        one.frames(2 + n / 10, pointer=lambda: asked.append(1))
    after = set(one.sources), len(one.engines["desk"]._made)
    check("gone", during == ({"sound"}, 1) and after == (set(), 0) and not asked, f"{before} {during} {after}")


def note():
    """What the window leaves for the service, as Service.wonder() takes it."""
    from types import SimpleNamespace

    from v4.service import loop
    keepsakes.forget()
    keepsakes.keep([1.] * 11, [.5] * 11, [1.] * 11)
    one = played([{"pattern": "silence"}])
    one.frames(1.)
    one.frames(1.1)
    state, wrong = one.engines["desk"]._made[0][1], []
    for text in ("", "{", "[" * 5000, "7", "[]", "{}", '{"pattern": []}', '{"pattern": "sealed", "again": 0}', '{"pattern": "silence", "again": 9}', '{"pattern": "silence", "again": -1}',
                 '{"pattern": "silence", "again": "0"}', '{"pattern": "silence", "again": true}'):
        loop.Service.wonder(SimpleNamespace(note=lambda name, text=text: text, engine=one))
        wrong += [text[:40]] if state.state != "still" else []
    loop.Service.wonder(SimpleNamespace(note=lambda name: '{"pattern": "silence", "again": 0}', engine=one))
    check("note", not wrong and state.state == "after", f"{wrong}")


def white():
    strips, found = np.array(STAGE.kinds) == "strip", {}
    one = show(silence)
    one.tell(one.values, [0xFFFFFF] * 8, 1.)
    one.wall = one.keys = np.ones(silence.COLUMNS), np.full(silence.COLUMNS, .5), np.ones(silence.COLUMNS), np.zeros((silence.COLUMNS, silence.ROWS))
    one.state, one.since, one.before = "after", 0., 0.
    found["silence"] = one.colors(.4 * 24, False)
    one = show(elsewhere, place=1.)
    one.start = one.end = elsewhere.lab([0xFFFFFF] * len(one.start))
    found["elsewhere"] = one.colors(0., False)
    one = show(sealed, real=False)
    one.blue = one.amber = np.ones(3)
    found["sealed"] = one.colors(4., False)
    off = {name: chair.off_white(colors[strips, :3]) for name, colors in found.items()}
    check("white", all(count > 5 and far < .005 for count, far in off.values()), ", ".join(f"{name} {far:.4f} ({count} lights)" for name, (count, far) in off.items()))


def tell():
    one, seen = show(sealed), []
    one.step = lambda now: None
    screen = [pictures.oklab(color) for color in (sealed.BLUE, sealed.AMBER)]
    for place, call in ((.5, None), (-9., .5), (.5, .5)):
        one.p, one.call, one.since, one.held = place, call, 0., 0.
        colors = chair.on_wall(one.colors(10., False)[on(made.WALL), :3])
        seen.append(colors[(colors @ (.2126, .7152, .0722)).argmax()] if call and place > 0 else pictures.oklab(colors[(colors @ (.2126, .7152, .0722)).argmax()]))
    white = float(np.linalg.norm(chair.uv(seen.pop()) - chair.uv(sealed.WHITE)))
    turned = [abs((math.degrees(math.atan2(a[2], a[1]) - math.atan2(b[2], b[1])) + 180) % 360 - 180) for a, b in zip(seen, screen)]
    apart = float(np.linalg.norm(seen[0] - seen[1]))
    check("tell", apart >= .548 * .99 and max(turned) < 5 and white < .01, f"{apart:.3f} apart, blue {turned[0]:.1f} and amber {turned[1]:.1f} degrees from their hue, lightness {seen[0][0]:.2f} and {seen[1][0]:.2f}; together {white:.4f} off white")


STAGE = stage()
if __name__ == "__main__":
    for name, part in {"over": over, "hand": by_hand, "known": known, "pause": pause, "endless": endless, "speech": speech, "ping": ping, "keep": keep, "still": still, "slow": slow, "steps": steps, "arrive": arrive,
                       "caught": caught, "hands": hands, "answer": answer, "which": which, "luck": luck, "learn": learn, "letter": letter, "areas": areas, "gone": gone, "note": note, "white": white, "tell": tell}.items():
        if not ONLY or name in ONLY:
            part()
    shutil.rmtree(TMP, ignore_errors=True)
    print("FAILED: " + ", ".join(bad) if bad else "All good")
    sys.exit(bool(bad))
