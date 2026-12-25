"""What a keyboard with VialRGB should get, written from vial-qmk dd43959a (quantum/vialrgb.c, vialrgb_effects.inc, via.c, color.c) and from
QMK's usb_descriptor.c, not from the driver. The replies are what these files answer to the messages in OPENING."""
from fractions import Fraction

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "feed:0001", "0100", 1, 20, 0
SERIAL = "vial:f64c2b3c"
GAP, FPS = 1, 30  # ms between reports, frames in a second: chosen by this project
KEEPS = "unknown"  # no source shows that it is not stored
# RawReport with RAW_EPSIZE 32: page FF60, usage 61, 32 bytes in and 32 bytes out, no report number.
DESCRIPTOR = bytes.fromhex("0660ff0961a101 0962150026ff00952075088102 0963150026ff00952075089102 c0")
OTHERS = [  # any vendor and product will do, so only the serial text and the usage matter
    ("feed:0001", "0100", 1, {"serial": ""}), ("feed:0001", "0100", 1, {"serial": "vial:00000000"}), ("feed:0001", "0100", 1, {"serial": "f64c2b3c"}),
    ("3434:0e20", "0100", 1, {"serial": "0123456789"}),
    ("feed:0001", "0100", 1, {"descriptor": DESCRIPTOR.replace(b"\x06\x60\xff", b"\x06\x61\xff")}),
    ("feed:0001", "0100", 1, {"descriptor": DESCRIPTOR.replace(b"\x09\x61\xa1", b"\x09\x62\xa1")})]

MOST = 200  # RGB_MATRIX_MAXIMUM_BRIGHTNESS
THERE = bytes((16, 0, 90, 33, 210, 150))  # VIALRGB_EFFECT_RAINBOW_MOVING_CHEVRON, speed, h, s, v
# x, y, row and column (None: no key), key code of layer 0. The order of the lights is not that of the keys.
KEYS = [(5, 20, (1, 0), 0x2B), (20, 20, (1, 1), 0x14), (30, 20, (1, 2), 0x1A), (40, 20, (1, 3), 0x08), (50, 20, (1, 4), 0x15), (60, 20, (1, 5), 0x17),
        (110, 20, (1, 10), 0x13), (112, 33, (2, 10), 0x33), (43, 33, (2, 3), 0x07), (33, 33, (2, 2), 0x16), (23, 33, (2, 1), 0x04),
        (27, 45, (3, 2), 0x1D), (37, 45, (3, 3), 0x1B), (47, 45, (3, 4), 0x06), (107, 45, (3, 10), 0x38), (65, 57, (4, 5), 0x2C),
        (100, 57, (4, 9), 0x5221),  # MO(1)
        (112, 64, None, 0), (224, 0, (0, 15), 0xE7), (0, 0, (0, 0), 0x29)]
# Q to P is 90 units and 9 keys, Q to Z 25 units and 2 rows: 1905 and 1524 um in a unit, both without a rest.
LIGHT_PLACES = [(x * (9 * 19050 // 90) + 9525, y * (2 * 19050 // 25) + 9525, code if code <= 0xE7 else 0) for x, y, _, code in KEYS]


def o(*message):
    return "o", bytes([0, *message]).ljust(33, b"\0")


def says(starts, *reply):
    return f"o 00{bytes(starts).hex()} {bytes(reply).ljust(32, bytes(1)).hex()}"


OPENING = [o(8, 0x40), o(8, 0x43), o(8, 0x41)]
ANSWERS = [says((8, 0x40), 8, 0x40, 1, 0, MOST), says((8, 0x43), 8, 0x43, LIGHTS, 0), says((8, 0x41), 8, 0x41, *THERE)]
for light, (x, y, at, code) in enumerate(KEYS):
    OPENING += [o(8, 0x44, light, 0)] + ([o(4, 0, *at)] if at else [])
    ANSWERS += [says((8, 0x44, light, 0), 8, 0x44, x, y, 4 if at else 2, *(at or (0xFF, 0xFF)))]
    ANSWERS += [says((4, 0, *at), 4, 0, *at, code >> 8, code & 0xFF)] if at else []
# The keyboard sends back what it got. A line can't repeat the colors, so they are 0 here.
ANSWERS += [says((7, 0x42, first, 0), 7, 0x42, first, 0, min(9, LIGHTS - first)) for first in range(0, LIGHTS, 9)]
ANSWERS += [says((7, 0x41, 1, 0), 7, 0x41, 1, 0, *THERE[2:]), says((7, 0x41, *THERE), 7, 0x41, *THERE)]
CLOSING = [o(7, 0x41, *THERE)]
# 0: its light is off, or it shows an effect for which vialrgb_effects.inc has no number, such as Starlight. Either could not be given back.
STRANGERS = [([*ANSWERS[:2], says((8, 0x41), 8, 0x41, 0, 0, *THERE[2:])], OPENING[:3])]


def hsv(r, g, b):
    """The color for which the firmware's hsv_to_rgb() comes closest, as TASK.md defines it."""
    v, low = max(r, g, b), min(r, g, b)
    s = next((s for s in range(255, -1, -1) if v * (255 - s) >> 8 >= low), 0) if v else 0
    if v == low:
        return 0, s, v
    turn = Fraction(g - b, v - low) % 6 if v == r else 2 + Fraction(b - r, v - low) if v == g else 4 + Fraction(r - g, v - low)
    return int(turn * 255 / 6 + Fraction(1, 2)), s, v


def packet(first, rgb):
    lights = range(first, min(first + 9, LIGHTS))
    colors = [hsv(*rgb[i * 3:][:3]) for i in lights]
    return o(7, 0x42, first, 0, len(lights), *(value for h, s, v in colors for value in (h, s, (2 * v * MOST + 255) // 510)))


def frame(rgb):
    """The colors, then the mode Direct (1) with the speed, h, s and v that were there."""
    return [packet(first, rgb) for first in range(0, LIGHTS, 9)] + [o(7, 0x41, 1, 0, *THERE[2:])]


def part(light, rgb):
    return [packet(light // 9 * 9, rgb)]


def instead(*there):
    return [line for line in ANSWERS if line.split()[1] != "000841"] + [says((8, 0x41), 8, 0x41, *there), says((7, 0x41), 7, 0x41)]


CRASHED = instead(1, 0, *THERE[2:])  # after a crash: Direct, with the speed, h, s and v that were there. The colors can't be read
OTHER = 6, 0, 10, 20, 30, 40  # another effect: somebody has chosen that since
OTHERWISE = {"answers": instead(*OTHER), "frame": lambda rgb: frame(rgb)[:-1] + [o(7, 0x41, 1, 0, *OTHER[2:])], "closing": [o(7, 0x41, *OTHER)]}
COLOR = (10, 20, 30)
NEVER = [
    o(9), o(9, 0x41),                                                                         # save
    o(5, 0, 1, 1, 0, 4), o(6), o(0x13, 0, 0, 2, 0, 4), o(0x15, 0, 0, 0, 0, 4),                # write the key map
    o(0x0C), o(0x0D), o(0x0E, 0, 0, 28), o(0x0F, 0, 0, 1, 4), o(0x10),                        # macros
    o(0x0A), o(0x0B), o(2, 3), o(3, 2, 0, 0, 0, 1), o(0xFE, 6), o(0xFE, 0), o(0x12, 0, 0, 28),  # EEPROM, bootloader, pressed keys, layout, Vial's own
    o(7, 0x42, 20, 0, 1, *COLOR), o(7, 0x42, 19, 0, 2, *COLOR * 2), o(7, 0x42, 12, 0, 9, *COLOR * 9), o(7, 0x42, 0, 1, 1, *COLOR),
    o(7, 0x42, 0xFF, 0xFF, 1, *COLOR), o(7, 0x42, 0, 0, 10, *COLOR * 9), o(7, 0x42, 0, 0, 255), o(7, 0x42, 0, 0, 0),  # lights and their number
    o(7, 0x42, 0, 0, 1, *COLOR, 1), o(7, 0x42, 0, 0, 8, *COLOR * 8, 1), o(7, 0x42, 18, 0, 2, *COLOR * 9),  # bytes behind the colors
    o(7, 0x41, 45, 0, 90, 33, 210, 150), o(7, 0x41, 1, 1, 90, 33, 210, 150), o(7, 0x41, 0xFF, 0xFF), o(7, 0x41, 1, 0, 90, 33, 210, 150, 1),  # modes
    o(7, 1, 100), o(7, 0x80, 1), o(7, 0x40), o(7, 0x43), o(8, 1), o(8, 0x42), o(8, 0x45),     # other values
    o(8, 0x44, 20, 0), o(8, 0x44, 0, 1), o(8, 0x44, 0, 0, 1), o(8, 0x40, 1), o(8, 0x41, 0, 0, 0, 1), o(8, 0x43, 1),
    o(4, 1, 1, 1), o(4, 0, 0xFF, 0xFF), o(4, 0, 1, 1, 1), o(0), o(0xFF),
    ("o", o(8, 0x40)[1][:-1]), ("o", o(8, 0x40)[1] + b"\0"), ("o", b"\1" + o(8, 0x40)[1][1:]), ("o", o(8, 0x40)[1][1:]), ("o", b""), ("o", b"\0"),
    ("f", o(8, 0x40)[1]), ("a", o(8, 0x40)[1]), ("a", bytes(33))]


def valid(way, r):
    """Whether it is one of the messages above, for lights that exist."""
    if way != "o" or len(r) != 33 or r[0]:
        return False
    command, m = r[1], r[2:]
    if command == 8:
        return m[0] in (0x40, 0x41, 0x43) and not any(m[1:]) or m[0] == 0x44 and m[1] < LIGHTS and not any(m[2:])
    if command == 4:  # layer 0; row and column FF stand for "no key"
        return m[0] == 0 and 0xFF not in m[1:3] and not any(m[3:])
    if command != 7:
        return False
    if m[0] == 0x41:  # VIALRGB_EFFECT_PIXEL_FRACTAL, 44, is the last one
        return m[1] <= 44 and m[2] == 0 and not any(m[7:])
    return m[0] == 0x42 and 1 <= m[3] <= 9 and m[1] + 256 * m[2] + m[3] <= LIGHTS and not any(m[4 + 3 * m[3]:])
