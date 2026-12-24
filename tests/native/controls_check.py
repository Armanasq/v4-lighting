#!/usr/bin/env python3
"""Checks v4/devices/controls.py and tests/hardware/real_device.py against the simulated devices.

It loads the real driver with tests/support/fake_hidraw.c in place of the kernel, in a private folder.
No real device can be reached: the driver only gets paths inside that folder.

Pass criteria, written before the first run:
 names     every effect and setting has a name, and the order in Python is the order in C: each one
           sends the command bytes OpenRazer documents for it
 requests  a message gives one answer with its id; bad ones are "invalid" and send nothing at all
 slider    of 200 quick brightness messages every one is answered, at most one per 50 ms is sent,
           and the last value is the one in the device
 errors    a device that refuses, ignores or leaves gives its own answer; leaving is an OSError
 pad       the mousepad has only the seven effects and the brightness OpenRazer lists
 bench     `real_device.py controls` passes on a good device with every setting as it was at the end,
           and stops before any change on one that refuses, and after the first one that is ignored.
           A keyboard that leaves for each new polling rate is waited for and ends at the old rate
"""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEVICES = {"hidraw7": (0x0287, 3), "hidraw3": (0x0C02, 0)}


def prepare(base):
    for node, (product, interface) in DEVICES.items():
        folder, place = base / "bus/usb" / node, f"usb-0000:00:14.0-6/input{interface}"
        (folder / "device").mkdir(parents=True)
        (folder / "device/uevent").write_text(f"HID_ID=0003:00001532:0000{product:04X}\nHID_PHYS={place}\n")
        (folder / "identity").write_text(f"1532 {product:04x} {place}")
        (folder / "node").touch()
        (folder / "sent").touch()
    (base / "bus/usb/x/y/input/input5").mkdir(parents=True)  # what inputs() in real_device.py looks for
    (base / "run").mkdir(mode=0o700)
    subprocess.run(["cc", "-shared", "-fPIC", "-o", base / "fake.so", ROOT / "tests/support/fake_hidraw.c", "-ldl"], check=True)
    return {**os.environ, "V4_HIDRAW": str(base / "bus/usb"), "LD_PRELOAD": str(base / "fake.so"), "V4_PAUSE": "0",
            "XDG_CACHE_HOME": str(base / "cache"), "XDG_RUNTIME_DIR": str(base / "run"), "PYTHONDONTWRITEBYTECODE": "1"}


def outside(base):
    """The part that starts everything again with the simulated kernel."""
    env, failed = prepare(base), False
    failed |= subprocess.run([sys.executable, __file__, "inside", str(base)], env=env).returncode != 0
    board, sent = base / "bus/usb/hidraw7", base / "bus/usb/hidraw7/sent"

    def bench(*arguments):
        sent.write_bytes(b"")
        result = subprocess.run([sys.executable, ROOT / "tests/hardware/real_device.py", *arguments], env=env, capture_output=True, text=True)
        data = sent.read_bytes()
        reports = [data[i:i + 90] for i in range(0, len(data), 90)]
        assert all(r[8] == 0 for r in reports), "a storage byte other than 0 was sent"
        changes = [r for r in reports if r[7] < 0x80]
        return result.returncode, result.stdout + result.stderr, changes
    steps = {}
    code, text, changes = bench("controls")
    rates = [i for i, r in enumerate(changes) if r[6:8] == b"\0\x40"]
    steps["passes"] = code == 0 and "Controls: PASS" in text and len({r[10] for r in changes if r[6:8] == b"\x0f\2"}) == 8
    steps["old values at the end"] = [[r for r in changes if r[6:8] == c][-1][10 if c[0] else 9] for c in (b"\x0f\4", b"\3\0", b"\3\2", b"\0\x40")] == [200, 0, 0, 8]
    steps["polling rate last"] = len(rates) == 2 and all(r[6:8] == b"\x0f\2" for r in changes[rates[-1] + 1:])
    if not all(steps.values()):
        print(text)
    code, text, changes = bench("read")
    steps["read changes nothing"] = code == 0 and "polling_rate   1000" in text and not changes
    (board / "deaf").touch()
    code, text, changes = bench("controls")
    steps["stops at the first ignored one"] = code == 1 and "STOP  keyboard ignored" in text and {r[6:8] for r in changes} == {b"\x0f\4", b"\x0f\2"}
    (board / "deaf").unlink()
    (board / "mute").touch()
    code, text, changes = bench("controls")
    steps["stops before any change"] = code == 1 and "STOP" in text and not changes
    (board / "mute").unlink()
    (board / "leaves").touch()
    stop = threading.Event()

    def plug_in_again():
        while not stop.wait(.3):
            (board / "gone").unlink(missing_ok=True)
    helper = threading.Thread(target=plug_in_again)
    helper.start()
    code, text, changes = bench("controls", "polling_rate")
    stop.set(), helper.join(), (board / "leaves").unlink()
    steps["survives a keyboard that leaves"] = code == 0 and text.count("the keyboard left") == 2 and [r[9] for r in changes if r[6:8] == b"\0\x40"] == [16, 8]
    if not steps["survives a keyboard that leaves"]:
        print(text)
    print(f"{'PASS' if all(steps.values()) else 'FAIL'}  bench     " + ", ".join(f"{k} {'ok' if v else 'WRONG'}" for k, v in steps.items()))
    failed |= not all(steps.values())
    print("Controls check:", "FAIL" if failed else "PASS")
    return failed


def inside(base):
    sys.path.insert(0, str(ROOT))
    from v4.devices import controls
    from v4.devices.outputs import Direct
    driver, failed = Direct.load(), False

    def check(name, ok, detail):
        nonlocal failed
        failed |= not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}")

    def connect(node):
        error = ctypes.c_int()
        device = driver.v4_open(str(base / "bus/usb" / node / "node").encode(), ctypes.byref(error))
        assert device, error.value
        return controls.Controls(driver, device, DEVICES[node][0])

    def reports(node="hidraw7"):
        data = (base / "bus/usb" / node / "sent").read_bytes()
        return [data[i:i + 90] for i in range(0, len(data), 90)]

    def finish(c, message):
        answers = c.request(message)
        while c.waiting:
            time.sleep(.005)
            answers += c.step()
        return answers
    board = connect("hidraw7")

    # The command bytes are written out here, from OpenRazer's razerchromacommon.c.
    wrong = []
    effects = {"none": 0, "static": 1, "spectrum": 3, "breathing_random": 2, "breathing_one": 2, "breathing_two": 2, "wave": 4,
               "wheel": 10, "reactive": 5, "starlight_random": 7, "starlight_one": 7, "starlight_two": 7}
    number_of_colors = {"static": 1, "breathing_one": 1, "breathing_two": 2, "reactive": 1, "starlight_one": 1, "starlight_two": 2}
    for name, number in effects.items():
        colors = [[1, 2, 3], [4, 5, 6]][:number_of_colors.get(name, 0)]
        option = 2 if name in ("wave", "wheel", "reactive") or "starlight" in name else 0
        answer = finish(board, {"id": name, "effect": name, "option": option, "colors": colors})
        last = reports()[-1]
        place = {"wave": 11, "wheel": 11}.get(name, 12)
        if (answer != [{"id": name, "error": None}] or last[6:8] != b"\x0f\2" or last[10] != number or last[13] != len(colors)
                or last[14:20] != bytes(sum(colors, [])).ljust(6, b"\0") or (option and last[place] != 2)):
            wrong.append(name)
    settings = {"brightness": (99, b"\x0f\4\0\5\x63"), "game_mode": (1, b"\3\0\0\x08\1"), "macro_light": (1, b"\3\0\0\7\1"),
                "macro_blink": (1, b"\3\2\0\7\1"), "polling_rate": (500, b"\0\x40\0\x10\0")}
    for name, (value, wanted) in settings.items():
        answer = finish(board, {"id": 1, "set": name, "value": value})
        if answer != [{"id": 1, "error": None, "value": value}] or reports()[-2][6:11] != wanted:
            wrong.append(name)
    seen = finish(board, {"id": 2, "read": True})
    same = seen == [{"id": 2, "error": None, "values": {name: value for name, (value, _) in settings.items()}}]
    check("names", not wrong and same and set(effects) == set(controls.EFFECTS) and set(settings) == set(controls.VALUES),
          "wrong: " + ", ".join(wrong) if wrong else f"12 effects, 5 settings, read back {seen[0].get('values')}")

    before = len(reports())
    bad = [None, 5, [], "brightness", {}, {"set": "brightness"}, {"set": "brightness", "value": 256}, {"set": "brightness", "value": -1},
           {"set": "brightness", "value": True}, {"set": "brightness", "value": 1.0}, {"set": "brightness", "value": "9"}, {"set": "firmware", "value": 1},
           {"set": ["brightness"], "value": 1}, {"set": "polling_rate", "value": 750}, {"set": "game_mode", "value": 2}, {"effect": "laser"},
           {"effect": "wave"}, {"effect": "wave", "option": 3}, {"effect": "static"}, {"effect": "static", "colors": [[1, 2]]},
           {"effect": "static", "colors": [[1, 2, 256]]}, {"effect": "static", "colors": "abc"}, {"effect": "none", "option": 1},
           {"effect": "none", "keep": "yes"}, {"effect": {}}, {"read": "yes"}]
    answers = [board.request(message) for message in bad]
    ok = all(len(a) == 1 and a[0]["error"] == "invalid" for a in answers) and not board.waiting
    json.dumps(answers)
    check("requests", ok and len(reports()) == before, f"{len(bad)} bad messages, {len(reports()) - before} reports sent")

    time.sleep(.06)
    answers, start, before = [], time.monotonic(), len(reports())
    for i in range(200):
        answers += board.request({"id": i, "set": "brightness", "value": i + 1})
        time.sleep(.001)
    while board.waiting:
        answers += board.step()
    took, writes = time.monotonic() - start, sum(r[6:8] == b"\x0f\4" for r in reports()[before:])
    ok = sorted(a["id"] for a in answers) == list(range(200)) and {a["error"] for a in answers} == {None, "replaced"}
    check("slider", ok and writes <= took / .05 + 1 and board.get("brightness") == 200, f"{writes} writes in {took * 1000:.0f} ms, the last one is in the device")

    folder, outcome = base / "bus/usb/hidraw7", {}
    for trouble in ("mute", "deaf"):
        time.sleep(.06)
        (folder / trouble).touch()
        outcome[trouble] = finish(board, {"id": 1, "set": "game_mode", "value": 0})[0]["error"]
        (folder / trouble).unlink()
    time.sleep(.06)
    (folder / "gone").touch()
    try:
        outcome["gone"] = finish(board, {"id": 1, "set": "game_mode", "value": 0})
    except OSError as error:
        outcome["gone"] = "OSError" if not board.waiting else "still waiting"
        assert error.errno
    (folder / "gone").unlink()
    check("errors", outcome == {"mute": "unsupported", "deaf": "ignored", "gone": "OSError"}, str(outcome))
    driver.v4_release(board.device), driver.v4_close(board.device)

    pad = connect("hidraw3")
    able, wanted = pad.abilities, {"none", "static", "spectrum", "breathing_random", "breathing_one", "breathing_two", "reactive"}
    ok = set(able["effects"]) == wanted and set(able["settings"]) == {"brightness"} and not able["settings"]["brightness"]["readable"]
    ok &= finish(pad, {"id": 1, "set": "brightness", "value": 90}) == [{"id": 1, "error": None, "value": 90}] and reports("hidraw3")[-1][6:11] == b"\x0f\4\0\0\x5a"
    ok &= pad.request({"id": 1, "effect": "wave", "option": 1})[0]["error"] == "invalid" and pad.read() == {"brightness": None}
    driver.v4_release(pad.device), driver.v4_close(pad.device)
    ok &= [r[6:11] for r in reports("hidraw3")[-2:]] == [b"\x0f\4\0\0\xff", b"\x0f\2\0\0\3"]
    check("pad", ok, "7 effects and brightness, put back to full")
    return failed


if __name__ == "__main__":
    if sys.argv[1:2] == ["inside"]:
        sys.exit(inside(Path(sys.argv[2])))
    with tempfile.TemporaryDirectory(prefix="v4controls-") as folder:
        sys.exit(outside(Path(folder)))
