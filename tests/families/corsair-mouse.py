"""What a Corsair Scimitar should get, and the other older mice of Corsair. Written from these sources and not from the driver: OpenLinkHub's devices m65prorgb to
nightswordrgb (setSoftwareMode, setupKeyAssignment, writeKeyAssignmentData, setDeviceColor), ckb-next led_mouse.c updatergb_mouse() and the names of the
lights in keymap.cpp, OpenRGB CorsairPeripheralControllerDetect.cpp.
By hand, a Scimitar with one red light, the front: 07 22 05 01, 01 ff 00 00, 02 00 00 00, 03 00 00 00, 04 00 00 00, 05 00 00 00."""
RELEASE, INTERFACE = "0100", 1
DESCRIPTOR = bytes.fromhex("06c2ff0904a101150026ff00954075080902b1020902810209049102c0")  # as seen on real relatives
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 10, 25  # ms between reports, frames in a second: chosen by this project
ZONE = {"front": 1, "logo": 2, "dpi": 3, "wheel": 4, "thumb": 5, "side": 6}  # LED_MOUSE and the zone that led_mouse.c sends: one more than its place
FIVE = ["front", "logo", "dpi", "wheel", "thumb"]
SIDE = [*range(9, 21)]  # the twelve of a Scimitar
MICE = {"1b1e": (FIVE, [1, 2, 3, 6, 7, *SIDE]), "1b3e": (FIVE, [1, 2, 3, 6, 7, *SIDE]), "1b8b": (FIVE, [1, 2, 3, 6, 7, *SIDE]),
        "1b12": (["front", "logo", "dpi"], []), "1b2e": (["front", "logo", "dpi"], [*range(1, 9)]), "1b5a": (["logo", "dpi", "wheel"], [*range(1, 9)]),
        "1b2f": (FIVE[:4], []), "1b32": (FIVE[:4], []), "1b34": (["front", "logo", "side"], [*range(1, 7)]), "1b74": (["front", "logo", "side"], [*range(1, 8)]),
        "1b3c": (["dpi"], []), "1b75": (["dpi"], [*range(1, 7)]), "1b5d": (["logo", "wheel"], [1, 2, 3, 4, 5, 6, 25]),
        "1b5c": (["front", "logo", "wheel", "side"], [*range(1, 9), 25, 26])}


def out(*message):
    return "o", bytes([0, *message]).ljust(65, b"\0")


CLOSING = [out(7, 4, 1)]


class Mouse:
    RELEASE, INTERFACE, DESCRIPTOR, ANSWERS, OPENING, CLOSING = RELEASE, INTERFACE, DESCRIPTOR, ANSWERS, OPENING, CLOSING

    def __init__(self, product):
        zones, self.buttons = MICE[product]
        self.ID, self.zones, self.LIGHTS = f"1b1c:{product}", [ZONE[name] for name in zones], len(zones)

    def part(self, light, rgb):
        """The report when only this light changed: all colors."""
        return [out(7, 0x22, self.LIGHTS, 1, *(v for i, zone in enumerate(self.zones) for v in (zone, *rgb[i * 3:i * 3 + 3])))]

    def frame(self, rgb):
        """All reports for a whole frame: the program controls it, each button does what it does by itself, the colors."""
        keep = [out(7, 0x40, len(self.buttons), 0, *(v for button in self.buttons for v in (button, 0xC0)))] if self.buttons else []
        return [out(7, 4, 2), *keep, *self.part(0, rgb)]


me = Mouse("1b1e")
ID, LIGHTS, part, frame = me.ID, me.LIGHTS, me.part, me.frame
MORE = [Mouse(product) for product in MICE if product != "1b1e"]
assert frame(b"\xff" + bytes(14))[2] == out(*bytes.fromhex("07220501 01ff0000 02000000 03000000 04000000 05000000".replace(" ", "")))
# Its other interfaces, another vendor, and Corsair's K70 LUX RGB, Katar, Dark Core SE, M55 and the MM800.
OTHERS = [("1b1c:1b1e", "0100", 0), ("1b1c:1b1e", "0100", 2), ("1532:1b1e", "0100", 1), *((f"1b1c:{product}", "0100", 1) for product in ("1b33", "1b22", "1b4b", "1b70", "1b3b"))]
_keep = frame(bytes(15))[1][1][1:39]
NEVER = [
    out(14, 1), out(14, 0x13, 2), out(14, 0x13, 0xD0), ("f", out(14, 1)[1]), ("a", bytes(65)), out(255, 1, 60),  # reads
    out(7, 2), out(7, 2, 1), out(7, 2, 0xAA), out(7, 2, 0xF0), out(7, 12, 0xF0, 1), out(7, 13, 0xF0),  # reset, bootloader, firmware
    out(7, 4), out(7, 4, 3), out(7, 4, 2, 1), out(7, 5, 2), out(7, 5, 2, 0, 1), out(7, 5, 2, 0, 3), out(7, 10, 0, 0, 1), out(7, 0x30, 0, 0, 1),  # polling, button speed
    out(7, 0x13, 2, 0, 1), out(7, 0x13, 3, 0, 1), out(7, 0x13, 4, 0, 1), out(7, 0x13, 5, 0, 1), out(7, 0x13, 0x10, 1, 255), out(7, 0x13, 0xD0, 0, 0, 144, 1),  # speed, lift, snap, stored
    out(7, 0x15, 1), out(7, 0x16, 1), out(7, 0x17, 5, 0, *b"lght_00.d"), out(7, 0xAA), out(7, 0xAD, 0, 0, 100),
    out(7, 0x40), out(7, 0x40, 1, 0, 1, 0xC0), out(7, 0x40, 20), out(7, 0x40, 17), out(*_keep[:5], 0x40, *_keep[6:]), out(*_keep[:5], 0x80, *_keep[6:]), out(*_keep, 4, 0xC0),
    out(7, 0x40, 8, 0, *(v for button in range(1, 9) for v in (button, 0xC0))),  # an M65's
    out(7, 0x22, 5), out(7, 0x22, 5, 1), out(7, 0x22, 5, 0, 1, 9, 9, 9, 2), out(7, 0x22, 3, 1, 1, 9, 9, 9, 2, 9, 9, 9, 3), out(7, 0x22, 15, 0),
    out(7, 0x22, 5, 1, 1, 0, 0, 0, 2, 0, 0, 0, 3, 0, 0, 0, 4, 0, 0, 0, 5, 0, 0, 0, 1), out(7, 0x25), out(7, 0x27, 0, 0, 0xD8), out(7, 0x28, 1, 3, 1), out(0x7F, 1, 60),
    out(8, 1, 3, 0, 2), out(8, 13, 0, 1), out(8, 6, 0, 9), ("o", b""), ("o", bytes(64)), ("o", bytes(65)), ("o", out(7, 4, 2)[1][:-1]), ("o", out(7, 4, 2)[1] + b"\0"),
    ("o", b"\1" + out(7, 4, 2)[1][1:]), ("f", out(7, 4, 2)[1])]


def valid(way, r):
    """Whether the sources know such a report for this mouse, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    return (way, r) in [*frame(bytes(15))[:2], *CLOSING] or (r[1:5] == b"\7\x22\5\1" and r[5:25:4] == b"\1\2\3\4\5" and not any(r[25:]))
