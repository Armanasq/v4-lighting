"""The service with simulated serial ports:  python3 fake_serial.py <folder of the app> <folder with the ports>

Everything is real but the ports: they are pseudo terminals of the check, made by plug(). None of this computer is seen.
"""
import itertools
import os
import pty
import shutil
import sys
import threading
import time
import tty
from pathlib import Path


def ports(driver, folder):
    """Let the driver in this process see only the ports in `folder`."""
    driver.PORTS, driver.PLACES, driver.TTYS = (Path(folder) / name for name in ("by-id", "by-path", "tty"))
    for made in (driver.PORTS, driver.PLACES, driver.TTYS):
        made.mkdir(parents=True, exist_ok=True)


class Plugged(threading.Thread):
    """A board in USB socket `place`, plugged in just now. `number` is its serial number, `strip` one of serial_strips.py."""
    times = itertools.count(2)

    def __init__(self, folder, strip, number="0001", place="1-2"):
        super().__init__(daemon=True)
        self.strip, self.raw, self.on = strip, bytearray(), True
        self.far, self.near = pty.openpty()
        tty.setraw(self.near)
        os.set_blocking(self.far, False)
        self.path = os.ttyname(self.near)
        self.name = Path(self.path).name
        device, seen = Path(folder) / "usb" / place, Path(folder) / "tty" / self.name
        shutil.rmtree(device, ignore_errors=True)
        (device / f"{place}:1.0" / self.name).mkdir(parents=True)
        for file, text in {"busnum": 1, "devnum": next(self.times), "serial": number}.items():
            (device / file).write_text(f"{text}\n")
        seen.mkdir(exist_ok=True)
        (seen / "device").unlink(missing_ok=True)
        (seen / "device").symlink_to(device / f"{place}:1.0" / self.name)
        self.links = Path(folder) / "by-id" / f"usb-1a86_USB_Serial_{number}-if00-port0", Path(folder) / "by-path" / f"pci-0000:00:14.0-usb-0:{place[2:]}:1.0-port0"
        for link in self.links:
            link.unlink(missing_ok=True)
            link.symlink_to(self.path)
        self.start()

    def run(self):
        while self.on:
            try:
                data = os.read(self.far, 65536)
            except BlockingIOError:
                data = b""
            self.raw += data
            self.strip.feed(data, time.monotonic())
            if self.strip.sent:
                os.write(self.far, self.strip.sent)
                self.strip.sent.clear()
            time.sleep(.002)

    def unplug(self):
        self.on = False
        self.join()
        for link in self.links:
            link.unlink()
        for end in (self.far, self.near):
            os.close(end)


if __name__ == "__main__":
    sys.path.insert(0, sys.argv[1])
    from v4.devices.backends import serial
    from v4.service import loop
    ports(serial, sys.argv[2])
    loop.run()
