#!/usr/bin/env python3
"""Checks how the app uses the program that makes a Bluetooth connection faster:  python3 tests/light_link_check.py

The strip, BlueZ and the clock are those of strip_same_check.py, pkexec and the program are stand-ins that note how they were started.
No Bluetooth and no real pkexec is touched. The program itself is checked by native/light_link_check.sh, its setup by start_check.py.

Pass criteria, written before the first run:
  once      each new connection of a light with moving pieces starts it once, over 500 pictures, as "pkexec --disable-internal-agent PROGRAM", with the
            address in the standard input and nowhere else. A picture never waits for it, and the messages to the strip are the same with it and without
  missing   without the program: nothing starts, one line in the log, the service hears that it could be better. Once it is there, a connection that is open gets it
  fails     refused by polkit, by the light, by the program, crashed, nonsense, or no pkexec: one line in the log, without the address, the light goes on, one start
  broken    the connection ends 5 s after it was made faster: the light is remembered, comes back, and is not made faster again, also after a restart of
            the app. Nobody is told that it could be better. It is forgotten when the light is added again. A light that was removed meanwhile stays removed
  innocent  the connection ends 5 s after a refusal, or 60 s after it was made faster: not remembered, and the next connection asks again
  rate      45 ms between two turns give 24 pictures a second and 15 ms give 73, as show() has it: 1.1 of the turns. It is measured again
            each 15 s while the picture moves, so it may take that long
  others    ELK and SP6xx lights and the first question to a strip that is added ask for nothing
"""
import logging
import os
import sys

import strip_same_check as same
from strip_same_check import bluetooth, clock, manage, network, store, strip

from v4.devices.network import elk
from v4.system import setup

ADDRESS = "AA:BB:CC:12:34:56"
folder = same.Path(same.folder.name)
log, program, notes = [], folder / "light-link", folder / "started"
bad = []
setup.LINK = program
os.environ.update(PATH=f"{folder}:{os.environ['PATH']}", NOTES=str(notes))
(folder / "pkexec").write_text("""#!/bin/sh
echo "$* < $(cat)" >>"$NOTES"
. "$NOTES.does"
""")
logging.getLogger().addHandler(type("Keep", (logging.Handler,), {"emit": lambda self, record: log.append(record.getMessage())})())
logging.getLogger().setLevel(logging.INFO)
bluetooth._call = same.call


def check(name, ok, detail=""):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)


def begin(does="echo '{\"interval\": 15.00}'", there=True):
    """A strip with pieces that was just added, and what the program will do."""
    network._running.clear()
    for link in list(bluetooth._links):  # of the part before
        link.close()
    notes.unlink(missing_ok=True)
    (folder / "started.does").write_text(does + "\n")
    (folder / "pkexec").chmod(0o755)
    program.unlink(missing_ok=True)
    if there:
        program.touch()
    strip.there, strip.table = True, (6, 255, 0, 0, 6, 0, 255, 0) + (0,) * 48
    same.heard[0] = False
    number = same.banlanx.nearby(3)[0]["address"]
    store.remove(number)
    manage.add("banlanx", number)
    del log[:], same.lines[:]
    return number


def light_of(number):
    return network.find(set(), {})[0]


def draw(light, count):
    """What the service does: a picture, and then a look at the connections."""
    for n in range(count):
        start = clock[0]
        light.draw(bytes((n * 5 % 256, 90, 0)) * (light.device.rows * light.device.columns))
        wants.append(bluetooth.hurry())
        clock[0] = max(clock[0], start + 1 / light.fps)
        settle(light)


wants = []


def settle(light):
    if light.link and light.link.hurrying:
        light.link.hurrying.join()


def started():
    return notes.read_text().splitlines() if notes.exists() else []


def messages():
    return [line.split(" ", 1)[1] for line in same.lines if " WriteValue " in line]


def end(light):
    """The connection breaks off, and the strip can be reached again after a while."""
    strip.there, strip.until = False, 0.
    draw(light, 30)
    strip.there = True


def once():
    begin(there=False)
    light = light_of(None)
    draw(light, 500)
    without = messages()
    number = begin("sleep 1\necho '{\"interval\": 15.00}'")
    light = light_of(number)
    light.draw(bytes(3 * light.device.rows * light.device.columns))
    bluetooth.hurry()
    going = light.link.hurrying.is_alive()
    settle(light)
    begin()
    light = light_of(None)
    draw(light, 500)
    got = started()
    check("once", got == [f"--disable-internal-agent {program} < {ADDRESS}"], [line.replace(ADDRESS, "(address)") for line in got])
    check("once", going, "hurry() was back while the program still ran")
    check("once", messages() == without and len(without) > 100, f"{len(without)} messages without it, {len(messages())} with it")
    check("once", log.count("Bluetooth: 15.0 ms between two turns") == 1 and not any(ADDRESS in line for line in log), log)
    clock[0] += 60
    end(light)
    draw(light, 400)
    check("once", light.online and len(started()) == 2, f"{light.state}, {len(started())} starts for 2 connections")


def missing():
    begin(there=False)
    light = light_of(None)
    del wants[:]
    draw(light, 50)
    said = sum("not installed" in line for line in log)
    check("missing", light.online and all(wants) and not started() and said == 1, f"told {sum(wants)} of {len(wants)} times, {len(started())} starts, {said} line in the log")
    program.touch()
    del wants[:]
    draw(light, 50)
    check("missing", not any(wants) and len(started()) == 1, f"after setup told {sum(wants)} times, {len(started())} start")


def fails():
    for name, does, word in (("polkit", "echo 'Error executing command as another user: Not authorized' >&2; exit 127", "Not authorized"),
                             ("the light", "echo '{\"refused\": 59}'; exit 6", "refused with error 59"), ("the program", "echo 'too often in one minute' >&2; exit 3", "too often"),
                             ("crash", "kill -9 $$", "exit code -9"), ("nonsense", "echo '[7'", "JSONDecodeError"), ("another nonsense", "echo '[7]'", "TypeError"),
                             ("the address", f"echo 'no {ADDRESS} here' >&2; exit 4", "no ... here"), ("no pkexec", None, "PermissionError")):
        begin(does or "")
        if does is None:
            (folder / "pkexec").chmod(0o644)
            os.environ["PATH"], path = str(folder), os.environ["PATH"]
        light = light_of(None)
        draw(light, 200)
        if does is None:
            os.environ["PATH"] = path
        told = [line for line in log if line.startswith("Bluetooth: ")]
        check("fails", light.online and light.state == "Lit" and len(told) == 1 and word in told[0] and ADDRESS not in " ".join(log) and len(started()) == (does is not None), f"{name}: {told}")


def saved(number):
    return next((entry.get("gentle") for entry in store.lights() if entry["id"] == number), "removed")


def broken():
    number = begin()
    light = light_of(number)
    draw(light, 60)
    light.link.faster = clock[0] - 5
    end(light)
    check("broken", saved(number) is True and any("stays slow" in line for line in log), log[-3:])
    network.find({number}, {})
    del wants[:]
    draw(light, 400)
    check("broken", light.online and light.state == "Lit" and not light.gone and len(started()) == 1 and not any(wants), f"back: {light.state}, {len(started())} start, told {sum(wants)} times")
    network._running.clear()
    light = light_of(number)
    program.unlink()
    draw(light, 100)
    check("broken", light.online and not any(wants) and len(started()) == 1, "after a restart")
    program.touch()
    network._running.clear()
    same.heard[0] = False
    manage.add("banlanx", number)
    light = light_of(number)
    draw(light, 100)
    check("broken", saved(number) is None and light.online and len(started()) == 2, "added again it is asked again")
    light.link.faster = clock[0] - 5
    store.remove(number)
    end(light)
    check("broken", saved(number) == "removed", "one that was removed stays removed")


def innocent():
    for name, does, ago in ("refused", "echo '{\"refused\": 59}'; exit 6", None), ("a minute", "echo '{\"interval\": 15.00}'", 60):
        number = begin(does)
        light = light_of(number)
        draw(light, 60)
        if ago:
            light.link.faster = clock[0] - ago
        end(light)
        draw(light, 400)
        check("innocent", saved(number) is None and light.online and len(started()) == 2, f"{name}: {len(started())} starts for 2 connections, remembered: {saved(number)}")


def rate():
    begin()
    light = light_of(None)
    real, turn = same.call, [.045]

    def call(path, interface, method, values="()", **more):
        before = clock[0]
        result = real(path, interface, method, values, **more)
        if method == "WriteValue" and "request" in values:
            clock[0] = before + 2 * turn[0]
        return result
    bluetooth._call = call
    draw(light, 1000)
    slow, turn[0] = light.rate, .015
    draw(light, 1000)
    bluetooth._call = real
    check("rate", round(slow) == 24 and round(light.rate) == 73, f"{slow:.1f} and {light.rate:.1f} pictures a second")


def others():
    number = begin(there=False)
    del wants[:]
    same.heard[0] = False
    manage.add("banlanx", number)
    wants.append(bluetooth.hurry())
    link = bluetooth.Link(ADDRESS, "ffe1")
    wants.append(bluetooth.hurry())
    link.close()
    source = "".join((same.ROOT / f"v4/devices/network/{name}.py").read_text() for name in ("elk", "sp6xx"))
    check("others", not any(wants) and not started() and "fast=" not in source and elk.Light.link is None, "nothing asked for")


if __name__ == "__main__":
    for part in once, missing, fails, broken, innocent, rate, others:
        part()
    print("Light link check: " + ("FAIL" if bad else "PASS"))
    sys.exit(bool(bad))
