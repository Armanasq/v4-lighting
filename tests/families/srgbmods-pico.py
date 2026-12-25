"""What an SRGBmods Pico LED Controller should get, written from the source and not from native/srgbmods_pico.c.

OpenRGB a4d6ce27, SRGBmodsController/SRGBmodsPicoController: SRGBmodsPicoController.cpp: KeepaliveThread (line 43), SetChannelLEDs (78: 20 lights to a report),
SendPacket (98: 65 bytes, colors as red, green, blue); RGBController_SRGBmodsPico.cpp: 2 outputs of at most 512 lights (76), only those with lights (142).

Difference: OpenRGB keeps the hub from going back to its own effect after 10 s with an empty report (00 00 00 02) every 5 s, also right after opening. This project
sends the whole frame again after 4 s instead, and nothing at all when it opens or closes.
Chosen by this project and in no source: that, the interface (OpenRGB looks at none), the power limit, GAP, FPS, RELEASE, DESCRIPTOR (64 bytes out are the source's).
"""
from fractions import Fraction

ID, RELEASE, INTERFACE = "16d0:1123", "0100", 0
OUTPUTS, TOLD = [41, 23], True  # not dimmed, so that a change stays on its output; CASES are
TOO_MANY = [[513], [0, 513], [513, 513]]
MA = 2400, None  # the most mA for one output, 80% of 3 A as nobody gives a figure: 1 for a light and 20 more for each color at 255
WHITE = 244  # by hand: (2400 - 41) * 255 // 20 = 30077 for 123 colors
AGAIN = 4000
LIGHTS, VERSION = sum(OUTPUTS), 0
OPENING, CLOSING, ANSWERS = [], [], []
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff00750895400901810209019102c0")
BLIND = True  # OpenRGB reads nothing from it and names no page, and 64 bytes are the stranger's too
GAP, FPS, MARK = 0, 20, 5
OTHERS = [(ID, RELEASE, 1), (ID, RELEASE, 2), (ID, RELEASE, 0, {"descriptor": DESCRIPTOR.replace(b"\x95\x40", b"\x95\x20")})] + [(number, RELEASE, 0) for number in ("16d0:1205", "16d0:1122", "16d0:1124", "16d0:1294", "1532:1123")]  # 1205: LED Controller v1


def report(*data):
    return "o", bytes([0, *data]).ljust(65, b"\0")


def dimmed(outputs, rgb):
    """The tightest limit dims the whole frame, as in nollie.py."""
    starts = [sum(outputs[:i]) for i in range(len(outputs))]
    limits = [(MA[0], count, sum(rgb[at * 3:(at + count) * 3])) for at, count in zip(starts, outputs)]
    may, total = min((((ma - lights) * 255 // 20, total) for ma, lights, total in limits if total), key=lambda one: Fraction(*one), default=(0, 0))
    return bytes(v * may // total for v in rgb) if total > may else rgb


def pieces(outputs, rgb):
    """For each output its reports: the number of this one, 0, the number of the last one, the output; both count from 1."""
    rgb, found = dimmed(outputs, rgb), []
    for output, count in enumerate(outputs, 1):
        mine, rgb = rgb[:count * 3], rgb[count * 3:]
        found.append([report(at // 60 + 1, 0, (count + 19) // 20, output, *mine[at:at + 60]) for at in range(0, count * 3, 60)])
    return found


def framed(outputs):
    return lambda rgb: sum(pieces(outputs, rgb), [])


def part(light, rgb):
    """The reports when only this light changed."""
    return pieces(OUTPUTS, rgb)[light >= OUTPUTS[0]]


frame = framed(OUTPUTS)
CASES = [dict(name=str(lights), answers=ANSWERS, outputs=lights, lights=sum(lights), opening=[], frame=framed(lights), closing=[])
         for lights in ([512, 512], [0, 512], [1, 0], [20, 40], [3, 150])]

# By hand from SendPacket: 21 lights on output 2; the first is 010203, the 20th AABBCC, the last FEDCBA.
assert [r.hex() for _, r in framed([0, 21])(bytes([1, 2, 3]) + bytes(54) + bytes([0xAA, 0xBB, 0xCC, 0xFE, 0xDC, 0xBA]))] == [
    "0001000202010203" + "00" * 54 + "aabbcc", "0002000202fedcba" + "00" * 57]
# And the limit: 100 white lights may have (2400 - 100) * 255 / 20 = 29325 together, that is 97 for each color.
assert dimmed([100, 0], b"\xff" * 300) == bytes([97]) * 300

GOOD = pieces(OUTPUTS, bytes([9]) * (LIGHTS * 3))[0][0][1]
NEVER = [report(*data) for data in (
    # OpenRGB's keepalive, on each output, and other empty ones
    (0, 0, 0, 2), (0, 0, 0, 1), (0, 0, 0, 0), (0, 0, 3, 1), (0, 0, 3, 1, 9, 9, 9), (0, 0, 2, 2, 9, 9, 9),
    # the reset flag, which OpenRGB names and never sets
    (1, 1, 3, 1), (1, 1, 3, 1, 9, 9, 9), (1, 1, 2, 2), (0, 1, 0, 1), (0, 1, 0, 2), (0, 1), (3, 1, 3, 1), (1, 255, 3, 1), (1, 2, 2, 2),
    # outputs that are not there
    (1, 0, 3, 0, 9), (1, 0, 3, 3, 9), (1, 0, 2, 3, 9), (1, 0, 3, 255, 9), (1, 0, 1, 0), (1, 0, 1, 3),
    # more or fewer reports than the lights need, and a light after the last one
    (4, 0, 3, 1, 9), (4, 0, 4, 1, 9), (1, 0, 4, 1, 9), (1, 0, 2, 1, 9), (1, 0, 1, 1, 9), (1, 0, 26, 1, 9), (1, 0, 0, 1, 9), (255, 0, 3, 1), (3, 0, 2, 2, 9), (3, 0, 3, 2, 9), (1, 0, 3, 2, 9),
    (1, 0, 1, 2, 9), (27, 0, 27, 1), (27, 0, 27, 2), (3, 0, 3, 1, 9, 9, 9, 1), (3, 0, 3, 1, *bytes(59), 1), (2, 0, 2, 2, *bytes(9), 1), (2, 0, 2, 2, *bytes(59), 1),
    (), (255, 255, 255, 255), (0xFE, 1), (0xB0,))] + [
    ("o", GOOD[1:]), ("o", GOOD[:-1]), ("o", GOOD + b"\0"), ("o", b"\1" + GOOD[1:]), ("o", GOOD[:5]), ("o", GOOD.ljust(129, b"\0")), ("o", b""), ("o", b"\0"), ("f", GOOD), ("a", GOOD), ("a", bytes(65))]


def valid(way, r):
    """Whether the source knows such a report for a hub with these lights."""
    if way != "o" or len(r) != 65 or r[0] or r[2] or r[4] not in (1, 2):
        return False
    left = OUTPUTS[r[4] - 1] - (r[1] - 1) * 20
    return r[1] >= 1 and left > 0 and r[3] == (OUTPUTS[r[4] - 1] + 19) // 20 and not any(r[5 + 3 * min(20, left):])
