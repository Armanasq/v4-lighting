"""What a Corsair M55 RGB PRO should get, and the eleven other mice of the newer protocol. Written from these sources and not from the driver:
OpenLinkHub's devices m55rgbpro to scimitar (setSoftwareMode, setupKeyAssignment, writeKeyAssignmentData, initLeds, writeColor; keyAmount, without
the four that stand for tilting an M65, and LEDChannels), OpenRGB CorsairPeripheralV2Controller, ckb-next device_bragi.c (it decides how the lights are given back).
By hand, an M55 whose first light is red and whose second is green: 08 06 00 06 00 00 00, ff 00, 00 ff, 00 00."""
RELEASE, INTERFACE, VERSION = "0100", 1, 0
GAP, FPS = 2.5, 25  # ms between reports, frames in a second: chosen by this project
# product: lights, buttons, the length of a report
MICE = {"1b70": (2, 8, 64), "1b93": (1, 6, 64), "1bac": (1, 6, 64), "1b5e": (2, 6, 64), "1b4c": (6, 10, 64), "2b32": (6, 10, 64), "1b7e": (12, 8, 64),
        "1b9e": (3, 8, 64), "1bb5": (2, 8, 64), "1bf0": (2, 8, 64), "1bf1": (2, 8, 64), "1be3": (5, 17, 128)}


def message(size, *values):
    return "o", bytes([0, *values]).ljust(size + 1, b"\0")


def described(size):
    """A descriptor as seen on relatives, for reports of this length each way."""
    count = f"96{size & 255:02x}{size >> 8:02x}"
    return bytes.fromhex(f"0642ff0901a101150026ff007508{count}09018102{count}09019102c0")


def answers(number, size, handle, resource):
    """0, the command again, 0 for no error; to the question for the product its number, low byte first."""
    product = int(number, 16)
    said = {"080212": (0, 2, 0, product & 255, product >> 8), "08010300": (0, 1), "080d0102": (0, 13), "0806": (0, 6), "0807": (0, 7), "080501": (0, 5),
            f"080d{handle:02x}{resource:02x}": (0, 13)}
    return [f"o 00{begins} {bytes(answer).ljust(size, bytes(1)).hex()}" for begins, answer in said.items()]


class Mouse:
    RELEASE, INTERFACE = RELEASE, INTERFACE

    def __init__(self, product):
        self.LIGHTS, self.buttons, self.size = MICE[product]
        self.ID, self.DESCRIPTOR, self.ANSWERS = f"1b1c:{product}", described(self.size), answers(product, self.size, 0, 1)
        self.OPENING = [self.out(8, 2, 0x12)]  # which product are you?
        self.CLOSING = [self.out(8, 5, 1, 0), self.out(8, 1, 3, 0, 1)]  # closes the lights; mode: the device itself

    def out(self, *values):
        return message(self.size, *values)

    def part(self, light, rgb):
        """The report when only this light changed: all red, all green, all blue."""
        return [self.out(8, 6, 0, self.LIGHTS * 3, 0, 0, 0, *rgb[0::3], *rgb[1::3], *rgb[2::3])]

    def frame(self, rgb):
        """All reports for a whole frame: mode program, the table of buttons in which each does what it does by itself, the lights, the colors."""
        table = [self.out(8, 13, 1, 2), self.out(8, 6, 1, self.buttons, 0, 0, 0, *[1] * self.buttons), self.out(8, 5, 1, 1)]
        return [self.out(8, 1, 3, 0, 2), *table, self.out(8, 13, 0, 1), *self.part(0, rgb)]


me = Mouse("1b70")
ID, LIGHTS, DESCRIPTOR, ANSWERS, OPENING, CLOSING, out, part, frame = me.ID, me.LIGHTS, me.DESCRIPTOR, me.ANSWERS, me.OPENING, me.CLOSING, me.out, me.part, me.frame
MORE = [Mouse(product) for product in MICE if product != "1b70"]
assert part(0, bytes.fromhex("ff000000ff00")) == [out(*bytes.fromhex("08060006000000ff0000ff0000"))]
# Its other interfaces, another vendor, and Corsair's M65 PRO, Dark Core SE, Katar Pro V2, a receiver, MM700, K55 Core and the M75's receiver.
OTHERS = [("1b1c:1b70", "0100", 0), ("1b1c:1b70", "0100", 2), ("1532:1b70", "0100", 1), *((f"1b1c:{product}", "0100", 1) for product in (
    "1b2e", "1b4b", "1bba", "1ba6", "1b9b", "1bfe", "1bdc"))]
WRONG_SIZES = [described(size) for size in (32, 63, 65, 256)]

# A mouse that doesn't take the table of its buttons, or opens nothing, gets its lights and buttons back at once and no colors.
_whole, _back = frame(bytes(v for i in range(LIGHTS) for v in (1, 2, 3))), CLOSING[1]
_said = lambda begins, error: [f"o 00{begins} 00{begins[2:4]}{error:02x}" + "00" * 61, *(line for line in ANSWERS if not line.startswith(f"o 00{begins} "))]
REFUSED = [(_said("08010300", 5), [_whole[0], _back]), (_said("080d0102", 5), [*_whole[:2], _back]), (_said("0806", 1), [*_whole[:3], _back]),
           (_said("080501", 5), [*_whole[:4], _back]), (_said("080d0001", 5), [*_whole[:5], _back]),
           (_said("080d0102", 3), [*_whole[:2], _whole[3], _whole[1], _back])]  # still open: closed and opened once more
NEVER = [
    *(out(8, 2, what) for what in (1, 2, 3, 0x0F, 0x10, 0x11, 0x13, 0x14, 0x36, 0x41, 0x5F)), ("a", bytes(65)),  # other reads
    out(8, 1, 1, 0, 4), out(8, 1, 2, 0, 0xE8, 3), out(8, 1, 7, 0, 1), out(8, 1, 0x0D, 0, 1), out(8, 1, 0x0E, 0, 1), out(8, 1, 0x37, 0, 1),  # polling, brightness, snap, sleep
    out(8, 1, 0x20, 0, 0x20, 3), out(8, 1, 0x21, 0, 0x20, 3), out(8, 1, 0x22, 0, 0x20, 3), out(8, 1, 0xB0, 0, 1), out(8, 1, 0xBB, 0, 1), out(8, 1, 6, 0, 1),  # speed, buttons, tilt, lift
    out(8, 1, 3), out(8, 1, 3, 0, 3), out(8, 1, 3, 0, 4), out(8, 1, 3, 0, 2, 1), out(8, 1, 3, 1, 2),
    out(8, 13, 0, 0x22), out(8, 13, 0, 2), out(8, 13, 1, 1), out(8, 13, 1, 3), out(8, 13, 2, 2), out(8, 13, 0, 5), out(8, 13, 0, 1, 1), out(8, 5, 1, 2), out(8, 5, 0, 1),
    out(8, 6, 1, 8), out(8, 6, 1, 8, 0, 0, 0, *[1] * 7), out(8, 6, 1, 8, 0, 0, 0, *[1] * 9), out(8, 6, 1, 8, 0, 0, 0, *[1] * 7, 0), out(8, 6, 1, 7, 0, 0, 0, *[1] * 7),  # other tables
    out(8, 6, 1, 8, 0, 0, 0, *[2] * 8), out(8, 7), out(8, 7, 0, 255), out(8, 7, 1, 1), out(8, 8), out(8, 8, 1), out(8, 9), out(8, 9, 1),
    out(8, 6, 0, 5), out(8, 6, 0, 9), out(8, 6, 0, 6, 1), out(8, 6, 0, 6, 0, 0, 0, *bytes(6), 1), out(8, 6, 0, 8, 0, 0, 0, 0x12),
    out(9, 1, 3, 0, 2), out(9, 13, 0, 1), out(9, 6, 0, 6), out(0x80, 1, 3, 0, 2), out(0x80, 6, 0, 6),  # through a receiver
    out(7, 4, 2), out(7, 5, 2, 0, 4), out(7, 0x22, 2), out(7, 0x40, 1, 0, 1, 0xC0), out(7, 2, 0xAA), out(7, 0x13, 2, 0, 1), out(14, 1),  # the older mice
    ("o", b""), ("o", bytes(64)), ("o", bytes(65)), ("o", out(8, 6, 0, 6)[1][:-1]), ("o", out(8, 6, 0, 6)[1] + b"\0"),
    ("o", b"\1" + out(8, 6, 0, 6)[1][1:]), ("o", out(8, 6, 0, 6)[1].ljust(129, b"\0")), ("o", out(8, 6, 0, 6)[1].ljust(1025, b"\0")), ("f", out(8, 6, 0, 6)[1])]


def valid(way, r):
    """Whether the sources know such a report for this mouse, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1:8] == b"\x08\x06\0\x06\0\0\0":
        return not any(r[14:])
    return (way, r) in [*OPENING, *_whole[:5], *CLOSING, out(8, 0x12)]  # the last is the sign of life, every 20 s
