#!/usr/bin/env python3
"""Does the MSI M99 Pro store every color and effect in its memory? The mouse is unplugged once. Nothing is written to it,
this only asks "read" of the installed root program. It needs no terminal, and V4 Lighting can stay open.

    python3 tests/hardware/mouse_storage.py     then unplug the mouse for 5 seconds and plug it in again

Don't change the lighting from the start until the result is there.

Criteria, written before the first run. "Now" is what the mouse shows at the start, "first" what it had before our first
change. Both parts, color and effect, must say the same:
 as now      STORED      it kept what we sent without power, so changes wear its memory: never stream
 as first    NOT STORED  it lost what we sent: this memory does not take our changes
 all else    UNCLEAR     nothing changes, we go on as if it were stored
UNCLEAR too if now and first agree in a part, if the mouse was gone for less than 3 s (it may have kept its power), if a
write was counted in between, or if the answer came later after plugging in than the app waits before it writes (SOON), when the app may have written already.
What it can't show: a memory that is written only some minutes after a change, or never while colors keep changing.
Exit codes: 0 STORED, 3 NOT STORED, 4 UNCLEAR, 1 it could not be tried.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.devices.backends import msi_mouse  # noqa: E402
from v4.system import setup  # noqa: E402

GONE, SOON, PATIENCE = 3, msi_mouse.STILL, 900  # seconds: least time without power, the app's wait before it writes, for the owner


def say(text):
    print(f"{time.strftime('%H:%M:%S')}  {text}", flush=True)


def lighting(said):
    return said["color"], said["effect"]


def judge(now, first, found):
    same = [(part == kept, part == old) for part, kept, old in zip(found, now, first)]
    if all(kept for kept, _ in same):
        return "STORED", "It kept what we sent without power. Never stream colors to it"
    if all(old for _, old in same):
        return "NOT STORED", "It lost what we sent and has its old lighting"
    return "UNCLEAR", f"Color and effect are {' '.join(found)}: neither both ours nor both old"


def wait(there, seconds):
    """When the mouse was there, or not, for the first time, and the moment before that."""
    end, last = time.monotonic() + seconds, time.monotonic()
    while time.monotonic() < end:
        if bool(setup.mice()) == there:
            return time.monotonic(), last
        last = time.monotonic()
        time.sleep(.02)
    raise TimeoutError("The mouse was not " + ("plugged in again" if there else "unplugged"))


def run():
    before = msi_mouse.ask("read")[1]
    now, first = lighting(before), tuple(before.get("first", "").split())
    say(f"It shows {' '.join(now)}, and had {' '.join(first) or '(not known)'} before our first change")
    if len(first) != 2 or now[0] == first[0] or now[1] == first[1]:
        return "UNCLEAR", "Color and effect must both be ours and differ from the old ones. Choose another look, wait 10 s, start again"
    say("UNPLUG the mouse now. Wait 5 seconds, then plug it in again")
    gone, _ = wait(False, PATIENCE)
    say("It is unplugged")
    back, absent = wait(True, PATIENCE)
    while True:
        try:
            after = msi_mouse.ask("read")[1]
            break
        except OSError as error:  # it needs a moment
            if time.monotonic() > absent + SOON:
                return "UNCLEAR", f"It did not answer in time ({error.strerror})"
            time.sleep(.05)
    took = time.monotonic() - absent
    say(f"It was gone for {absent - gone:.1f} s and answered {took:.1f} s after plugging in: {' '.join(lighting(after))}")
    if absent - gone < GONE:
        return "UNCLEAR", f"It was gone for less than {GONE} s"
    if took >= SOON:
        return "UNCLEAR", "The answer came too late, the app may have written already"
    if after["left"] < before["left"]:
        return "UNCLEAR", "Something was written in between"
    return judge(now, first, lighting(after))


def main():
    try:
        verdict, why = run()
    except (OSError, TimeoutError) as error:
        say(f"Not tried: {error}")
        return 1
    say(f"{verdict}: {why}")
    return {"STORED": 0, "NOT STORED": 3}.get(verdict, 4)


if __name__ == "__main__":
    sys.exit(main())
