#!/usr/bin/env python3
"""Does the SP548E store every color in its memory? Its power plug is pulled once in between. No question is asked, so
this also works without a terminal.

    python3 tests/hardware/strip_storage.py start     about 90 s. It prints at once when to pull the plug
    python3 tests/hardware/strip_storage.py after     when the strip has power again: reads it, says the result, gives it back

Add the strip in V4 Lighting first, then close the app (python3 v4lighting.py --quit) and the BanlanX app on the phone,
and leave both closed until "after" is done. It sends only what the app sends: on, one color for the whole strip, and
the question for its state.

 1  The strip is green for 30 s. Leave the plug in.
 2  Then it takes a new color every half second for 60 s, never green. Pull the plug in the time that was printed.
 3  Wait 5 s, plug it in again and run "after". That sends nothing before the strip has said which color it has.

Criteria, written before the first run. Only the color that the strip itself reports after the power cut counts:
 green             STEADY  it stores only a color that stays for a while. Changing colors are not stored: we may send faster
 as before 1       NEVER   it stored none of our colors: we may send faster
 a changing one    EACH    it stores colors while they change: we must not send faster, and should send less
 anything else     UNCLEAR no conclusion, nothing changes
UNCLEAR too if the strip did not report green before 2, or if the cut came before 20 changing colors or not at all.
What it can't show: a memory that is written only once in some minutes, or only when the connection ends properly.
"""
import colorsys
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.core import ipc  # noqa: E402
from v4.devices import network  # noqa: E402
from v4.devices.network import banlanx, net, store  # noqa: E402

GREEN, STEADY, EVERY, MOST, ENOUGH = (0, 255, 0), 30, .5, 120, 20
NOTES = ipc.RUNTIME / "strip-storage.json"  # from "start" to "after"


def say(text):
    print(f"{time.strftime('%H:%M:%S')}  {text}", flush=True)


def changing():
    """MOST different colors, none near green. Neighbors differ clearly, so the age of a stored one can be told."""
    hues = [(170 + 260 * (i * 37 % MOST) / MOST) % 360 / 360 for i in range(MOST)]  # from cyan over blue and red to yellow
    return [tuple(round(255 * v) for v in colorsys.hsv_to_rgb(hue, 1, 1)) for hue in hues]


def judge(found, before, sent):
    if found == GREEN:
        return "STEADY", "It stores only a color that stays. We may send faster"
    if found in sent:
        return "EACH", f"It stored changing color {sent.index(found) + 1} of {len(sent)}. We must not send faster, and should send less"
    if found == before:
        return "NEVER", "It has the color from before the test. We may send faster"
    return "UNCLEAR", f"It reports {found}, which is none of ours"


def start(lamp):
    """Green, then changing colors until the power is cut. Returns whether "after" can tell something."""
    NOTES.unlink(missing_ok=True)
    before = lamp.open()
    lamp.remember(before)
    lamp.online = True
    begin = time.time() + STEADY + 1
    first, last = (time.strftime("%H:%M:%S", time.localtime(begin + part * EVERY)) for part in (1.2 * ENOUGH, .9 * MOST))
    say(f"PULL THE PLUG between {first} and {last}. Not before: until then the strip must stay green, then change")
    say(f"The strip answers: firmware {before['firmware']}, color {tuple(before['color'])}")
    say(f"Its characteristic offers: {', '.join(getattr(lamp.controller.link, 'flags', [])) or 'not known'}")
    problem, sent = "The power was not cut in time", []
    try:
        lamp.show(bytes(GREEN))
        time.sleep(STEADY)
        now = tuple(lamp.controller.state()["color"])
        if now != GREEN:
            problem = f"The strip reports {now} instead of green"
        else:
            say("It reported green for the whole time. Now the colors change")
            for color in changing():
                if color == tuple(before["color"]):
                    continue  # else its return would have two meanings
                turn = time.monotonic()
                lamp.controller.send(banlanx.COLOR, *color, 255)  # as it is: show() would turn it from a screen color into light
                sent.append(color)
                if len(sent) == ENOUGH:
                    say("Pull the plug NOW")
                time.sleep(max(0, turn + EVERY - time.monotonic()))
    except net.TROUBLE as error:
        problem = "" if len(sent) >= ENOUGH else f"The connection ended too early ({type(error).__name__})"
    if problem:
        say(f"RESULT UNCLEAR: {problem}")
        lamp.release()
        return False
    lamp.shut()  # without giving back: nothing may be sent before "after" has read the strip
    with open(NOTES, "w", encoding="utf-8") as file:
        json.dump({"before": before["color"], "sent": sent}, file)
    say(f"The strip is gone after {len(sent)} changing colors. Wait 5 s, plug it in again, then run this with: after")
    return True


def after(lamp, seconds=60):
    """The verdict. Then the strip gets back what it showed before the test."""
    notes, end = json.loads(NOTES.read_text(encoding="utf-8")), time.monotonic() + seconds
    while True:
        try:
            found = lamp.open()  # asks for the state and sends nothing else
            break
        except net.TROUBLE:
            lamp.shut()
            if time.monotonic() > end:
                raise SystemExit("The strip can't be reached. Is it plugged in? Run this again: nothing was lost") from None
            time.sleep(1)
    verdict, why = judge(tuple(found["color"]), tuple(notes["before"]), [tuple(color) for color in notes["sent"]])
    say(f"The strip has the color {tuple(found['color'])}, mode {found['mode']}, power {found['power']}")
    say(f"RESULT {verdict}: {why}")
    lamp.online = True
    lamp.release()
    NOTES.unlink()
    return verdict


def main():
    if sys.argv[1:] not in (["start"], ["after"]):
        sys.exit(__doc__)
    lock = ipc.single_instance("Controller")
    if not lock:
        sys.exit("V4 Lighting is running. Close it first: python3 v4lighting.py --quit")
    entry = next((entry for entry in store.lights() if entry["family"] == "banlanx"), None)
    if not entry:
        sys.exit("Add the strip in V4 Lighting first")
    lamp = network.make(entry)
    if sys.argv[1] == "start":
        try:
            sys.exit(0 if start(lamp) else 1)
        except net.TROUBLE as error:
            sys.exit(f"The strip can't be reached ({type(error).__name__}). Is the phone app closed?")
    if not NOTES.exists():
        sys.exit("Run this with: start")
    after(lamp)


if __name__ == "__main__":
    main()
