"""What a Corsair K70 LUX RGB should get, and with another product the keyboards that speak like it. Written from these sources and not from
the driver: OpenRGB CorsairPeripheralController (it decides which messages and lights), OpenLinkHub k70luxrgb and database/keyboard, ckb-next
led_keyboard.c, device_keyboard.c (it decides how the lights are given back) and keymap.c, and the notes of ckb-next/corsair-protocol."""
from v4.core.layout import NAMES

ID, RELEASE, INTERFACE, LIGHTS = "1b1c:1b33", "0100", 1, 132
# The same keyboard's other interfaces, another vendor, and Corsair's Strafe RED (first), K70 RAPIDFIRE RED, K66, K95 Platinum SE, K70 PRO Opto,
# Scimitar, K57, M65 and K100. For those that the driver lights in another way see corsair-keyboard-map.py.
OTHERS = [("1b1c:1b33", "0100", 0), ("1b1c:1b33", "0100", 2), ("1532:1b33", "0100", 1), *((f"1b1c:{product}", "0100", 1) for product in (
    "1b15", "1b3a", "1b41", "1b82", "1bc6", "1b1e", "1b6e", "1b12", "1b7c"))]
DESCRIPTOR = bytes.fromhex("06c2ff0904a101150026ff00954075080902b1020902810209049102c0")  # as seen on real ones
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2.5, 25  # ms between reports, frames in a second: chosen by this project
SAME = 3  # reports of a frame that begin alike: the first part of red, of green and of blue

# The keys in the order of the device, twelve to a line; "-" is none. Keys that the grid lacks have the name of the neighbour that they
# follow: Windows lock (8), mute (20), stop, previous, play, next (32, 44, 56, 68), brightness (137), and of ISO keyboards the key
# beside left Shift (16) and the one beside Enter (114). The right Windows key (101) is at "Fn".
KEYS = """Esc ` Tab Caps LShift LCtrl F12 = Pau KP7 - -
F1 1 Q A LShift Win Prt - KP- KP8 - -
F2 2 W S Z LAlt Scr Bksp KPNum KP9 - -
F3 3 E D X - Pau Del KP/ - - -
F4 4 R F C Space Ins End KP* KP4 - -
F5 5 T G V - Hm PgD KP- KP5 - -
F6 6 Y H B - PgU RShift KPNum KP6 - -
F7 7 U J N RAlt ] RCtrl KP/ KP1 - -
F8 8 I K M Fn \\ ↑ KP* KP2 - -
F9 9 O L , Menu Enter ← KP- KP3 - -
F10 0 P ; . - Enter ↓ KP+ KP0 - -
F11 MINUS [ ' / Pau - → KPEnt KP. - -""".split()
CELL = {i: row * 22 + column for i, name in enumerate(KEYS) if name != "-" for row, column in [NAMES["-" if name == "MINUS" else name]]}
# Lights that are no keys, and whose color they show: left and right logo and the profile light of the K70 LUX RGB, the logo of a Strafe.
EXTRA = {"1b1c:1b33": {47: "F7", 59: "F8", 125: "F2"}, "1b1c:1b20": {125: "Esc"}, "1b1c:1b44": {125: "Esc"}}


def out(*message):
    return "o", bytes([0, *message]).ljust(65, b"\0")


CLOSING = [out(7, 4, 1)] * 2  # ckb-next: it has to be sent twice, nobody knows why


def part(light, rgb, product=ID):
    """The reports when only this light changed: all colors, red, green and blue in 60 + 60 + 24 bytes each, and what ends each."""
    cells = CELL | {i: NAMES[name][0] * 22 + NAMES[name][1] for i, name in EXTRA.get(product, {}).items()}
    sent = []
    for color in range(3):
        values = bytes(rgb[cells[i] * 3 + color] if i in cells else 0 for i in range(144))
        sent += [out(0x7F, 1, 60, 0, *values[:60]), out(0x7F, 2, 60, 0, *values[60:120]), out(0x7F, 3, 24, 0, *values[120:]),
                 out(7, 0x28, color + 1, 3, 2 if color == 2 else 1)]
    return sent


def frame(rgb, product=ID):
    """All reports for a whole frame: the program sets the lights, then the colors."""
    return [out(7, 5, 2, 0, 3)] + part(0, rgb, product)


NEVER = [
    out(14, 1), ("f", out(14, 1)[1]), ("a", bytes(65)), out(14, 0x15, 1), out(14, 0x16, 1), out(14, 0x14, 3, 1, 1, 1, 1), out(14, 0x40, 1),  # reads
    out(255, 1, 60), out(255, 3, 24),
    out(7, 2), out(7, 2, 1), out(7, 2, 0xAA), out(7, 2, 0xF0), out(7, 12, 0xF0, 1), out(7, 13, 0xF0),  # reset, bootloader, firmware
    out(7, 4, 2), out(7, 4), out(7, 4, 3),  # the program gets the keys for brightness and Windows lock: other keyboards need it
    out(7, 0x40, 1, 0, 0x60, 0xC0), out(7, 0x40, 30, 0, *(v for key in range(30) for v in (key, 0xC0))), out(7, 0x40, 30, 0, 0, 0x40),  # keys
    out(7, 10, 0, 0, 1), out(7, 10, 0, 0, 8), out(7, 0x48), out(7, 0x48, 0xA1),  # polling, Windows key and Alt+Tab off
    out(7, 5, 2), out(7, 5, 2, 0, 1), out(7, 5, 2, 0, 2), out(7, 5, 2, 0, 4),  # brightness; mice have 1 there, mats 4
    out(7, 5, 8, 0, 1), out(7, 5, 9, 0, 1),  # side lights of a Strafe, Windows lock of a K55
    out(7, 0x14, 2, 0, 1, 1), out(7, 0x14, 3, 1, 1, 1, 1), out(7, 0x14, 4, 1, 1),  # stores the colors
    out(7, 0x17, 5, 0, *b"lght_00.d"), out(7, 0x17, 8), out(7, 0x17, 9), out(0x7F, 1, 13, 0, 4, 1, 1, 1),  # stores an effect
    out(7, 0x13, 2, 0, 1), out(7, 0x13, 0x10, 1, 255), out(7, 0x15, 1), out(7, 0x16, 1), out(7, 0xAA), out(7, 0xAD, 0, 0, 100),
    out(7, 0x22, 15), out(7, 0x22, 4, 1), out(7, 0x25, 0, 0, 255), out(7, 0x27, 0, 0, 0xD8),  # colors of mats, mice, K55, and in 9 bits
    out(0x7F, 3, 48), out(0x7F, 3, 60), out(0x7F, 4, 36), out(0x7F, 4, 60), out(0x7F, 0, 60), out(0x7F, 1, 61), out(0x7F, 1, 60, 1),
    out(0x7F, 3, 24, 0, *bytes(24), 1), out(7, 0x28, 0, 3, 1), out(7, 0x28, 4, 3, 1), out(7, 0x28, 1, 4, 1), out(7, 0x28, 3, 3, 1),
    out(7, 0x28, 1, 3, 1, 1), out(8, 1, 3, 0, 2), out(8, 6, 0, 9),
    ("o", b""), ("o", bytes(64)), ("o", bytes(65)), ("o", out(7, 5, 2, 0, 3)[1][:-1]), ("o", out(7, 5, 2, 0, 3)[1] + b"\0"),
    ("o", b"\1" + out(7, 5, 2, 0, 3)[1][1:]), ("f", out(7, 5, 2, 0, 3)[1])]


def valid(way, r):
    """Whether the sources know such a report for this keyboard, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1] == 0x7F:
        return r[2:5] in (bytes([1, 60, 0]), bytes([2, 60, 0]), bytes([3, 24, 0])) and not any(r[5 + r[3]:])
    return r[1:6] in (b"\7\5\2\0\3", b"\7\4\1\0\0", b"\7\x28\1\3\1", b"\7\x28\2\3\1", b"\7\x28\3\3\2") and not any(r[6:])
