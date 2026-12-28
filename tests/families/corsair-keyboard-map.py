"""What a Corsair K70 RGB MK.2 should get, and the ten others whose keys need a list before their lights can be set. Written from these sources and
not from the driver: ckb-next device_keyboard.c setactive_kb() (it decides the messages before the colors and their order), device.h and keymap.c
(what a key gets), led_keyboard.c (the colors of each kind), OpenRGB CorsairPeripheralController (lights of each product) and OpenLinkHub k70mk2, k55
and k95platinum (which agree on the length of the colors)."""
from pathlib import Path
from runpy import run_path

OLD = run_path(str(Path(__file__).with_name("corsair_keyboard.py")))  # the keyboards that need no list: the same places, colors and forbidden messages
NAMES, out = OLD["NAMES"], OLD["out"]
ID, RELEASE, INTERFACE, LIGHTS = "1b1c:1b49", "0100", 1, 132
DESCRIPTOR, ANSWERS, OPENING, VERSION, GAP = OLD["DESCRIPTOR"], [], [], 0, 2.5
# Its other interfaces, another vendor, and Corsair's MM800, Glaive, K100, M65, K95 Platinum SE, K70 PRO Opto, Scimitar and K66.
OTHERS = [("1b1c:1b49", "0100", 0), ("1b1c:1b49", "0100", 2), ("1532:1b49", "0100", 1), *((f"1b1c:{product}", "0100", 1) for product in (
    "1b3b", "1b34", "1b7c", "1b12", "1b82", "1bc6", "1b1e", "1b41"))]
CLOSING = OLD["CLOSING"]

# ckb-next, setactive_kb(kb, 0): 0x80 for every key, and the keyboard's own action for light, lock, mr, m1, m2, m3.
ACTION = {0x89: 1, 0x08: 8, 0x0B: 9, 0x17: 10, 0x23: 11, 0x2F: 12}
KEYS = [(key, ACTION.get(key, 0x80)) for key in range(152)]
BEGIN = [out(7, 4, 2), *(out(7, 0x40, len(KEYS[i:i + 30]), 0, *(v for pair in KEYS[i:i + 30] for v in pair)) for i in range(0, 152, 30)), out(7, 5, 2, 0, 3)]
assert [r[3] for _, r in BEGIN[1:7]] == [30, 30, 30, 30, 30, 2] and BEGIN[6][1][5:9] == bytes([150, 0x80, 151, 0x80])

LOGOS = {47: "F7", 59: "F8", 125: "F2"}  # as on a K70 LUX RGB
SIDE = [f"row {i}" for i in range(6)]
BAR = (0x90, 0x91, 0x92, 0x9E, 0xA0, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9A, 0x9B, 0x9F, 0xA2, 0xA1, 0x9C, 0x9D)  # topbar1 to 19
PLATINUM = LOGOS | dict(zip((0x0A, 0x16, 0x22, 0x2E, 0x3A, 0x46), SIDE)) | {light: ("bar", i) for i, light in enumerate(BAR)}
MACROS = (0x0A, 0x16, 0x22, 0x2E, 0x3A, 0x46, 0x52, 0x5E, 0x6A, 0x76, 0x3B, 0x47, 0x53, 0x5F, 0x6B, 0x77, 0x83, 0x8F)  # G1 to G18, three in a row
K95 = {light: SIDE[i // 3] for i, light in enumerate(MACROS)} | {0x0B: "Esc", 0x17: "F1", 0x23: "F2", 0x2F: "F3"}
KIND, EXTRA = "24 bits", LOGOS


def place(name):
    """The number of a cell of the 6 x 22 grid."""
    if name[0] == "bar":  # 19 lights over 22 columns
        return int(name[1] * 21 / 18 + .5)
    return int(name[4:]) * 22 if name.startswith("row") else NAMES[name][0] * 22 + NAMES[name][1]


def drawn(rgb):
    if KIND == "zones":  # led_keyboard.c makergb_k55()
        return [out(7, 0x25, 0, 0, *rgb)]
    cells = OLD["CELL"] | {light: place(name) for light, name in EXTRA.items()}
    values = [[rgb[cells[i] * 3 + color] if i in cells else 0 for i in range(168)] for color in range(3)]
    if KIND == "9 bits":  # makergb_512(): of two keys the second in the high half, 7 is dark
        packed = [(7 - (one[i + 1] >> 5)) << 4 | (7 - (one[i] >> 5)) for one in values for i in range(0, 144, 2)]
        return [out(0x7F, n + 1, size, 0, *packed[n * 60:n * 60 + size]) for n, size in enumerate((60, 60, 60, 36))] + [out(7, 0x27, 0, 0, 0xD8)]
    return [report for color, one in enumerate(values) for report in (
        out(0x7F, 1, 60, 0, *one[:60]), out(0x7F, 2, 60, 0, *one[60:120]), out(0x7F, 3, 48, 0, *one[120:]), out(7, 0x28, color + 1, 3, 2 if color == 2 else 1))]


def part(light, rgb):
    return drawn(rgb)


def frame(rgb):
    return BEGIN + drawn(rgb)


def after(way, report):
    """ckb-next rests 30 ms after 07 04 and after 07 05 02."""
    return 30 if report[1:3] in (b"\7\4", b"\7\5") else 0


FPS, SAME = 25, 3  # SAME: reports of a frame that begin alike


def choose(variant):
    global ID, KIND, EXTRA, LIGHTS, NEVER, SAME, MORE
    ID, KIND, EXTRA = {"platinum": ("1b1c:1b2d", "24 bits", PLATINUM), "k95": ("1b1c:1b11", "9 bits", K95), "k70": ("1b1c:1b13", "9 bits", {}),
                       "k65": ("1b1c:1b17", "9 bits", {}), "k55": ("1b1c:1b3d", "zones", {})}[variant]
    LIGHTS = 3 if KIND == "zones" else 132
    SAME = 3 if KIND == "24 bits" else 1
    NEVER, MORE = never(), []


VARIANTS = ["platinum", "k95", "k70", "k65", "k55"]
# Refused for the others too, but for what these keyboards need. And lists that leave out a key, report keys to us, or are cut short.
ALLOWED = {"24 bits": [(0x7F, 3, 48)], "9 bits": [(0x7F, 3, 60), (0x7F, 4, 36), (7, 0x27, 0, 0, 0xD8)], "zones": [(7, 0x25, 0, 0, 255)]}


def never():
    mine = [out(7, 4, 2), *(out(*message) for message in ALLOWED[KIND])]
    wrong = [out(7, 0x40, 30, 0, *(v for key in range(30) for v in (key, 0x80))), out(7, 0x40, 30, 0, *(v for key in range(30) for v in (key, 0x40))),
             out(7, 0x40, 1, 0, 0x89, 1), out(7, 0x40, 2, 0, 150, 0x80), out(7, 0x40, 29, 0, *BEGIN[1][1][5:63]), out(7, 0x40, 0), out(7, 4, 2, 0, 1),
             out(0x7F, 3, 24), out(7, 0x25, 0, 0, *bytes(9), 1), out(7, 0x27, 0, 0, 0xD9), out(0x7F, 1, 60, 0, 8), out(0x7F, 1, 60, 0, 0x80)]
    if KIND == "24 bits":
        wrong = wrong[:-2]  # there these are colors
    if KIND == "zones":
        wrong += [out(0x7F, 1, 60), out(7, 0x28, 1, 3, 1)]
    return [one for one in OLD["NEVER"] if one not in mine] + wrong


NEVER = never()


class Sister:
    """The products that get exactly what a K70 RGB MK.2 gets."""
    RELEASE, INTERFACE, DESCRIPTOR, ANSWERS, OPENING, LIGHTS, CLOSING = "0100", 1, DESCRIPTOR, [], [], 132, CLOSING
    frame = staticmethod(lambda rgb: BEGIN + drawn(rgb))

    def __init__(self, number):
        self.ID = number


MORE = [Sister(f"1b1c:{number}") for number in ("1b38", "1b48", "1b4f", "1b55", "1b6b")]


def valid(way, r):
    """Whether the sources know such a report for this keyboard, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if (way, r) in BEGIN + CLOSING:
        return True
    if r[1] == 0x7F and KIND == "9 bits":
        return r[2:5] in (bytes([1, 60, 0]), bytes([2, 60, 0]), bytes([3, 60, 0]), bytes([4, 36, 0])) and not any(r[5 + r[3]:]) and all(v >> 4 < 8 and v % 16 < 8 for v in r[5:])
    if r[1] == 0x7F and KIND == "24 bits":
        return r[2:5] in (bytes([1, 60, 0]), bytes([2, 60, 0]), bytes([3, 48, 0])) and not any(r[5 + r[3]:])
    if KIND == "zones":
        return r[1:5] == b"\7\x25\0\0" and not any(r[14:])
    return r[1:6] in ((b"\7\x27\0\0\xd8",) if KIND == "9 bits" else (b"\7\x28\1\3\1", b"\7\x28\2\3\1", b"\7\x28\3\3\2")) and not any(r[6:])
