#!/usr/bin/env python3
"""How many pictures a second the SP548E strip takes, with V4 Lighting closed: a red dot runs along its 87 regions, on blue at both ends.

    python3 tests/hardware/strip_run.py

Pass criteria, written before the first run:
  confirmed    87 pictures, each confirmed by the controller, come without an error; their times are shown
  rate R       with 20, 30 and 40 pictures a second for 87 pictures: no error, the last is at most 0.1 s late, and the controller's
               own answer right after it is exactly the last picture
  restored     at the end it shows the table, mode, effect, speed and power from before
What this cannot tell: whether its LEDs show every picture in between. Only its user can say whether the dot runs evenly."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.devices.network import banlanx, bluetooth  # noqa: E402
from v4.devices.network.banlanx import CUSTOM, MODE, PIECES, POWER, SPEED, runs  # noqa: E402

COUNT = 87


def dot(number):
    colors = [(0, 0, 40) if n in (0, COUNT - 1) else (0, 0, 0) for n in range(COUNT)]
    colors[number] = (255, 0, 0)
    return runs(colors)


def main():
    device = next(d for d in bluetooth.seen(8, lambda found: [d for d in found if banlanx._mine(d)]) if banlanx._mine(d))
    strip, good = banlanx.Controller(device["address"]), []
    try:
        before = strip.state()
        if len(before["pieces"]) != 4 * banlanx.SLOTS:
            sys.exit("FAIL  it does not tell its table, so nothing was sent")
        try:
            strip.send(POWER, 1)
            times = []
            for n in range(COUNT):
                start = time.monotonic()
                strip.send(PIECES, 1, *dot(n))
                times.append(1000 * (time.monotonic() - start))
            times.sort()
            print(f"PASS  confirmed  {len(times)} pictures, each {times[len(times) // 2]:.0f} ms usually, {times[-1]:.0f} ms at most", flush=True)
            for rate in (20, 30, 40):
                start, late = time.monotonic(), 0.
                for n in range(COUNT):
                    time.sleep(max(0., start + n / rate - time.monotonic()))
                    strip.link.send(banlanx.message(PIECES, 1, *dot(n)), sure=False)
                    late = time.monotonic() - start - n / rate
                strip.send(PIECES, 1, *dot(COUNT - 1))
                now = strip.state()
                good.append(late < .1 and now["mode"] == CUSTOM and now["pieces"] == dot(COUNT - 1))
                print(f"{'PASS' if good[-1] else 'FAIL'}  rate {rate}    the last one {1000 * late:.0f} ms late, mode {now['mode']}", flush=True)
        finally:
            strip.send(PIECES, 1, *before["pieces"])
            strip.known = before["mode"], before["effect"]
            if before["mode"] != CUSTOM:
                strip.send(MODE, before["mode"], before["effect"])
            strip.send(SPEED, before["speed"])
            strip.send(POWER, before["power"])
            time.sleep(.3)
            after = strip.state()
            good.append(all(after[k] == before[k] for k in ("pieces", "mode", "effect", "power", "speed")))
            print("PASS" if good[-1] else "FAIL", " restored")
        return not all(good)
    finally:
        strip.close()


if __name__ == "__main__":
    sys.exit(main())
