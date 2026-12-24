#!/usr/bin/env python3
"""Lights single regions of the SP548E strip, one after the other, with V4 Lighting closed.

    python3 tests/hardware/strip_piece.py 50 6           each region (counted from 1 at the controller) white for 10 s, all twice
    python3 tests/hardware/strip_piece.py                check without the strip

Pass criteria, written before the first run:
  message   for region 50 the 63 bytes are, by hand: 53 63 00 01 00 39 01, then 31 00 00 00, 01 ff ff ff, 96 00 00 00 and zeros
  limits    effect 2, 151 chips and a table that is too short are refused
  told      after each message the controller's own answer shows mode 7 and exactly the table that was sent; else the test ends at once
  restored  at the end it shows the table, mode and effect from before
What the strip looks like, only its user can say."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.devices.network import banlanx, bluetooth  # noqa: E402
from v4.devices.network.banlanx import CUSTOM, MODE, PIECES, POWER, SPEED, runs  # noqa: E402


def only(number):
    return runs([(0, 0, 0)] * (number - 1) + [(255, 255, 255)])


def check():
    by_hand = bytes.fromhex("536300010039" "01" "31000000" "01ffffff" "96000000") + bytes(4 * 11)
    message = banlanx.message(PIECES, 1, *only(50))
    refused = 0
    for values in ((2, *only(50)), (1, 151, *only(50)[1:]), (1, *only(50)[:-1])):
        try:
            banlanx.message(PIECES, *values)
        except ValueError:
            refused += 1
    print("PASS" if message == by_hand and len(message) == 63 else "FAIL", " message ", message.hex(" ")[:60])
    print("PASS" if refused == 3 else "FAIL", " limits  ", refused, "of 3 refused")
    return not (message == by_hand and refused == 3)


def light(numbers):
    device = next(d for d in bluetooth.seen(8, lambda found: [d for d in found if banlanx._mine(d)]) if banlanx._mine(d))
    strip = banlanx.Controller(device["address"])
    try:
        before = strip.state()
        print("one message may have", strip.link.size - 3, "bytes; before: mode", before["mode"], "effect", before["effect"], "pieces", before["pieces"][:12], flush=True)
        if len(before["pieces"]) != 4 * banlanx.SLOTS:
            sys.exit("FAIL  told     it does not tell its table, so nothing was sent")
        good = True
        try:
            strip.send(POWER, 1)
            for number in numbers * 2:
                strip.send(PIECES, 1, *only(number))
                time.sleep(.3)
                now = strip.state()
                good = now["mode"] == CUSTOM and now["pieces"] == only(number)
                print(f"{'PASS' if good else 'FAIL'}  told      region {number}: mode {now['mode']}, pieces {now['pieces'][:12]}", flush=True)
                if not good:
                    break
                time.sleep(10)
        finally:
            strip.send(PIECES, 1, *before["pieces"])
            strip.known = before["mode"], before["effect"]
            if before["mode"] != CUSTOM:
                strip.send(MODE, before["mode"], before["effect"])
            strip.send(SPEED, before["speed"])
            strip.send(POWER, before["power"])
            time.sleep(.3)
            after = strip.state()
            same = all(after[k] == before[k] for k in ("pieces", "mode", "effect", "power", "speed"))
            print(f"{'PASS' if same else 'FAIL'}  restored  mode {after['mode']}, effect {after['effect']}")
        return not (good and same)
    finally:
        strip.close()


if __name__ == "__main__":
    sys.exit(light([int(n) for n in sys.argv[1:]]) if len(sys.argv) > 1 else check())
