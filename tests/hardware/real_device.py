#!/usr/bin/env python3
"""Check the driver on the real, connected devices. Takes about 10 seconds.

    /usr/bin/python3 tests/hardware/real_device.py            both devices
    /usr/bin/python3 tests/hardware/real_device.py pad        only the mousepad

Close V4 Lighting first (python3 v4lighting.py --quit). It sends only what the app itself sends:
volatile light frames, then the built-in spectrum effect. Nothing is stored in the device.

Pass criteria, written before the first run:
 version   the device answers the read-only version query with a version other than 0.0
 serial    it answers the read-only serial number query with letters and digits; compare the number
           on the app's Devices page with the label under the device
 accepted  the device answers "successful" (2) to a red, a green, a blue and a white frame, and
           to the spectrum effect. The status comes from the device's firmware, not from the app
 speed     a full frame takes less than 33 ms, so 30 frames/s fit
 typing    the device's input interfaces are the same before and after (nothing was reset)
 eyes      you see red, green, blue, white, then the moving spectrum
"""
import ctypes
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.core import ipc  # noqa: E402
from v4.system import setup  # noqa: E402
from v4.devices.outputs import Direct, NotReady  # noqa: E402

SIZES = {"keyboard": 8 * 23, "pad": 1}
COLORS = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "white": (255, 255, 255)}


def inputs(node):
    """Input devices of the same USB device; a reset would give them new numbers."""
    usb = (Path("/sys/class/hidraw") / node.name / "device").resolve().parents[2]
    return sorted(str(p.relative_to(usb)) for p in usb.glob("*/*/input/input*"))


def main():
    lock = ipc.single_instance("Controller")
    if not lock:
        sys.exit("V4 Lighting is running. Close it first: python3 v4lighting.py --quit")
    nodes = setup.light_nodes()
    wanted = sys.argv[1:] or list(SIZES)
    failed = False
    driver = Direct.load()
    for name in wanted:
        def check(what, ok, detail):
            nonlocal failed
            failed |= not ok
            print(f"{'PASS' if ok else 'FAIL'}  {name:<9}{what:<9} {detail}", flush=True)
        if name not in nodes:
            check("version", False, "not connected")
            continue
        before = inputs(nodes[name])
        error = ctypes.c_int()
        device = driver.v4_open(str(nodes[name]).encode(), ctypes.byref(error))
        if not device:
            check("version", False, f"could not open {nodes[name]}: error {-error.value}")
            continue
        version = driver.v4_version(device)
        check("version", version > 0, f"firmware {version >> 8}.{version & 255}")
        serial = ctypes.create_string_buffer(23)
        error = driver.v4_serial(device, serial)
        check("serial", error == 0, f"{len(serial.value)} letters and digits, not shown here" if not error else f"error {-error}")
        answers, times = {}, []
        for color, rgb in COLORS.items():
            data = bytes(rgb) * SIZES[name]
            start = time.monotonic()
            result = driver.v4_frame(device, data, len(data))
            times.append(time.monotonic() - start)
            answers[color] = result or driver.v4_status(device)
            time.sleep(1)
        result = driver.v4_release(device)
        answers["spectrum"] = result or driver.v4_status(device)
        check("accepted", set(answers.values()) == {2}, f"{answers}")
        check("speed", max(times) < .033, f"slowest full frame {max(times) * 1000:.1f} ms")
        driver.v4_close(device)
        time.sleep(.5)
        after = inputs(nodes[name])
        check("typing", before == after and before, f"{len(after)} input devices unchanged")
    print("Real device:", "FAIL" if failed else "PASS. Did you see red, green, blue, white, then the spectrum?")
    return failed


if __name__ == "__main__":
    try:
        sys.exit(main())
    except NotReady as problem:
        sys.exit(str(problem))
