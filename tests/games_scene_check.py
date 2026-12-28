#!/usr/bin/env python3
"""Checks the games that play themselves on the lights (v4/native/games.h). No device is opened.

    python3 tests/games_scene_check.py            all of it
    python3 tests/games_scene_check.py same ...   only these parts

Pass criteria, written before the first run. (games_check.py is about games that send signals to the app.)
  rules     games_check.c plays 1000 games of each kind with a referee who keeps his own books and never looks at the game's:
    blocks    no piece overlaps another, neither where it lies nor on its way there, looked at 200 times a second; none floats; as many lines go as
              are full, and the well is the referee's cell by cell; a game is lost only when the next piece has no room to enter, and won only with an
              empty well. Each of the three lost endings comes in at least a fifth of the games, the won one in some, but under a tenth.
              The middle one of all games by length, and at least 70 % of them, last 1 to 4 minutes
    football  the ball leaves the pitch only into a goal, never gets faster by itself, never jumps; no man leaves the pitch or runs more than 9 lights a second;
              a goal counts only between the posts and under the bar, for the right side; at least half of the passes come to the own side. 9 of 10 matches
              last 90 to 140 s; 3 to 7 goals in the middle one, none in under 5 %; neither side wins over 60 % of those that have a winner
    penalties a shoot-out ends exactly when it is decided, for the right side, in turns; 68 to 82 % go in (in real ones it is about 3 of 4)
    snake     it goes one cell at a time, never leaves the board or runs over itself, grows by what it ate, and dies only with no free cell beside its head;
              at most 15 % of the games end with a full board
    wall      a brick goes only when a ball is at it, and turns the ball back; no ball is in a brick that stands, all stay on the board; lost only with the third ball, a wall is done only
              when it is empty, at least one in a game on the mean, and never more than 45 s without a brick
    rally     flights join and fall the same all the time; a good shot passes over the net and comes down once on the other half; points, the end (11, two ahead)
              and who serves (two each) are the referee's too
              Of these three the middle game, and at least 70 % of them, last 1 to 4 minutes
  broken    copies of games.h with one deliberate mistake each fail that check, in 150 games
  same      the same calls give the same bytes; another start or another variation gives another game: after 20 s at least 5 % of the keyboard's
            lights, on the mean, differ by more than 40
  rate      10, 30 and 60 frames a second show the same course: within 2 of 255 at the same moments, over 100 s
  loop      nothing comes again: of ten minutes, no 6 s on the keyboard are like any other 6 s (the mean difference of their light is over 1 of 255, dark breaks left out)
  gap       after an hour without a frame the game goes on from where it was, and a clock that goes back does no harm
  calm      in ten minutes of each view the engine has to smooth flashes in at most 1 % of the frames
  places    keyboards of 60 %, turned by 90 and by 20 degrees, upside down, a tall panel, a small picture in the window, a strip alone, a bulb alone and
            the whole desk as one: the lights change in 3 of 10 fifths of a second, a bulb, which only shows what comes next, in 1 of 20, and nothing is
            refused. (First the bulb was to change as often: a new block every 1.7 s can't give more than 12 to 24 %.) On the keyboard turned by 180 degrees the picture is the same as before,
            seen from its own front, within 2
  alone     a keyboard shows the same game whether there is a mat, a strip and a bulb too, or not
  distinct  no game looks like another pattern. engine_check.py wants every film of a pattern to be much like its others, which a game that takes another
            course each time is not. So here, with its measures and films: each of the 8 films of a game, in two palettes and with 8 seeds, is
            most like another one of the same game, among those of all patterns
  time      a frame costs at most what one of Water costs on the same desk (median of 5 measurements each), and 2 s of play at the fastest, as after a gap, under 20 ms
"""
import dataclasses
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from v4.core import scene  # noqa: E402
from v4.core.scene import Device, Led, Place  # noqa: E402
from v4.engine import native, samples  # noqa: E402

KEYBOARD, KB, PAD = scene.BLACKWIDOW_V4, scene.BLACKWIDOW_V4.id, scene.GOLIATHUS
STRIP = Device("strip", "Strip", "strip", 1000, 10, 1, 13, tuple(Led(0, i, ((38 + 77 * i, 5),)) for i in range(13)))
BULB = Device("bulb", "Bulb", "light", 60, 60, 1, 1, (Led(0, 0, ((30, 30),)),))
DESK = {**scene.DESK, "strip": Place(0, -300), "bulb": Place(600, -200)}
VIEWS = [("blocks", 1), ("blocks", 0), ("football", 0), ("football", 1), ("football", 2), ("hungry_snake", None), ("wall", None), ("rally", None)]  # None: it has only one
GAMES = list(dict.fromkeys(name for name, _ in VIEWS))


def named(name, view):
    return name if view is None else f"{name} from {('above', 'the side', 'behind')[view]}"


def looks(name, view, **more):
    return {"pattern": name, "spread": 1, **({} if view is None else {"view": view}), **more}


def film(look, seconds, fps=10., start=0., devices=(KEYBOARD,), places=DESK, show=KB, engine=None):
    engine = engine or native.Engine(list(devices), places)
    return np.array([np.frombuffer(engine.render(look, start + i / fps)[show], np.uint8).reshape(-1, 3) for i in range(round(seconds * fps) + 1)]).astype(int)


def c_check(folder, engine=native.SOURCES[0], fast="-O3"):
    program = Path(folder) / "games_check"
    subprocess.run(["gcc", "-std=c11", fast, "-Wall", "-Wextra", "-Werror", f'-DENGINE="{engine}"', "-I", str(Path(engine).parent), "-o", program,
                    str(ROOT / "tests/native/games_check.c"), "-lm"], check=True)
    return program


def rules():
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([c_check(folder)], capture_output=True, text=True)
    for line in done.stdout.splitlines():
        yield line.startswith("PASS"), line[6:]
    yield done.returncode == (("FAIL" in done.stdout) or 0), f"the referee came to the end{done.stderr[:500]}"


BROKEN = (  # name, the text in games.h, its replacement
    ("pieces pass through others", "if (at < 0 || (at < TALL && layer[at] >> cell & 1))", "if (at < 0 || (at < 3 && layer[at] >> cell & 1))"),
    ("a line with a gap counts", "gone += b->gone[z] = b->layer[z] == b->full;", "gone += b->gone[z] = ones(b->layer[z]) >= b->a * b->b - 1;"),
    ("lines close up by one too few", "b->layer[z - gone] = b->layer[z];", "b->layer[z - 1] = b->layer[z];"),
    ("lost too early", "        b->next = deal(g, b);\n    } else {", "        b->next = deal(g, b);\n        if (b->count > 60)\n            b->doing = OVER;\n    } else {"),
    ("goals beside the posts", "if (fabs(b->y - PITCH_WIDE / 2) < MOUTH && b->z < 2.2)", "if (fabs(b->y - PITCH_WIDE / 2) < MOUTH + 1 && b->z < 2.2)"),
    ("the edge makes the ball faster", "b->vy *= -.75;", "b->vy *= -1.25;"),
    ("the shoot-out goes on too long", "in[0] > in[1] + left[1] ||", "in[0] > in[1] + left[1] + 1 ||"),
    ("the snake goes through its tail", "if (next[i] < 0 || s->on[next[i]])", "if (next[i] < 0 || (s->on[next[i]] && s->on[next[i]] < s->length - 2))"),
    ("bricks don't stop the ball", "                b->vx = -b->vx;\n            else", "                b->vx = b->vx;\n            else"),
    ("the ball goes through the net", "if (y < TABLE - NET_HIGH - .35)", "if (y < TABLE + 9)"),
)


def broken():
    text = (native.NATIVE / "games.h").read_text()
    for name, good, bad in (("nothing broken", "enum doing", "enum doing"), *BROKEN):  # the first shows that so few games are enough
        if not name.startswith("nothing") and text.count(good) != 1:
            yield False, f"{name}: the text to break occurs {text.count(good)} times"
            continue
        with tempfile.TemporaryDirectory() as folder:
            for source in native.SOURCES:
                (Path(folder) / source.name).write_bytes(source.read_bytes())
            (Path(folder) / "games.h").write_text(text.replace(good, bad))
            try:
                done = subprocess.run([c_check(folder, Path(folder) / "engine.c", "-O1"), "150"], capture_output=True, text=True, timeout=100)
                failed = [line for line in done.stdout.splitlines() if line.startswith("FAIL")]
            except subprocess.TimeoutExpired:
                failed = ["it never ends"]
            yield bool(failed) != name.startswith("nothing"), f"{name}: {(failed or ['nothing noticed'])[0][:140]}"


def same():
    for name, view in VIEWS:
        look = looks(name, view)
        a, b, late, other = film(look, 30), film(look, 30), film(look, 30, start=7), film({**look, "seed": 3}, 30)
        apart = [float((np.abs(a - x).max(axis=2) > 40)[200:].mean()) for x in (late, other)]
        yield np.array_equal(a, b) and min(apart) >= .05, f"{named(name, view)}: the same twice; started later {apart[0]:.0%} and in another variation {apart[1]:.0%} of the lights differ"


def rate():
    for name, view in VIEWS:
        few, some, many = (film(looks(name, view), 100, fps)[::int(fps / 10)] for fps in (10, 30, 60))
        off = [int(np.abs(x - many).max()) for x in (few, some)]
        yield max(off) <= 2, f"{named(name, view)}: 10 and 30 frames a second within {off[0]} and {off[1]} of 60"


def loop():
    for name, view in VIEWS:
        seen = film(looks(name, view), 600, 5).mean(axis=2).astype(np.float32)
        parts = np.array([seen[i:i + 30:2].ravel() for i in range(0, 2970, 5)])
        parts = parts[parts.max(axis=1) > 90]
        nearest = min(float(np.abs(parts[i + 6:] - parts[i]).mean(axis=1).min()) for i in range(len(parts) - 6))
        yield nearest > 1, f"{named(name, view)}: of {len(parts)} pieces of 6 s the two most alike are {nearest:.1f} apart"


def gap():
    for name, view in VIEWS:
        look = looks(name, view)
        with_, without = native.Engine([KEYBOARD], DESK), native.Engine([KEYBOARD], DESK)
        for i in range(200):
            with_.render(look, i / 20), without.render(look, i / 20)
        a = [with_.render(look, t)[KB] for t in (3600 + 9.95, 3610, 3611, 3612)]
        b = [without.render(look, t)[KB] for t in (9.95, 10, 11, 12)]
        back = with_.render(look, 100.)[KB]
        yield a == b and any(back), f"{named(name, view)}: after an hour it goes on from where it was"


def calm():
    for name, view in VIEWS:
        engine, smoothed = native.Engine([KEYBOARD, PAD, STRIP, BULB], DESK), 0
        for i in range(600 * 30):
            engine.render(looks(name, view), i / 30)
            smoothed += engine.calming
        yield smoothed <= 180, f"{named(name, view)}: {smoothed / 180:.2f} % of the frames smoothed"


def keys(rows, columns, id_="keys", pitch=19.05):
    return Device(id_, id_, "keyboard", columns * pitch, rows * pitch, rows, columns, tuple(
        Led(r, c, (((c + .5) * pitch, (r + .5) * pitch),)) for r in range(rows) for c in range(columns)))


def places():
    small, panel = keys(5, 15), keys(20, 6, "panel")
    cases = {"60 %": ([small], {}, 1), "turned by 90": ([KEYBOARD], {KB: Place(0, 0, 90)}, 1), "turned by 20": ([KEYBOARD], {KB: Place(0, 0, 20)}, 1), "a tall panel": ([panel], {}, 1),
             "a picture": ([native.tile()], {}, 1), "a strip": ([STRIP], {}, 1), "a bulb": ([BULB], {}, 1), "one desk": ([KEYBOARD, PAD, STRIP, BULB], DESK, 0)}
    for name, view in VIEWS:
        moving = {}
        for case, (devices, where, spread) in cases.items():
            engine, look = native.Engine(list(devices), where), looks(name, view, spread=spread)
            frames = [engine.render(look, i / 5) for i in range(201)]
            seen = np.array([np.frombuffer(b"".join(f[d.id] for d in devices), np.uint8).reshape(-1, 3) for f in frames]).astype(int)  # all lights of the case
            moving[case] = float((np.abs(np.diff(seen, axis=0)).max(axis=2) > 12).any(axis=1).mean())
        yield all(v > (.05 if k == "a bulb" else .3) for k, v in moving.items()), f"{named(name, view)}: moments with something new: " + ", ".join(f"{k} {v:.0%}" for k, v in moving.items())
        a, b = (film(looks(name, view), 40, 5, places={KB: Place(0, 0, angle)}) for angle in (0, 180))
        yield np.abs(a - b).max() <= 2, f"{named(name, view)}: turned around it is the same from its own front, within {np.abs(a - b).max()}"


def alone():
    for name, view in VIEWS:
        look = looks(name, view)
        a, b = film(look, 40), film(look, 40, devices=(KEYBOARD, PAD, STRIP, BULB))
        yield np.array_equal(a, b), f"{named(name, view)}: the keyboard shows the same with a mat, a strip and a bulb beside it"


def distinct():
    sys.path[:0] = [str(ROOT / "tests/native")]
    import engine_check
    names = [n for n in native.patterns() if n not in ("map", "zones", "follow")]
    palettes = {"colors": [0x001040, 0x0060C0, 0x90E8FF], "background": 0x000408}, {"colors": [0x301000, 0xB04800, 0xFFE8A0], "background": 0x080200}
    films = np.array([[engine_check.structure({"pattern": n, **palettes[seed % 2]}, seed) for seed in range(8)] for n in names])
    films /= films.reshape(-1, films.shape[-1]).std(axis=0) + 1e-9
    everything = films.reshape(-1, films.shape[-1])
    for name in GAMES:
        at, right, others = names.index(name), 0, []
        for seed in range(8):
            apart = np.linalg.norm(everything - films[at, seed], axis=1)
            apart[8 * at + seed] = np.inf
            nearest = names[int(apart.argmin()) // 8]
            right += nearest == name
            others += [nearest] if nearest != name else []
        yield right == 8, f"{name}: {right} of 8 films are most like another of its own{', the others like ' + ', '.join(others) if others else ''}"


def time_():
    clock = time.perf_counter if sys.platform == "win32" else time.thread_time
    devices = [KEYBOARD, PAD, STRIP, dataclasses.replace(keys(6, 17, "laptop"), width=370), BULB]
    where = {**DESK, "laptop": Place(-60, -500)}

    def cost(look):
        medians = []
        for _ in range(5):
            engine, took = native.Engine(devices, where), []
            for i in range(400):
                if i % 8 == 0:
                    engine.press(KB, 3, 1 + i % 11, i / 60)
                begin = clock()
                engine.render(look, i / 60)
                took.append(clock() - begin)
            medians.append(1000 * float(np.median(took[60:])))
        return float(np.median(medians))
    water = cost({"pattern": "water"})
    for name, view in VIEWS:
        look = looks(name, view)
        mine = cost(look)
        engine, worst = native.Engine(devices, where), 0.
        fastest = {**look, "tempo": 10, "seconds": native.patterns()[name].parameters["seconds"].low}
        for i in range(40):
            begin = clock()
            engine.render(fastest, 2 * i)
            worst = max(worst, 1000 * (clock() - begin))
        yield mine <= water and worst < 20, f"{named(name, view)}: {mine:.3f} ms a frame, Water {water:.3f}; 2 s at the fastest {worst:.1f} ms at most"


def default(parameter, name):
    here = native.patterns()[name].parameters.get(parameter)
    return here and int(here.default)


def ready():
    mine = [s for s in samples.SAMPLES if s["category"] == "Games"]
    shown = {(s["look"]["pattern"], s["look"].get("view", default("view", s["look"]["pattern"]))) for s in mine}
    yield shown == set(VIEWS) and all(40 < len(s["about"]) < 330 for s in mine), f"{len(mine)} ready-made ones show every view, each with a text"


PARTS = {"rules": rules, "broken": broken, "same": same, "rate": rate, "loop": loop, "gap": gap, "calm": calm, "places": places, "alone": alone, "ready": ready, "distinct": distinct, "time": time_}
if __name__ == "__main__":
    if unknown := set(sys.argv[1:]) - set(PARTS):
        sys.exit(f"There is no part named {', '.join(unknown)}. Parts: {' '.join(PARTS)}")
    bad = 0
    for part in sys.argv[1:] or PARTS:
        if part in ("rules", "broken") and sys.platform == "win32":
            print(f"SKIP  {part}: compiles with GCC")
            continue
        for ok, text in PARTS[part]():
            bad += not ok
            print(f"{'PASS' if ok else 'FAIL'}  {part}: {text}", flush=True)
    print(f"FAILED {bad}" if bad else "All passed")
    sys.exit(bad > 0)
