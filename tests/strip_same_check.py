#!/usr/bin/env python3
"""Checks that a BanlanX SP548E still gets the same messages at the same moments:  python3 tests/strip_same_check.py

Someone lights a real one with this code, so work on other Bluetooth lights must not change a byte or a millisecond for it.
The whole way is recorded: banlanx.py, light.py and bluetooth.py down to the calls to BlueZ, which is simulated here, as is the clock. So
two runs of the same code are equal to the last digit. No Bluetooth is touched.

Pass criterion: every call, with its bytes and its time, is the one of commit c5890f7, but for one question to BlueZ before each connection since 53d2e5f, which moves what follows by 1 ms. support/strip_recording.txt has the number of
calls and a hash of them for each part. To see what differs, print them for both versions, each a copy of the app:
    V4_APP=<folder> python3 tests/strip_same_check.py --print
After a change that is meant to change them:  python3 tests/strip_same_check.py --record
"""
import colorsys
import hashlib
import logging
import os
import re
import socket
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(os.environ.get("V4_APP") or Path(__file__).resolve().parent.parent)  # another copy of the app can be recorded
SAVED = Path(__file__).resolve().parent / "support/strip_recording.txt"
sys.path.insert(0, str(ROOT))
folder = tempfile.TemporaryDirectory()
os.environ.update(XDG_CONFIG_HOME=folder.name, XDG_RUNTIME_DIR=folder.name)

clock = [1000.]
time.monotonic = time.time = lambda: clock[0]
time.sleep = lambda seconds: clock.__setitem__(0, clock[0] + max(0, seconds))

from v4.devices import network, power  # noqa: E402
from v4.devices.network import banlanx, bluetooth, manage, store  # noqa: E402

power.STRIP, power.PLUG = 100, 10 ** 6  # a supply that is large enough. What a smaller one does is in power_check.py

DEVICE, RADIO = "/org/bluez/hci0/dev_A", "/org/bluez/hci0"
lines, heard = [], [False]


class Strip:
    """Answers as in tests/network_check.py: the layout of UniLED's decoder, in parts."""
    there, table, end = True, None, None
    since, until = 0., 0.  # connected; as in reality it takes a moment until its services are known, and 2 s until it is let go
    now = dict(power=1, mode=1, effect=1, level=200, color=(9, 8, 7), speed=4)

    def parts(self):
        n = self.now
        now = bytes((1, 6, 0, n["power"], 0, 0, n["mode"], n["effect"], 1, n["level"], 255, *n["color"], 0, 0, n["speed"], 10, 1, 16, 0, 255, 0, 0,
                     0, 255, 0, 0, 0, 0))
        if self.table:
            now = now[:27] + bytes((14, *self.table))
        data = b"\1" + b"".join(bytes((kind, 0, len(chunk))) + chunk for kind, chunk in ((1, b"\0\x28V3.0.19 \6\3\3\0\1\0\1"), (3, now)))
        pieces = [data[i:i + 14] for i in range(0, len(data), 14)]
        return [bytes((0x53, 2, 0, len(pieces), i, len(piece))) + piece for i, piece in enumerate(pieces)]

    def write(self, data):
        command, values = data[1], tuple(data[6:])
        if command == 2:
            for part in self.parts():
                self.end.send(part)
        elif command == 0x52:
            self.now.update(color=values[:3], level=values[3])
        elif command == 0x63:
            self.now.update(mode=7, effect=1)
            self.table = values[1:]
        else:
            self.now.update(zip({0x50: ("power",), 0x51: ("-", "level"), 0x53: ("mode", "effect"), 0x54: ("speed",)}[command], values))


strip = Strip()


def call(path, interface, method, values="()", timeout=5., want_fd=False):
    """BlueZ, as bluetooth.py asks it."""
    shown = bytes(map(int, re.findall(r"byte (\d+)", values))).hex() + values.partition("]")[2] if method == "WriteValue" else values
    lines.append(f"{clock[0]:.6f} {path} {interface.rpartition('.')[2]} {method} {shown} {timeout}")
    if method == "GetManagedObjects":
        clock[0] += .001
        about = {"Address": "AA:BB:CC:12:34:56", "Name": "SP548E", "Connected": clock[0] < strip.until,
                 "ServicesResolved": strip.since + .35 < clock[0] < strip.until}
        old = {"Address": "AA:BB:CC:12:34:57", "Name": "ELK-BLEDOM", "RSSI": -60}  # one without a maker's number
        if heard[0] and strip.there:
            about["ManufacturerData"] = {20563: bytes((0x63, 0x10))}
        return [{RADIO: {bluetooth.ADAPTER: {"Powered": True}}, DEVICE: {bluetooth.DEVICE: about}, DEVICE + "B": {bluetooth.DEVICE: old},
                 DEVICE + "/char0001": {bluetooth.CHARACTERISTIC: {"UUID": bluetooth.UUID.format("ffe1"), "Flags": ["write", "notify"]}}}]
    clock[0] += {"Connect": 1.2, "WriteValue": .03 if "request" in values else .004}.get(method, .002)
    if not strip.there:
        raise OSError("Bluetooth: Failed")
    if method == "StartDiscovery":
        heard[0] = True
    elif method == "Connect":
        strip.since, strip.until = clock[0], 1e9
    elif method == "Disconnect":
        strip.until = min(strip.until, clock[0] + 2)
    elif method == "AcquireNotify":
        strip.end, ours = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        return [ours.detach(), 512]
    elif method == "WriteValue":
        strip.write(bytes.fromhex(shown.partition(",")[0]))
    return []


def run():
    bluetooth._call = call
    logging.disable(logging.CRITICAL)
    lines.append("# search")
    number = banlanx.nearby(3)[0]["address"]
    heard[0] = False
    lines.append("# add")
    manage.add("banlanx", number)
    looks = {"wave": {"pattern": "wave", "colors": (0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF), "seconds": 6., "level": 1.},
             "none": {"pattern": "", "colors": (), "seconds": 6., "level": 1.}}

    def paint(name, light, seconds, picture, look="none"):
        lines.append("# " + name)
        end = clock[0] + seconds
        light.look = looks[look]
        while clock[0] < end:
            begin, count = clock[0], light.device.rows * light.device.columns
            light.draw(bytes(v for n in range(count) for v in picture(end - clock[0], n / count)))
            clock[0] = max(clock[0], begin + 1 / light.fps)
    rainbow = lambda t, x: [round(255 * v) for v in colorsys.hsv_to_rgb((x - t / 7) % 1, 1, 1)]  # noqa: E731
    for title, table in ("one color", None), ("pieces", (6, 255, 0, 0, 6, 0, 255, 0) + (0,) * 48):
        lines.append("## " + title)
        strip.table, heard[0] = table, False
        strip.now.update(power=1, mode=3, effect=5, level=200, color=(9, 8, 7), speed=4)
        manage.adjust(number, length=4350, spacing=50, near=False)
        light, = network.find(set(), {})
        if table:
            try:
                light.draw(bytes(3))  # it learns that the strip has pieces, and starts again
            except OSError:
                pass
            light, = network.find(set(), {})
        paint("changing", light, 20, rainbow)
        paint("still", light, 40, lambda t, x: (200, 100, 0))
        paint("dark", light, 3, lambda t, x: (0, 0, 0))
        paint("flashing", light, 3, lambda t, x: [255 * (int(20 * t) % 2)] * 3)
        manage.play(number, 9, speed=7, brightness=100)
        network.find({number}, {})
        paint("its own effect", light, 20, rainbow)
        manage.play(number)
        manage.adjust(number, near=True)
        network.find({number}, {})
        paint("near", light, 20, rainbow, "wave")
        light.tested = clock[0]
        paint("test", light, 6, rainbow)
        strip.there, strip.until = False, 0.
        paint("gone", light, 20, rainbow)
        strip.there = True
        paint("back", light, 45, rainbow)
        lines.append("# release")
        light.release()
        network._running.clear()
    store.remove(number)


def summed():
    """One line for each part: its name, its number of calls and their hash."""
    parts, title = [], ""
    for line in lines:
        if line.startswith("## "):
            title = line[3:] + ": "
        elif line.startswith("# "):
            parts.append([title + line[2:], []])
        else:
            parts[-1][1].append(line)
    return [f"{name}, {len(calls)}, {hashlib.sha256(chr(10).join(calls).encode()).hexdigest()[:32]}" for name, calls in parts]


if __name__ == "__main__":
    run()
    if sys.argv[1:] == ["--print"]:
        print("\n".join(lines))
    elif sys.argv[1:] == ["--record"]:
        SAVED.write_text("\n".join(summed()) + "\n")
    else:
        old, new = SAVED.read_text().splitlines(), summed()
        different = [a.rpartition(",")[0] for a, b in zip(old, new) if a != b]
        good = old == new
        print(f"Strip check: {'PASS' if good else 'FAIL'}, {len(lines)} lines, {sum(' WriteValue ' in line for line in lines)} messages"
              + (f". First difference in: {different[0] if different else 'the number of parts'}" if not good else ""))
        sys.exit(not good)
