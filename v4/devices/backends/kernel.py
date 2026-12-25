"""Lights that Linux itself drives, one color each: the controllers DualSense and DualShock 4, the Logitech G13 and G510.

Nobody has tried them yet, so each stays dark until the user asks for it: see untried.py.

Linux shows a light as a folder in /sys/class/leds (Documentation/leds/leds-class-multicolor.rst): "multi_index" names the
colors, "multi_intensity" takes a number for each, and the light shows them times brightness / max_brightness. Only the color
is written, never the brightness: what is dimmed or switched off on the device stays so. The DualShock 4 has a plain light
for each color instead, and there the brightness is the color.

Games and Steam send a color past Linux (hidraw), so its files don't show it: both then overwrite each other, and at the end the light gets
what the files said. A DualSense that nobody has touched is blue but reads 0 0 0, just like one that a program has set to black. The first is the
common case, so both get the blue. The user is told ("warn" in families/kernel.json).

A controller on Bluetooth lives on its battery, which the light bar empties (How-To Geek, 8 February 2017: "a battery hog"), and each color is a
radio message. So there it gets one still color, at a quarter of its brightness. The quarter is our choice: no source has a figure.

The files belong to root. The list of what may be opened, by driver, name and file, is LEDS in system/setup-root.sh, and
only drivers are in it whose source shows that they don't store a color in the device. Not in it, for example: MSI Claw (stores each
one), g15::power_on_backlight_val (is the stored one), and asus::kbd_backlight, whose kbd_rgb_mode can store into the BIOS.
Sources: github.com/torvalds/linux a79543c1, drivers/hid/hid-playstation.c and hid-lg-g15.c, drivers/leds/led-class-multicolor.c.
"""
import os
import re
from functools import partial

from ...system import setup
from .. import base, shapes, untried
from ..base import Light, NotReady, first, keep_ids
from ..products import families, products

PRODUCTS = {id: product for id, found in products().items() for product in found if families()[product["family"]]["driver"] == "backends.kernel"}
_ids = {}  # {(USB number, device): its id}, see keep_ids()


def write(file, text):
    """Without making the file: then a device that is gone is an error."""
    handle = os.open(file, os.O_WRONLY | os.O_TRUNC)
    try:
        os.write(handle, text.encode())
    finally:
        os.close(handle)


class KernelLight(Light):
    because = "it runs on its battery"

    def __init__(self, id, files, radio=False):
        self.files, self.last, self.one_color = files, None, radio
        self.name, self.before = f"kernel {files[0]}", [file.read_text().strip() for file in files]
        old = base.recall(self.name)
        if isinstance(old, list) and len(old) == len(files) and all(isinstance(text, str) and re.fullmatch(r"\d+( \d+ \d+)?", text) for text in old):
            self.before = old  # what it shows now is ours, from a run that was killed
        folder = files[0].parent
        if len(files) == 1:
            self.order = ["red green blue".split().index(color) for color in (folder / "multi_index").read_text().split()]
            limits = folder / "multi_max_intensity"  # since Linux 7.2. Before, too much went on to the device
            self.limits = [int(n) for n in (limits.read_text().split() if limits.exists() else [(folder / "max_brightness").read_text()] * 3)]
            if sorted(self.order) != [0, 1, 2] or len(self.limits) != 3:
                raise ValueError("not a light with red, green and blue")
            if self.before == ["0 0 0"] and id.startswith("054c:"):
                self.before = ["0 0 128"]  # the DualSense is blue at first, but its driver says 0 0 0 until a color is set
        product = PRODUCTS[id[:9]]
        self.device = shapes.matrix(id, product["name"], product["kind"] if product["kind"] in shapes.BODIES else "other", 1, 1)

    def draw(self, frame):
        if self.one_color:
            frame = bytes(part // 4 for part in frame)
        if len(self.files) == 1:
            texts = [" ".join(str(round(frame[part] * limit / 255)) for part, limit in zip(self.order, self.limits))]
        else:
            texts = [str(part) for part in frame]
        if not self.last:
            base.remember(self.name, self.before)
        self.show(texts)

    def show(self, texts):
        """Only what is new, as each is a message to the device. Without news: whether it is still there."""
        for file, text, last in zip(self.files, texts, self.last or [None] * 3):
            if text != last:
                write(file, text)
            else:
                os.stat(file)
        self.last = texts

    def release(self):
        if self.last:
            self.last = None
            self.show(self.before)
            base.forget(self.name)


def find(known, options):
    lights, why, there = [], options.get("why", {}), setup.kernel_lights()
    keep_ids(_ids, {place: place[0] for place in there if place[0] in PRODUCTS})
    for (number, device), files in there.items():
        if number not in PRODUCTS:
            continue
        id = _ids[number, device]
        if id in known:
            continue
        # Not by the name in the list with which OpenRGB asks every Logitech device: it has no lights for these
        product = {**PRODUCTS[number], "openrgb": untried.known_as(number)}
        refused = untried.refusal(product, options)
        if refused:
            why[id] = refused
        elif not all(os.access(file, os.R_OK | os.W_OK) for file in files):
            why[id] = NotReady("V4 Lighting needs permission to control the lights", "access")
        else:
            try:
                lights.append(KernelLight(id, files, device.startswith("0005:")))  # BUS_BLUETOOTH, linux/input.h
                lights[-1].refused = partial(untried.refusal, product, options)
            except (OSError, ValueError) as error:
                why[id] = NotReady(f"The light of the {PRODUCTS[number]['name']} can't be used ({getattr(error, 'strerror', None) or error})")
    if why and not lights:
        raise first(why)
    return lights
