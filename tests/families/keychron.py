"""What a Keychron keyboard with per-key colors should get, written from Keychron's firmware 57e682ca (keychron_rgb.c, keychron_raw_hid.c, per_key_rgb.c,
rgb_matrix.c, via.c) and from QMK's usb_descriptor.c, not from the driver. The replies are what these files answer to the messages in OPENING."""
from fractions import Fraction

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "3434:0e20", "0100", 1, 21, 0
GAP, FPS = 1, 30  # ms between reports, frames in a second: chosen by this project
# RawReport with RAW_EPSIZE 32: page FF60, usage 61, 32 bytes in and 32 bytes out, no report number.
DESCRIPTOR = bytes.fromhex("0660ff0961a101 0962150026ff00952075088102 0963150026ff00952075089102 c0")
OTHERS = [("feed:0e20", "0100", 1), ("3435:0e20", "0100", 1), ("36b0:0e20", "0100", 1), ("1532:0e20", "0100", 1),
          ("3434:0e20", "0100", 1, {"descriptor": DESCRIPTOR.replace(b"\x06\x60\xff", b"\x06\x61\xff")}),
          ("3434:0e20", "0100", 1, {"descriptor": DESCRIPTOR.replace(b"\x09\x61\xa1", b"\x09\x62\xa1")})]

# NONE, SOLID_COLOR, the 21 animations of the info.json files, then PER_KEY_RGB and MIXED_RGB of rgb_matrix_kb.inc.
PER_KEY, LAST = 23, 24
EFFECT, BRIGHT, TYPE = 5, 180, 1  # what is there: any effect, and per-key breathing
COLORS = [(7 * i + 3, 255 - 5 * i, 100 + i) for i in range(LIGHTS)]  # h, s, v
_ = 0xFF
MATRIX = [[0, 1, 2, 3, 4, 5], [11, 10, 9, 8, 7, 6], [12, _, 13, 14, 15, _], [16, 17, 17, _, 18, 19]]  # 17 is under two keys, 20 under none
CODES = {0: 0x29, 1: 0x14, 2: 0x1A, 3: 0x08, 4: 0x15, 5: 0x17, 11: 0x04, 10: 0x16, 9: 0x07, 8: 0x09, 7: 0x0A, 6: 0x0B, 12: 0x1D, 13: 0x1B, 14: 0x06,
         15: 0x19, 16: 0xE0, 17: 0x2C, 18: 0x5221, 19: 0xE7}  # 0x5221: MO(1)
# rgb_get_led_idx() refuses only rows > MATRIX_ROWS. Row 4 of 4 is read from behind matrix_co, where g_led_config has x and y of the lights: here
# (0, 0), (20, 0), (40, 0). The 20 looks like the light without a key; the key map has no row 4 and answers KC_NO.
BEHIND = [0, 0, 20, 0, 40, 0]
LIGHT_PLACES = [(-1, -1, CODES.get(i, 0) if CODES.get(i, 0) <= 0xE7 else 0) for i in range(LIGHTS)]


def o(*message):
    return "o", bytes([0, *message]).ljust(33, b"\0")


def says(starts, *reply):
    return f"o 00{bytes(starts).hex()} {bytes(reply).ljust(32, bytes(1)).hex()}"


def packet(first, colors):
    some = colors[first:first + 9]
    return o(0xA8, 0x0A, first, len(some), *(value for color in some for value in color))


FIRSTS = range(0, LIGHTS, 9)
OPENING = [o(0xA2), o(0xA8, 1), o(0xA8, 5), o(8, 3, 2), o(8, 3, 1), o(0xA8, 7)]
ANSWERS = [says((0xA2,), 0xA2, 0, 0xF7, 3), says((0xA8, 1), 0xA8, 1, 0, 1, 0), says((0xA8, 5), 0xA8, 5, 0, LIGHTS), says((8, 3, 2), 8, 3, 2, EFFECT),
           says((8, 3, 1), 8, 3, 1, BRIGHT), says((0xA8, 7), 0xA8, 7, 0, TYPE)]
for first in FIRSTS:
    some = COLORS[first:first + 9]
    OPENING += [o(0xA8, 9, first, len(some))]
    ANSWERS += [says((0xA8, 9, first, len(some)), 0xA8, 9, 0, *(value for color in some for value in color))]
known = set()
for row, lights in enumerate(MATRIX + [BEHIND]):
    # The answer goes over the mask. Behind the last column it is 0, as sent: that is no light 0.
    OPENING += [o(0xA8, 6, row, 0xFF, 0xFF, 0xFF)]
    ANSWERS += [says((0xA8, 6, row), 0xA8, 6, 0, *lights)]
    for column, light in enumerate(lights):
        if light < LIGHTS and light not in known:
            known.add(light)
            code = CODES[light] if row < len(MATRIX) else 0
            OPENING += [o(4, 0, row, column)]
            ANSWERS += [says((4, 0, row, column), 4, 0, row, column, code >> 8, code & 0xFF)]
# Light 20 got no key, so row 5 is asked, and that is refused: 1 instead of 0, and the mask is still there.
OPENING += [o(0xA8, 6, 5, 0xFF, 0xFF, 0xFF)]
ANSWERS += [says((0xA8, 6, 5), 0xA8, 6, 1, 0xFF, 0xFF, 0xFF)]
# The keyboard sends back what it got, in its own messages with 0 for success in place of the first value. A line can't repeat colors and brightness,
# so they are 0 here.
ANSWERS += [says((7, 3, 2, effect), 7, 3, 2, effect) for effect in (PER_KEY, EFFECT)] + [says((7, 3, 1, BRIGHT), 7, 3, 1, BRIGHT), says((7, 3, 1), 7, 3, 1)]
ANSWERS += [says((0xA8, 8), 0xA8, 8, 0)] + [says((0xA8, 0x0A, first), 0xA8, 0x0A, 0, min(9, LIGHTS - first)) for first in FIRSTS]
CLOSING = [o(0xA8, 8, TYPE)] + [packet(first, COLORS) for first in FIRSTS] + [
    o(7, 3, 1, BRIGHT), o(8, 3, 1), o(7, 3, 2, EFFECT)]  # read again, because with a limit below 255 the firmware rounds down
# While the light is off the keyboard says 0 for its effect. Setting that later would only switch it off again, with effect 23 left behind it.
STRANGERS = [([*ANSWERS[:3], says((8, 3, 2), 8, 3, 2, 0)], OPENING[:4])]


def hsv(r, g, b):
    """The color for which the firmware's hsv_to_rgb() comes closest, as TASK.md defines it."""
    v, low = max(r, g, b), min(r, g, b)
    s = next((s for s in range(255, -1, -1) if v * (255 - s) >> 8 >= low), 0) if v else 0
    if v == low:
        return 0, s, v
    turn = Fraction(g - b, v - low) % 6 if v == r else 2 + Fraction(b - r, v - low) if v == g else 4 + Fraction(r - g, v - low)
    return int(turn * 255 / 6 + Fraction(1, 2)), s, v


def lit(rgb):
    """The packets and the brightness."""
    colors, before = [], (0, 0)
    for i in range(LIGHTS):
        h, s, v = hsv(*rgb[i * 3:][:3])
        before = (h, s) if v else before
        colors.append((*before, v))
    return [packet(first, colors) for first in FIRSTS] + [o(7, 3, 1, max(v for h, s, v in colors))]


def frame(rgb):
    return [o(7, 3, 2, PER_KEY), o(0xA8, 8, 0)] + lit(rgb)


def part(light, rgb):
    """What differs from the frame before, which had colors(LIGHTS) of families_check.py in this light."""
    before = bytes((1 + light % 251, 1 + light * 7 % 241, 1 + (light // 251 * 50 + light * 13) % 239))
    old = lit(rgb[:light * 3] + before + rgb[light * 3 + 3:])
    return [new for new, was in zip(lit(rgb), old) if new != was]


def instead(*lines):
    """The answers, but other ones to these questions."""
    return [line for line in ANSWERS if line.split()[1] not in {new.split()[1] for new in lines}] + list(lines)


# After a crash: effect 23, type 0, the colors and the brightness of the last frame, here colors(LIGHTS) of families_check.py. The brightness is read again
# in the closing, and then it is the old one.
SHOWN = lit(bytes(v for i in range(LIGHTS) for v in (1 + i % 251, 1 + i * 7 % 241, 1 + (i // 251 * 50 + i * 13) % 239)))
CRASHED = instead(says((8, 3, 2), 8, 3, 2, PER_KEY), says((8, 3, 1), 8, 3, 1, SHOWN[-1][1][4]), says((0xA8, 7), 0xA8, 7, 0, 0),
                  *(says((0xA8, 9, *some[1][3:5]), 0xA8, 9, 0, *some[1][5:5 + 3 * some[1][4]]) for some in SHOWN[:-1]))
BACK = CLOSING.index(o(7, 3, 1, BRIGHT)) + 1
# Per-key colors too, but of another type than ours and than the one before: somebody has chosen that since.
OTHERWISE = {"answers": instead(says((8, 3, 2), 8, 3, 2, PER_KEY), says((8, 3, 1), 8, 3, 1, 90), says((0xA8, 7), 0xA8, 7, 0, 2)), "frame": frame,
             "closing": [o(0xA8, 8, 2)] + [packet(first, COLORS) for first in FIRSTS] + [o(7, 3, 1, 90), o(8, 3, 1), o(7, 3, 2, PER_KEY), o(7, 3, 1, 90), o(8, 3, 1)]}
COLOR = (10, 20, 30)
NEVER = [
    o(0xA8, 2), o(9, 3), o(9, 3, 1), o(9, 2),                                                 # save
    o(5, 0, 1, 1, 0, 4), o(6), o(0x13, 0, 0, 2, 0, 4), o(0x15, 0, 0, 0, 0, 4),                # write the key map
    o(0x0C), o(0x0D), o(0x0E, 0, 0, 28), o(0x0F, 0, 0, 1, 4), o(0x10),                        # macros
    o(0x0A), o(0x0B), o(2, 3), o(3, 2, 0, 0, 0, 1), o(3, 5, 1), o(0x12, 0, 0, 28),            # EEPROM, bootloader, pressed keys, layout, flashing
    o(0xA7, 0x11), o(0xA7, 4, 1), o(0xA7, 0x13, 1), o(0xA9, 0x10), o(0xAA), o(0xAB, 1), o(0xA0), o(0xA3),  # reset, settings, key switches, radio, test
    o(0xA8, 0x0A, 21, 1, *COLOR), o(0xA8, 0x0A, 20, 2, *COLOR * 2), o(0xA8, 0x0A, 13, 9, *COLOR * 9), o(0xA8, 0x0A, 255, 1, *COLOR),  # past the lights:
    o(0xA8, 0x0A, 250, 9, *COLOR * 9), o(0xA8, 0x0A, 0, 10, *COLOR * 9), o(0xA8, 0x0A, 0, 255), o(0xA8, 0x0A, 0, 0),  # the firmware does not check that
    o(0xA8, 9, 21, 1), o(0xA8, 9, 20, 2), o(0xA8, 9, 13, 9), o(0xA8, 9, 0, 10), o(0xA8, 9, 0, 0), o(0xA8, 9, 0, 9, 1),
    o(0xA8, 0x0A, 0, 1, *COLOR, 1), ("o", o(0xA8, 0x0A, 0, 9, *COLOR * 9)[1][:-1] + b"\1"),   # a byte behind the colors
    o(0xA8, 8, 5), o(0xA8, 8, 255), o(0xA8, 8, 0, 1), o(7, 3, 2, 25), o(7, 3, 2, 255), o(7, 3, 2, 23, 1), o(7, 3, 1, 100, 1),  # types and effects
    o(0xA8, 0), o(0xA8, 3), o(0xA8, 4, 0, 0, 0, 255), o(0xA8, 0x0D, 0, 1, 1), o(0xA8, 0x0F, 0, 0, 1, 5), o(0xA8, 0x10),  # indicators, mixed effects
    o(7, 3, 3, 100), o(7, 3, 4, 10, 20), o(7, 2, 1, 100), o(7, 1, 1, 100), o(7, 0, 1, 1), o(8, 3, 3), o(8, 3, 1, 1),
    o(0xA8, 6, 0), o(0xA8, 6, 0, 0xFF, 0xFF, 0xFF, 1), o(0xA8, 6, 0, 0xFF, 0xFF, 0xFE), o(0xA8, 1, 1), o(0xA8, 5, 1), o(0xA8, 7, 1), o(0xA2, 1),
    o(4, 1, 1, 1), o(4, 0, 1, 24), o(4, 0, 1, 1, 1), o(0), o(0xFF),
    ("o", o(0xA2)[1][:-1]), ("o", o(0xA2)[1] + b"\0"), ("o", b"\1" + o(0xA2)[1][1:]), ("o", o(0xA2)[1][1:]), ("o", b""), ("o", b"\0"),
    ("f", o(0xA2)[1]), ("a", o(0xA2)[1]), ("a", bytes(33))]


def valid(way, r):
    """Whether it is one of the messages above, for lights that exist."""
    if way != "o" or len(r) != 33 or r[0]:
        return False
    command, m = r[1], r[2:]
    if command == 0xA2:
        return not any(m)
    if command == 4:  # layer 0, and a column that the 3 bytes of the mask can ask for
        return m[0] == 0 and m[2] < 24 and not any(m[3:])
    if command == 8:
        return m[0] == 3 and m[1] in (1, 2) and not any(m[2:])
    if command == 7:
        return m[0] == 3 and (m[1] == 1 or m[1] == 2 and m[2] <= LAST) and not any(m[3:])
    if command != 0xA8:
        return False
    if m[0] in (1, 5, 7):
        return not any(m[1:])
    if m[0] == 6:
        return m[2:5] == b"\xff\xff\xff" and not any(m[5:])
    if m[0] == 8:
        return m[1] < 5 and not any(m[2:])
    return m[0] in (9, 10) and 1 <= m[2] <= 9 and m[1] + m[2] <= LIGHTS and not any(m[3 + (3 * m[2] if m[0] == 10 else 0):])
