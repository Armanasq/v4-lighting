"""What a keyboard with VIA should get, one color for all of it. Written from qmk_firmware 8994cbeb (quantum/via.c, rgblight.c, color.c, usb_descriptor.c)
and not from the driver. This one has rgblight (channel 2) and no rgb matrix (channel 3)."""
from fractions import Fraction

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "feed:0002", "0100", 1, 1, 0
GAP, FPS = 1, 30  # ms between reports, frames in a second: chosen by this project
# RawReport with RAW_EPSIZE 32: page FF60, usage 61, 32 bytes in and 32 bytes out, no report number.
DESCRIPTOR = bytes.fromhex("0660ff0961a101 0962150026ff00952075088102 0963150026ff00952075089102 c0")
OTHERS = [("36b0:3081", "0100", 1), ("36b0:31ac", "0100", 1),  # their firmware stores each value
          ("36b0:3081", "0200", 0), ("36b0:31ac", "", 2),
          ("feed:0002", "0100", 1, {"descriptor": DESCRIPTOR.replace(b"\x06\x60\xff", b"\x06\x61\xff")}),
          ("feed:0002", "0100", 1, {"descriptor": DESCRIPTOR.replace(b"\x09\x61\xa1", b"\x09\x62\xa1")})]
EFFECT, BRIGHT, HUE, SAT = 9, 170, 33, 210


def o(*message):
    return "o", bytes([0, *message]).ljust(33, b"\0")


def says(starts, *reply):
    return f"o 00{bytes(starts).hex()} {bytes(reply).ljust(32, bytes(1)).hex()}"


OPENING = [o(1), o(8, 3, 2), o(8, 2, 2), o(8, 2, 1), o(8, 2, 4)]
ANSWERS = [says((1,), 1, 0, 0x0C), says((8, 3), 0xFF, 3, 2),  # FF, id_unhandled, in place of the command: no such channel
           says((8, 2, 2), 8, 2, 2, EFFECT), says((8, 2, 1), 8, 2, 1, BRIGHT), says((8, 2, 4), 8, 2, 4, HUE, SAT)]
# The keyboard sends back what it got. A line can't repeat any color and brightness, so they are 0 here, but not when it is about what was there.
ANSWERS += [says((7, 2, 2, effect), 7, 2, 2, effect) for effect in (1, EFFECT)]
ANSWERS += [says((7, 2, 4, HUE, SAT), 7, 2, 4, HUE, SAT), says((7, 2, 4), 7, 2, 4), says((7, 2, 1, BRIGHT), 7, 2, 1, BRIGHT), says((7, 2, 1), 7, 2, 1)]
# Brightness is read again: with a limit below 255 the firmware rounds down, and then it must be set one higher. This one has no limit.
CLOSING = [o(7, 2, 4, HUE, SAT), o(7, 2, 1, BRIGHT), o(8, 2, 1), o(7, 2, 2, EFFECT)]
# While the light is off the keyboard says 0 for its effect. Setting that later would only switch it off again, with our effect left behind it.
# Version 000B is QMK 0.19.0, whose channel 3 sets the color and speed of channel 2 (via.c lines 707 and 711): with both, neither is lit.
STRANGERS = [([*ANSWERS[:2], says((8, 2, 2), 8, 2, 2, 0)], OPENING[:3]),
             ([says((1,), 1, 0, 0x0C), says((8, 3, 2), 8, 3, 2, 0)], OPENING[:2]),
             ([says((1,), 1, 0, 0x0B), says((8, 3, 2), 8, 3, 2, 7), says((8, 2, 2), 8, 2, 2, 9)], OPENING[:3])]


def hsv(r, g, b):
    """The color for which the firmware's hsv_to_rgb() comes closest, as TASK.md defines it."""
    v, low = max(r, g, b), min(r, g, b)
    s = next((s for s in range(255, -1, -1) if v * (255 - s) >> 8 >= low), 0) if v else 0
    if v == low:
        return 0, s, v
    turn = Fraction(g - b, v - low) % 6 if v == r else 2 + Fraction(b - r, v - low) if v == g else 4 + Fraction(r - g, v - low)
    return int(turn * 255 / 6 + Fraction(1, 2)), s, v


def lit(rgb):
    h, s, v = hsv(*rgb)
    return [o(7, 2, 4, h, s), o(7, 2, 1, v)]


def frame(rgb):
    return [o(7, 2, 2, 1)] + lit(rgb)


def part(light, rgb):
    """What differs from the frame before, colors(1) of families_check.py: (1, 1, 1)."""
    return [new for new, was in zip(lit(rgb), lit(bytes((1, 1, 1)))) if new != was]


def instead(effect, bright, *color):
    return [line for line in ANSWERS if line.split()[1] not in ("00080202", "00080201", "00080204")] + [
        says((8, 2, 2), 8, 2, 2, effect), says((8, 2, 1), 8, 2, 1, bright), says((8, 2, 4), 8, 2, 4, *color)]


# After a crash: effect 1 and the last color, here colors(1) of families_check.py. The brightness is read again in the closing, and then it is the old one.
CRASHED, BACK = instead(1, 1, *hsv(1, 1, 1)[:2]), 2
# Effect 1 too, but another color than ours: somebody has chosen that since.
OTHERWISE = {"answers": instead(1, 99, 77, 200), "frame": frame, "closing": [o(7, 2, 4, 77, 200), o(7, 2, 1, 99), o(8, 2, 1), o(7, 2, 2, 1)]}
NEVER = [
    o(9, 2), o(9, 3), o(9, 2, 1), o(9),                                                       # save
    o(5, 0, 1, 1, 0, 4), o(6), o(0x13, 0, 0, 2, 0, 4), o(0x15, 0, 0, 0, 0, 4),                # write the key map
    o(0x0C), o(0x0D), o(0x0E, 0, 0, 28), o(0x0F, 0, 0, 1, 4), o(0x10),                        # macros
    o(0x0A), o(0x0B), o(2, 3), o(2, 1), o(3, 2, 0, 0, 0, 1), o(3, 5, 1),                      # EEPROM, bootloader, pressed keys, layout, flashing
    o(4, 0, 1, 1), o(0x11), o(0x12, 0, 0, 28), o(0x14), o(0xFE, 0), o(0xA8, 2), o(0),  o(0xFF),
    o(7, 0, 1, 1), o(7, 1, 1, 100), o(7, 4, 1, 1), o(7, 5, 1, 100), o(7, 0x41, 1), o(8, 1, 1), o(8, 0, 1), o(8, 0x40),  # other channels
    o(7, 2, 3, 100), o(7, 2, 0, 1), o(7, 2, 5, 1), o(8, 2, 3), o(8, 2, 0),                    # speed and unknown values
    o(7, 2, 2, 64), o(7, 3, 2, 64), o(7, 2, 2, 255), o(7, 3, 2, 255),                         # effects that no keyboard has
    o(1, 1), o(8, 2, 2, 1), o(8, 2, 4, 0, 0, 1), o(7, 2, 2, 1, 1), o(7, 2, 1, 100, 1), o(7, 2, 4, 10, 20, 1), ("o", o(7, 2, 4, 10, 20)[1][:-1] + b"\1"),
    ("o", o(1)[1][:-1]), ("o", o(1)[1] + b"\0"), ("o", b"\1" + o(1)[1][1:]), ("o", o(1)[1][1:]), ("o", b""), ("o", b"\0"),
    ("f", o(1)[1]), ("a", o(1)[1]), ("a", bytes(33))]


def valid(way, r):
    """Whether it is one of the messages above, on channel 2 or 3: the report alone doesn't tell which one the keyboard has."""
    if way != "o" or len(r) != 33 or r[0]:
        return False
    command, m = r[1], r[2:]
    if command == 1:
        return not any(m)
    if command not in (7, 8) or m[0] not in (2, 3) or m[1] not in (1, 2, 4):
        return False
    if command == 8:
        return not any(m[2:])
    # The rgb matrix keeps its effect in 6 bits. The sources given don't say how many rgblight has; both take the last one for a number too large.
    return (m[1] != 2 or m[2] <= 63) and not any(m[4 if m[1] == 4 else 3:])
