#!/usr/bin/env python3
"""The Desk Dreams: what is kept of a day, and what the lights make of it at night. No light, screen or key of whoever runs this is touched, and all files are in a folder of its own:
python3 tests/dream_check.py [part ...]. About two minutes.

Pass criteria, written before the first run. The desk is that of tests/support/desk_with_strips.py.
sun       the sun rises in Greenwich on 21 June 2024 at 03:43 UTC and on 21 December 2024 at 08:04 UTC, as the almanac says, within 2 minutes; in June to the left of the east and in
          December to the right of it, 40 degrees each within 3 (by hand: cos a = sin 23.44 / cos 51.48 = .639, a = 50.3)
file      a day of 1440 minutes is 8 + 1440 * 43 = 61928 bytes, only its user can read it, and 14 of them are less than 1 MB. On the 15th the first is deleted. What is read is what was written
damaged   ten ways to spoil it: no error, and the next minute begins a new one. A half row at the end costs that row alone. A clock that goes back writes nothing twice
thirteen  a picture with a red lower left seventh, a blue upper right sixth and gray elsewhere: color 1 is red, color 13 is blue, the others are gray
diary     not chosen: no file and the screen is never asked for. Chosen, for an hour: 60 rows, and the screen is asked for in less than 2 % of the steps. Locked: none. Lights off: dark
          rows, and the screen is not asked for. Nobody there and nothing moves: none
forget    deletes every file of it, also damaged ones, and nothing else in the folder
back      a day whose color goes once around the circle, red in the morning: the dream goes around it the other way. At each moment the far ends of the desk's strip show an earlier part of
          the dream than the monitor: by hand, a place d mm nearer to the monitor is d / 420 s behind, within .15 s
own       the test that it must not fail: the dreams of 20 made-up days, and for each four days to choose from. Who compares the colors finds the right one at least 15 times of 20 (by chance:
          5). The judge here is a sum of differences, not a person
begins    not after 9 minutes and 59 seconds of rest, but within 10 s after 10 minutes, if it is dark outside; not at noon; not while the picture on the screen moves; not a second time in the
          same rest, and after somebody was there only 3 hours later
faint     (new, 31 Dec) at the usual .12 of all light a strip still shows the dream: of all lights that are to be brighter than one step of an LED, 95 % give light (48 % did, when
          what is too faint for a color was only left out)
dim       no light is ever brighter than the setting says, .12 of what it can; it is over after the 8 minutes that are set, within a second; then all is dark and stays so to the byte
wakes     a key: the farthest lights go before the nearest, after 3 s nothing of the dream is left, and what is below shows again. The same with the mouse
dawn      half an hour before the sun it is blue above and red at the horizon; when it rises the brightest place is right of the middle in December and left of it in June
areas     each strip has at most 13 colors before the driver has done anything
flash     two dreams, one with much typing and music, at full brightness: at most 3 flashes a second
service   the lights would go off after 1 minute: they stay on while it dreams, and go off after it. The window's small picture reads no file
white     (new, 31 Dec) what was gray on the screen, at an hour whose daylight is taken as white: on a white wall it is D65, .1978, .4683 in the u'v' diagram, within .005, by the LEDs of the strips
          (support/chair.py). The same for a day of which the screen could not be read and a strip showed that white: what was sent to it is not what is kept, but what a screen would show, gray
          within 3 of 255, and it is turned into what a strip needs once
time      a picture takes less than 3 ms
"""
import colorsys
import datetime
import os
import stat
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tests/native"), str(ROOT / "tests/support")]
TMP = tempfile.TemporaryDirectory(prefix="v4dream-")
for name in ("config", "run", "data"):
    (Path(TMP.name) / name).mkdir(mode=0o700)
os.environ.update(V4_DATA=TMP.name + "/data", LOCALAPPDATA=TMP.name + "/config", XDG_CONFIG_HOME=TMP.name + "/config", XDG_RUNTIME_DIR=TMP.name + "/run", V4_INSTANCE="dream")
for name in ("DISPLAY", "WAYLAND_DISPLAY"):
    os.environ.pop(name, None)

import chair  # noqa: E402
import desk_with_strips as place  # noqa: E402
from v4.core import kept, pictures, secrets, sun  # noqa: E402
from v4.engine import dream, made, native  # noqa: E402
from v4.service import diary  # noqa: E402
from v4.system import screen  # noqa: E402

STAGE = place.stage()
NIGHT = datetime.datetime(2026, 12, 31, 22, 0).timestamp()
failed = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)
    if not ok:
        failed.append(name)


def utc(*day):
    return datetime.datetime(*day, tzinfo=datetime.timezone.utc).timestamp()


def sun_():
    for day, hand, way in (((2024, 6, 21), 3 * 60 + 43, 50), ((2024, 12, 21), 8 * 60 + 4, 130)):
        at = sun.rises(utc(*day), 51.48, 0.)
        minutes, found = (at - utc(*day)) / 60, sun.height(at, 51.48, 0.)[1]
        check("sun", abs(minutes - hand) < 2 and abs(found - way) < 3, f"{day}: {minutes // 60:.0f}:{minutes % 60:04.1f}, {found:.1f} degrees from north")


def begin():
    """The first minute of the day before yesterday, by the clock on the wall."""
    day = datetime.date.today() - datetime.timedelta(days=2)
    return datetime.datetime(day.year, day.month, day.day, kept.BEGINS, 0).timestamp()


def file():
    kept.forget()
    first, dice = begin(), np.random.default_rng(1)
    colors = dice.integers(0, 256, (1440, 13, 3))
    for i in range(1440):
        kept.add(first + 60 * i, colors[i], i % 8, i % 300)
    path = secrets.folder() / "days" / f"{kept.today(first)}.day"
    rows = kept.days()[kept.today(first)]
    same = (rows["colors"] == colors).all() and (rows["minute"] == np.arange(1440)).all() and (rows["typed"] == np.minimum(np.arange(1440) % 300, 255)).all() and (rows["marks"] == np.arange(1440) % 8).all()
    mode = stat.S_IMODE(path.stat().st_mode) if os.name == "posix" else 0o600
    check("file", path.stat().st_size == 61928 and same and mode == 0o600, f"{path.stat().st_size} bytes, the same: {same}, {mode:o}")
    kept.forget()
    now = time.time()
    for back in range(20, -1, -1):
        kept.add(now - back * 86400, colors[0])
    files = kept._files()
    check("file", len(files) == kept.DAYS and max(files) == kept.today() and len(files) * 61928 < 1e6, f"{len(files)} days after 21")


def damaged():
    now, bad, anew = time.time() + 60 * (420 - kept.minute()), [], 0  # noon: within the hour after five the half hour before now is on two days
    for wrong in ("empty", "short", "head", "minutes", "back", "marks", "text", "huge", "folder", "zeros"):
        kept.forget()
        for i in range(30):
            kept.add(now - 1800 + 60 * i, np.full((13, 3), i))
        path = sorted((secrets.folder() / "days").iterdir())[-1]
        whole = bytearray(path.read_bytes())
        if wrong == "minutes":
            whole[8:10] = b"\xff\xff"
        elif wrong == "back":
            whole[8:10] = b"\x9e\x05"
        elif wrong == "marks":
            whole[10] = 200
        path.unlink()
        if wrong == "folder":
            path.with_name("x.day").mkdir()
        else:
            path.write_bytes({"empty": b"", "short": b"V4", "head": b"X" + whole[1:], "text": b"hello" * 99, "huge": bytes(whole) * 99, "zeros": bytes(len(whole))}.get(wrong, bytes(whole)))
        try:
            read = kept.days()
            kept.add(now + 60, np.full((13, 3), 7))
            anew += len(kept.days().get(kept.today(now + 60), ())) == 1
            bad += [wrong] if kept.today() in read and len(read[kept.today()]) else []
        except Exception as error:
            bad.append(f"{wrong}: {error!r}")
        if wrong == "folder":
            path.with_name("x.day").rmdir()
    check("damaged", not bad and anew == 10, f"errors: {bad or 'none'}, begun anew {anew} of 10")
    kept.forget()
    for i in range(3):
        kept.add(now + 60 * i, np.full((13, 3), i))
    path = next((secrets.folder() / "days").iterdir())
    path.write_bytes(path.read_bytes() + b"\1\2\3")
    kept.add(now + 180, np.full((13, 3), 3))
    kept.add(now + 60, np.full((13, 3), 9))
    rows = kept._read(path)
    check("damaged", len(rows) == 4 and list(rows["colors"][:, 0, 0]) == [0, 1, 2, 3] and (path.stat().st_size - 8) % 43 == 0, f"after half a row and a clock that went back: {list(rows['colors'][:, 0, 0])}")
    kept.forget()


def thirteen():
    light = np.full((60, 84, 3), .2)
    light[30:, :12], light[:30, 70:] = (.9, 0, 0), (0, 0, .9)
    found = pictures.linear(diary.thirteen(light) / 255.)
    gray = np.ptp(found[1:12], axis=1).max()
    check("thirteen", found[0][0] > .85 and found[0][1] < .02 and found[12][2] > .85 and found[12][0] < .02 and gray < .01, f"first {np.round(found[0], 2)}, last {np.round(found[12], 2)}, the others differ from gray by {gray:.3f}")


def seen(number, moves=0):
    monitor = screen.Monitor(0, 0, 1920, 1080, 597, 336)
    columns, rows = monitor.grid
    colors = np.full((rows, columns, 4), 40, np.uint8)
    colors[:, :columns // 2, 2] = 200 if moves and number % 2 else 60
    colors[..., 1] = number * 7 % 200 if moves else 40
    return screen.Seen((monitor,), (colors.tobytes(),), 0., number)


class Reader:
    """In the place of system.screen.Screen: it shows something half a second after it was asked."""
    def __init__(self, locked=False, trouble="", moves=1):
        self.locked, self.trouble, self.moves, self.seen, self.since, self.number = locked, trouble, moves, None, None, 0

    def want(self, on, now):
        self.since = (self.since if self.since is not None else now) if on else None
        self.number += 1
        self.seen = seen(self.number, self.moves) if on and now - self.since > .5 and not self.locked and not self.trouble else None


def diary_():
    first, real = begin() + 5 * 3600, time.time
    player = type("P", (), {"pressed": 0, "sources": {}, "places": {}})()
    found = {}
    try:
        for name, on, reader, idle, frames in (("not chosen", False, Reader(), 0., {"a": bytes(30)}), ("an hour", True, Reader(), 0., {"a": bytes(30)}), ("locked", True, Reader(locked=True), 0., {"a": bytes(30)}),
                                               ("off", True, Reader(), 0., None), ("nobody", True, Reader(moves=0), 300., {"a": bytes(30)}), ("unseen", True, Reader(trouble="Wayland"), 0., {"a": bytes([200, 0, 0] * 26)})):
            kept.forget()
            book, asked = diary.Diary(), 0
            for step in range(3600 * 5):
                now = step / 5
                time.time = lambda now=now: first + now
                player.pressed += step % 5 == 0
                book.step(now, on, idle, player, reader, frames)
                reader.want(book.looks and frames is not None, now)
                asked += book.looks and frames is not None
            rows = kept._read(next(iter(kept._files().values()))) if kept._files() else ()
            found[name] = len(rows), asked / 18000, rows
    finally:
        time.time = real
        kept.on = False
    hour = found["an hour"][2]
    check("diary", found["not chosen"][:2] == (0, 0) and 59 <= len(hour) <= 60 and set(hour["typed"][1:]) <= {59, 60, 61} and found["an hour"][1] < .02 and found["locked"][0] == 0
          and found["off"][0] >= 59 and (found["off"][2]["marks"] == kept.DARK).all() and found["off"][1] == 0 and found["nobody"][0] <= 1
          and found["unseen"][0] >= 59 and (found["unseen"][2]["marks"] == kept.LIGHTS).all() and (found["unseen"][2]["colors"][:, :, 0] > 150).all(),
          str({name: (count, f"{share:.2%}") for name, (count, share, _) in found.items()}) + f", {hour['typed'][1] if len(hour) > 1 else None} keys a minute")
    kept.forget()


def forget():
    folder = secrets.folder()
    kept.add(time.time(), np.zeros((13, 3)))
    kept.keep_being(kept.being())
    (folder / (kept.BEING + ".broken.123")).write_text("x")
    (folder / "lights.json").write_text("{}")
    before = kept.any_kept()
    kept.forget()
    left = sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())
    check("forget", before and left == ["lights.json"] and not kept.any_kept(), f"left: {left}")


def day(hue, count=600, typed=0, marks=0):
    """A day whose rows have the color hue(share of the day, number of the place)."""
    rows = np.zeros(count, kept.ROW)
    rows["minute"], rows["typed"], rows["marks"] = 240 + np.arange(count), typed, marks
    rows["colors"] = [[[round(255 * v) for v in colorsys.hsv_to_rgb(hue(i / count, k) % 1, 1, .9)] for k in range(13)] for i in range(count)]
    return rows


def hue_of(color):
    return colorsys.rgb_to_hsv(*color)[0]


def back():
    film = dream.Dream(STAGE, {1: day(lambda share, k: .8 * share)}, 1, 480., 1)
    start = film.seconds * sum(dream.PARTS[:2])
    long = film.seconds * dream.PARTS[2]
    ring = np.flatnonzero(film.shines == made.RING)
    times = np.linspace(start + 12, start + long - 12, 60)
    hues = [hue_of(film.film.at(np.full(len(film.spots), (t - start) / long), film.late, film.weights)[ring].mean(axis=0)) for t in times]
    steps = np.diff(hues)
    # at one moment: where a place is in the dream against the way from the monitor. Each row is as bright as its number here, so that its light says which one it is
    film.film.light[:] = np.arange(len(film.film.light))[:, None, None]
    piece = film.film.pieces[0]
    slope = (piece[0] - piece[1]) / (long / len(film.film.pieces))  # rows a second within a piece
    colors = film.film.at(np.full(len(film.spots), 7. / long + film.late.max()), film.late, film.weights)
    desk = np.flatnonzero(film.shines != made.DESK)
    a, b = desk[np.argmin(film.far[desk])], desk[np.argmax(film.far[desk])]
    behind, hand = (colors[a, 0] - colors[b, 0]) / slope, (film.far[b] - film.far[a]) / 420
    check("back", (steps < 1e-3).mean() == 1 and hues[0] > .5 > .2 > hues[-1] and abs(behind - hand) < .15, f"from {hues[0]:.2f} to {hues[-1]:.2f} of the circle, never forward; {film.far[b] - film.far[a]:.0f} mm nearer is {behind:.2f} s behind, by hand {hand:.2f}")


def made_day(seed):
    """Five to eight things that somebody does in a day, each with a few colors of its own."""
    dice, rows = np.random.default_rng(seed), np.zeros(600, kept.ROW)
    rows["minute"] = 200 + np.arange(600)
    edges = np.concatenate([[0], np.sort(dice.choice(np.arange(40, 560), int(dice.integers(4, 8)), replace=False)), [600]])
    for a, b in zip(edges, edges[1:]):
        hues, gray = dice.random(3), dice.random() < .35
        colors = np.array([colorsys.hsv_to_rgb(hues[int(dice.integers(3))], .08 if gray else dice.uniform(.5, 1), dice.uniform(.3, 1)) for _ in range(13)])
        rows["colors"][a:b] = np.clip(255 * colors[None] * dice.uniform(.7, 1, (b - a, 13, 1)), 0, 255)
        rows["typed"][a:b] = dice.integers(0, 120)
    return rows


def own():
    right = 0
    grid = lambda light: np.histogramdd(np.clip(light.reshape(-1, 3) / np.maximum(light.reshape(-1, 3).max(axis=1, keepdims=True), 1e-6), 0, 1), bins=4, range=[(0, 1)] * 3)[0]  # noqa: E731
    for n in range(20):
        days = [made_day(100 * n + k) for k in range(4)]
        older = {k: made_day(5000 + 10 * n + k) for k in range(1, 4)}
        film = dream.Dream(STAGE, {**older, 9: days[0]}, 9, 480., n)
        shown = np.concatenate([film.light(t) for t in np.arange(0, 480 * .84, 1.5)])
        shown = shown[shown.max(axis=1) > .05]
        seen_ = grid(shown) / len(shown)
        apart = [np.abs(seen_ - grid(light) / light[..., 0].size).sum() for light in map(dream.dreamt, days)]
        right += int(np.argmin(apart)) == 0
    check("own", right >= 15, f"its own day of four {right} times of 20")


def showing(values=None, reads=None, clock=NIGHT, base=True):
    """(player, engine, a function that goes on in time)."""
    player, engine = place.playing(*[{"pattern": "map", "background": 0x202020}] * base, {"pattern": "dream", **(values or {})})
    now = [0.]
    dream.Show.clock = staticmethod(lambda: clock + now[0])

    def go(seconds, idle, step=.5, each=None):
        """idle: of the first moment, None while somebody is there."""
        end = now[0] + seconds
        began = now[0]
        while now[0] < end:
            now[0] += step
            frame = player.frames(now[0], 0. if idle is None else idle + now[0] - began, screen=lambda: reads and reads(now[0]))
            if each:
                each(now[0], frame)
        return frame
    player.frames(0., 0., screen=lambda: None)
    return player, engine, go, next(iter(engine._made.values()))[1]


def begins():
    kept.forget()
    _, _, go, show = showing()
    go(599, 0.)
    early = show.awake
    go(11, 599.)
    late = show.awake
    go(520, 610.)
    after = show.awake, show.over
    go(7200, 1130.)
    once = show.awake
    go(5, None)
    go(620, 0.)
    soon = show.awake
    go(3 * 3600, None)
    go(620, 0.)
    again = show.awake
    _, _, go, noon = showing(clock=datetime.datetime(2026, 6, 21, 12, 0).timestamp())
    go(1200, 0.)
    _, _, go, film = showing(reads=lambda now: seen(int(now * 4), 1))
    go(1500, 0.)
    _, _, go, still = showing(reads=lambda now: seen(1))
    go(620, 0.)
    check("begins", not early and late and after == (False, True) and not once and not soon and again and not noon.awake and not film.awake and still.awake,
          f"after 599 s {early}, 610 s {late}, over {after}, again in the same rest {once}, after coming back {soon}, 3 hours later {again}, noon {noon.awake}, a film {film.awake}, a still picture {still.awake}")


def dim():
    _, _, go, show = showing()
    bright, ended = [], []
    go(604.5, 0.)
    since = show.begun

    def each(now, frame):
        values = np.concatenate([np.frombuffer(frame[d.id], np.uint8) for d in place.DEVICES])
        if show.begun is not None and now - since > 4:
            bright.append(values.max())
        elif show.over:
            ended.append((now - since, values.tobytes()))
    go(560, 604.5, each=each)
    top = float(pictures.linear(max(bright) / 255.))
    settled = {b for t, b in ended if t > 482}
    check("dim", top <= .121 and top > .05 and abs(ended[0][0] - 480) <= 1 and len(settled) == 1 and not any(settled.pop()), f"brightest {top:.3f}, over after {ended[0][0]:.1f} s, then {'dark' if ended else ''}")


def faint():
    days, today = dream.invented()
    one, show, strips = dream.Dream(STAGE, days, today, 480., 3), dream.Show(STAGE), np.array(STAGE.kinds) == "strip"
    show.real, show.idle = True, 700.
    show.tell({"lasts": 8, "after_rest": 10, "nights": 1, "dawn": 0, "light": .12}, [0xFFFFFF], 1.)
    show.dream, show.begun, show.group = one, 0., one.group
    meant = lit = 0
    for t in np.arange(5., 470., 2.):
        show.told = t
        wanted = one.light(t)[one.group][strips].max(axis=1) * .12 > 1 / 255
        meant, lit = meant + wanted.sum(), lit + (chair.LIGHT[np.round(255 * show.colors(t, False)[strips, :3]).astype(int)].max(axis=1) > 0)[wanted].sum()
    check("faint", lit / meant >= .95, f"{lit / meant:.0%} of {meant} give light")


def wakes():
    for how in ("key", "mouse"):
        player, _, go, show = showing()
        go(604.5 + 220, 0.)
        dreams = show.begun is not None
        hand = place.key(STAGE, "J")
        if how == "key":
            player.touch(tuple(hand))
        lights, far = [], np.linalg.norm(STAGE.spots - (hand if how == "key" else (0, 100, 0)), axis=1)

        def each(now, frame, lights=lights, show=show):
            lights.append(show.woke is not None and show._leaves(np.ones((len(show.dream.spots), 3)), now - show.woke)[0][show.group].max(axis=1) if show.dream else np.zeros(len(far)))
        frame = go(3.2, None, step=.05, each=each)
        lights = np.array(lights)
        gone = np.array([np.argmax(lights[:, i] < .5) for i in range(len(far))])
        outer, inner = gone[far > np.quantile(far, .8)].mean(), gone[(far < 300) & (far > 80)].mean()
        base = all(set(frame[d.id]) <= {0, 0x20} and 0x20 in frame[d.id] for d in place.DEVICES)
        check("wakes", dreams and outer < inner and base and show.begun is None, f"{how}: the far ones go after {outer * .05:.1f} s, the near ones after {inner * .05:.1f}; below shows again: {base}")


def dawn():
    film = {east: dream.Dream(STAGE, *dream.invented(), 480., 1, east) for east in (117., 63.)}
    light = film[117.].dawn(-6.)
    ring = film[117.].shines == made.RING
    z = film[117.].spots[:, 2]
    high, low = light[ring & (z > np.quantile(z[ring], .8))].mean(axis=0), light[(film[117.].shines == made.WALL)].mean(axis=0)
    wall = np.flatnonzero(film[117.].shines != made.DESK)
    side = {east: float(one.spots[wall[np.argmax(one.dawn(1.)[wall] @ (.2, .7, .1))]][0]) for east, one in film.items()}
    check("dawn", high[2] > high[0] and low[0] > 2 * low[2] and side[117.] > 50 and side[63.] < -50, f"above {np.round(high, 3)}, at the horizon {np.round(low, 3)}; the sun at x = {side[117.]:.0f} mm in December, {side[63.]:.0f} in June")


def areas():
    film = dream.Dream(STAGE, *dream.invented(), 480., 3)
    most, ids = {}, np.array(STAGE.ids)
    for t in np.arange(0, 480, 1.7):
        light = film.light(t)[film.group]
        for device in (place.DESK, place.RING):
            most[device.id] = max(most.get(device.id, 0), 1 + int((np.diff(light[ids == device.id], axis=0) != 0).any(axis=1).sum()))
    check("areas", max(most.values()) <= 13, str(most))


def flash():
    import engine_check
    worst = {}
    for name, rows in (("a made day", dream.invented()[0][1]), ("typing and music", day(lambda share, k: 9 * share + k / 13, typed=255, marks=kept.MUSIC))):
        film = dream.Dream(STAGE, {1: rows}, 1, 60., 2)
        frames = np.array([255 * pictures.encoded(np.clip(film.light(i / 60), 0, 1))[film.group] for i in range(3600)]).round().astype(np.uint8)
        ids = np.array(STAGE.ids)
        worst[name] = max(max(engine_check.flashes(frames[:, some], 60)) for some in (slice(None), ids == place.KEYS.id, ids == place.DESK.id, ids == place.RING.id))
    check("flash", max(worst.values()) <= 3, str(worst))


def service():
    from v4.core.store import Store
    from v4.devices import hub
    from v4.devices.base import Light
    from v4.service import loop
    given, idle = [], [0.]

    class Lamp(Light):
        device, fps = place.KEYS, 60

        def draw(self, frame):
            given.append((time.monotonic(), max(frame)))

        def release(self):
            pass
    hub._load = lambda: {"made up": lambda known, options: [] if Lamp.device.id in known else [Lamp()]}
    loop.focus.watch, loop.inputs.idle_reader = (lambda: (lambda: "", None)), lambda: lambda: idle[0]
    store = Store()

    def change(data):
        data["app"].update(idle_minutes=1, remember=True)
        for look in data["looks"]:
            look.update(tempo=4., layers=[{"id": 1, "pattern": "map", "background": 0x808080}, {"id": 2, "pattern": "dream", "lasts": 1, "after_rest": 1, "nights": 1, "light": 1.}])
    with store.edit("dream", chosen=True) as data:
        change(data)
    dream.Show.clock = staticmethod(time.time)
    one = loop.Service()
    said = []
    begun = time.monotonic()
    while time.monotonic() - begun < 27:
        t = time.monotonic() - begun
        idle[0] = 0. if t < 2 else 58 + t
        one.step()
        said.append((t, one.asleep, one.engine.shows("awake"), given[-1][1] if given else 0))
        time.sleep(1 / 60)
    dreams = [t for t, _, awake, _ in said if awake]
    lit = [level for t, asleep, awake, level in said if awake and dreams[0] + 1 < t < dreams[0] + 13]
    dark = [level for t, asleep, _, level in said if t > dreams[-1] + 1] if dreams else [1]
    slept = any(asleep for t, asleep, *_ in said if dreams and dreams[0] + .5 < t < dreams[-1])
    check("service", dreams and 14 < dreams[-1] - dreams[0] < 16 and not slept and np.mean(np.array(lit) > 0) > .95 and dark and max(dark) == 0 and said[-1][1],
          f"it dreams from {dreams[0] if dreams else 0:.1f} to {dreams[-1] if dreams else 0:.1f} s and is lit in {np.mean(np.array(lit) > 0):.0%} of that; after it the lights are off: {said[-1][1]}")
    one.release()
    read, real = [], kept.days
    kept.on, kept.days = True, lambda: read.append(1) or {}
    try:
        small = native.Engine([place.KEYS])
        for i in range(10):
            small.render({"pattern": "dream"}, i / 10)
    finally:
        kept.on, kept.days = False, real
    check("service", not read and next(iter(small._made.values()))[1].dream is not None, f"the window's picture read the days {len(read)} times")
    kept.forget()


def white():
    """From what the screen or the lights showed over the file of the day to the wall."""
    strip, keys = place.DESK, place.KEYS
    full = bytes([255] * 3 * strip.columns)
    lit = bytes(np.tile(np.round(255 * pictures.encoded(np.array((.8431, 1., .5038)))).astype(np.uint8), strip.columns))   # by hand: the amounts of .30, .55 and .15 LEDs that make D65
    player = type("P", (), {"pressed": 0, "sources": {}, "places": {strip.id: (strip, ()), keys.id: (keys, ())}})()
    monitor = screen.Monitor(0, 0, 1920, 1080, 597, 336)
    cells = monitor.grid[0] * monitor.grid[1] * 4
    page = type("R", (), {"seen": screen.Seen((monitor,), (b"\xff" * cells,), 0., 1), "trouble": ""})()
    blind, real, said, good = type("R", (), {"seen": None, "trouble": "Wayland"})(), dream.daylight, [], True
    dream.daylight = lambda hour: np.ones((*np.shape(hour), 3))
    try:
        for name, reader, frames in (("a white page", page, {strip.id: full}), ("a strip that shows white", blind, {strip.id: lit}), ("white keys", blind, {keys.id: bytes([255] * 3 * keys.rows * keys.columns)})):
            kept.forget()
            book = diary.Diary()
            for now in (0., 5.):
                book.step(now, True, 0., player, reader, frames)
            rows = kept.days()[kept.today()]
            row = rows["colors"][0].astype(int)
            one = dream.Dream(STAGE, {1: np.repeat(rows, 60)}, 1, 480., 3)
            show = dream.Show(STAGE)
            show.real, show.idle = True, 700.
            show.tell({"lasts": 8, "after_rest": 10, "nights": 1, "dawn": 0, "light": 1.}, [0xFFFFFF], 1.)
            show.dream, show.begun, show.group, show.told = one, 0., one.group, 200.
            found = [chair.off_white(show.colors(t, False)[np.array(STAGE.kinds) == "strip", :3]) for t in np.arange(200., 260., 2.)]
            count, far = sum(n for n, _ in found), max((f for n, f in found if n), default=9.)
            good &= int(np.ptp(row, axis=1).max()) <= 3 and row.max() > 180 and count > 100 and far < .005
            said.append(f"{name}: kept {row[0].tolist()}, on the wall {far:.4f} off ({count} lights)")
    finally:
        dream.daylight, kept.on = real, False
        kept.forget()
    check("white", good, "; ".join(said))


def time_():
    film = dream.Dream(STAGE, *dream.invented(), 480., 3)
    spent = []
    for t in np.arange(0, 480, .4):
        begun = time.process_time_ns()
        film.light(t)
        spent.append(time.process_time_ns() - begun)
    check("time", np.mean(spent) / 1e6 < 3, f"{np.mean(spent) / 1e6:.2f} ms")


PARTS = {f.__name__.rstrip("_"): f for f in (sun_, file, damaged, thirteen, diary_, forget, back, own, begins, dim, faint, wakes, dawn, areas, flash, service, white, time_)}
if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        PARTS[name]()
    print("FAILED: " + ", ".join(dict.fromkeys(failed)) if failed else "all passed")
    sys.exit(bool(failed))
