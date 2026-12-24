"""Stands in for OpenRGB's server in razer_check.py: it has no lights, but it notices when our driver sends to a device that it would light.

    fake_openrgb.py --server-port N --config FOLDER ...

FAKE_DEVICE is the folder of a simulated device and FAKE_NAMES what OpenRGB calls it. It lights that, unless the names are switched off in
the settings. While it does, it leaves a file "both" there as soon as a report of ours arrives. FAKE_RUNS gets a line for each start."""
import json
import os
import socket
import struct
import sys
import threading
import time
from pathlib import Path

Path("/proc/self/comm").write_text("openrgb")  # the name of the real one
said = dict(zip(sys.argv[1:], sys.argv[2:]))
device, header = Path(os.environ["FAKE_DEVICE"]), struct.Struct("<4sIII")
try:
    detectors = json.loads((Path(said["--config"]) / "OpenRGB.json").read_text())["Detectors"]["detectors"]
except (OSError, KeyError):
    detectors = {}
on = any(detectors.get(name, True) for name in json.loads(os.environ["FAKE_NAMES"]))


def watch():
    size = (device / "sent").stat().st_size
    while on:
        if (device / "sent").stat().st_size != size:
            (device / "both").touch()
        time.sleep(.002)


def serve(client):
    while head := client.recv(header.size, socket.MSG_WAITALL):
        _, number, packet, size = header.unpack(head)
        client.recv(size, socket.MSG_WAITALL) if size else None
        if packet in (0, 40):  # how many devices, and which version of the protocol
            client.sendall(header.pack(b"ORGB", number, packet, 4) + struct.pack("<I", packet and 1))


threading.Thread(target=watch, daemon=True).start()
with socket.create_server(("127.0.0.1", int(said["--server-port"]))) as server:
    with open(os.environ["FAKE_RUNS"], "a") as runs:
        runs.write("on\n" if on else "off\n")
    while True:
        threading.Thread(target=serve, args=server.accept()[:1], daemon=True).start()
