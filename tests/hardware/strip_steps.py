#!/usr/bin/env python3
"""Small steps on the SP548E strip that its user judges by eye, with V4 Lighting closed:  python3 tests/hardware/strip_steps.py [minutes]

Over and over, always a single region that moves on by one region a step:
  red     each step waits until the controller has confirmed the one before, about 11 a second
  green   one step for each turn of the Bluetooth link, sent just after the last turn, about 22 a second
  blue    30 steps a second, as the app sends them, whatever the link does
and then for 10 s the first ten regions red and the last ten blue. The question for each color: does it leave out regions?

    python3 tests/hardware/strip_steps.py soft [minutes]
    python3 tests/hardware/strip_steps.py three [minutes]
Regions 6, 30 and 50 (from 1), white: they go on one after the other, 2 s apart, stay for 6 s, go off one after the other, and all is
dark for 3 s. "told" as below, for each of these steps.

    python3 tests/hardware/strip_steps.py one [minutes]
The smallest unit that the controller can light, alone and white in the middle of the strip for 20 s; then for 12 s the first unit blue,
the last one green and any unit after it red. "told": the controller itself tells the same table. How long the unit is, only its user sees.

A soft dot (soft) that fades from region to region, green at 10 regions a second (0.5 m/s) and blue at 20, one picture for each turn of the
link. The rhythm of the link is measured anew before each round, so the same dot shows what a faster link changes.

Measured first, without any change of the light, criteria written before the first run:
  link    the times at which 60 confirmed messages end lie on one grid: 9 of 10 within 5 ms of a multiple of one period from 7.5 to
          100 ms; else "just after the last turn" has no meaning and green is not shown
  sent    red, green and blue: no error, and no step more than 15 ms late in 9 of 10. This says nothing about what the strip shows"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.devices.network import banlanx, store  # noqa: E402
from v4.devices.network.banlanx import BRIGHTNESS, CUSTOM, MODE, PIECES, POWER, QUERY, SPEED, runs  # noqa: E402


def smallest(count):
    """Two pictures: a single unit in the middle, white, all others dark; and the first unit blue, the last that we count on green,
    whatever comes after it red. Red anywhere means that the strip has more units than we think, so each is shorter."""
    return table(count, {count // 2: (255, 255, 255)}), table(count + 140, {0: (0, 0, 255), count - 1: (0, 255, 0), **{n: (255, 0, 0) for n in range(count, count + 140)}})


def soft(count, at, color):
    """A dot of light in the middle of region `at`, which may lie between two. The strip gives light in proportion to the numbers."""
    return table(count, {n: tuple(round(v * max(0., 1 - abs(n - at) / 1.5)) for v in color) for n in range(count) if abs(n - at) < 1.5})


def hold(strip, picture, seconds):
    """Sent again each second, before the controller's memory would store it."""
    for _ in range(round(seconds)):
        strip.send(PIECES, 1, *picture)
        time.sleep(.9)
    return strip.state()["pieces"] == picture


def grid(times):
    """(period, phase, how far the worst of the best nine tenths is off) of the grid that fits these times, in seconds."""
    def off(period, phase):
        return sorted(abs((t - phase + period / 2) % period - period / 2) for t in times)[int(.9 * len(times)) - 1]
    best = None
    for units in range(80, 5, -1):  # the link knows only multiples of 1.25 ms; the longest that fits is the real one, not a part of it
        period = units * .00125
        phase = min(times, key=lambda t: off(period, t))
        if off(period, phase) <= .005 and period > .03:
            return period, phase, off(period, phase)
        best = min(best or (1, 0, 1), (period, phase, off(period, phase)), key=lambda x: x[2] / x[0])
    return best


def table(count, colors):  # {region from 0: color}
    return runs([colors.get(n, (0, 0, 0)) for n in range(count)])


def three(count):
    """[(name, table, seconds)]"""
    steps = [((6,), 2), ((6, 30), 2), ((6, 30, 50), 6), ((30, 50), 2), ((50,), 2), ((), 3)]
    return [(" ".join(map(str, on)) or "none", table(count, {n - 1: (255, 255, 255) for n in on}), seconds) for on, seconds in steps]


def main(minutes, smooth=False, one=False, some=False):
    entry = next(e for e in store.lights() if e["family"] == "banlanx")
    count = round(entry["length"] / entry["spacing"])
    strip = banlanx.Controller(entry["address"])
    before = strip.state()
    try:
        end, one = time.monotonic() + 60 * minutes, one or some
        while one and time.monotonic() < end:
            strip.send(POWER, 1)
            strip.send(BRIGHTNESS, 0, 255)
            for name, picture, seconds in three(count) if some else zip(("one unit", "both ends"), smallest(count), (20, 12)):
                print("PASS" if hold(strip, picture, seconds) else "FAIL", " told  ", name, flush=True)
        if one:
            return

        def turns(number=60):
            times = []
            for _ in range(number):
                strip.send(QUERY, 1)
                times.append(time.monotonic())
                time.sleep(.013)
                while strip.link.receive(0) is not None:
                    pass
            time.sleep(.3)
            while strip.link.receive(0) is not None:
                pass
            return times
        period, phase, off = grid(turns())
        steady = off <= .005
        print("PASS" if steady else "FAIL", f" link   a turn each {1000 * period:.2f} ms, {1000 * off:.1f} ms off at most in 9 of 10", flush=True)
        strip.send(POWER, 1)
        strip.send(BRIGHTNESS, 0, 255)

        def run(name, color, step, start, aligned=False):
            late = []
            for n in range(count):
                if step:
                    due = start + n * step
                    time.sleep(max(0, due - time.monotonic()))
                    late.append(time.monotonic() - due)
                    strip.link.send(banlanx.message(PIECES, 1, *table(count, {n: color})), sure=False)
                else:
                    strip.send(PIECES, 1, *table(count, {n: color}))
            strip.send(PIECES, 1, *table(count, {}))
            good = not late or sorted(late)[int(.9 * len(late))] < .015
            print("PASS" if good else "FAIL", f" sent   {name}", f"9 of 10 at most {1000 * sorted(late)[int(.9 * len(late))]:.0f} ms late" if late else "", flush=True)
            time.sleep(1.2)
        end = time.monotonic() + 60 * minutes
        while smooth and time.monotonic() < end:
            strip.send(PIECES, 1, *table(count, {}))
            period, _, off = grid(turns(30))
            told = []
            for name, color, speed in (("green", (0, 255, 0), 10), ("blue", (0, 0, 255), 20)) * 2:
                start, late, n = time.monotonic() + .005, [], 0
                while (at := n * period * speed) < count + 1:
                    time.sleep(max(0, start + n * period - time.monotonic()))
                    late.append(time.monotonic() - start - n * period)
                    strip.link.send(banlanx.message(PIECES, 1, *soft(count, at - 1, color)), sure=False)
                    n += 1
                strip.send(PIECES, 1, *table(count, {}))
                told.append(f"{name} {len(late)} pictures, 9 of 10 at most {1000 * sorted(late)[int(.9 * len(late))]:.0f} ms late")
                time.sleep(1)
            print(f"a turn each {1000 * period:.2f} ms ({1000 * off:.1f} ms off): " + "; ".join(told[:2]), flush=True)
        while not smooth and time.monotonic() < end:
            for _ in range(2):
                run("red", (255, 0, 0), 0, 0)
            for _ in range(2 if steady else 0):
                strip.send(PIECES, 1, *table(count, {}))
                now = time.monotonic()  # this one has just been confirmed, so a turn is just over
                run("green", (0, 255, 0), period, now + .005)
            for _ in range(2):
                run("blue", (0, 0, 255), 1 / 30, time.monotonic())
            for _ in range(10):
                strip.send(PIECES, 1, *table(count, {**{n: (255, 0, 0) for n in range(10)}, **{n: (0, 0, 255) for n in range(count - 10, count)}}))
                time.sleep(.9)  # sent again before its memory would store it
            strip.send(PIECES, 1, *table(count, {}))
            time.sleep(1.2)
    except KeyboardInterrupt:
        pass
    finally:
        strip.send(PIECES, 1, *before["pieces"])
        strip.known = before["mode"], before["effect"]
        if before["mode"] != CUSTOM:
            strip.send(MODE, before["mode"], before["effect"])
        strip.send(BRIGHTNESS, 0, before["brightness"])
        strip.send(SPEED, before["speed"])
        strip.send(POWER, before["power"])
        time.sleep(.3)
        after = strip.state()
        print("PASS" if all(after[k] == before[k] for k in ("pieces", "mode", "effect", "power", "speed", "brightness")) else "FAIL", " restored", flush=True)
        strip.close()


if __name__ == "__main__":
    words = [word for word in sys.argv[1:] if word not in ("soft", "one", "three")]
    main(float(words[0]) if words else 5, "soft" in sys.argv, "one" in sys.argv, "three" in sys.argv)
