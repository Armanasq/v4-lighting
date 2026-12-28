"""What a Corsair K57 RGB should get by cable, and the twenty-two other keyboards of the newer protocol. Written from these sources and not from the
driver: OpenLinkHub's devices k57rgbWU to k100 (setSoftwareMode, initLeds, writeColorBuffer and the lengths) and its database/keyboard (packetIndex: which
light is which key; three times that where the colors are RGB, and four less where its header is four longer), OpenRGB
CorsairPeripheralV2Devices.cpp (it agrees, and is the only one for the K60 TKL, K60 SE and the white K70 PRO Mini), ckb-next device_bragi.c.
By hand, a K57 whose A alone is red: 08 06 00 9b 01 00 00, then byte 4 of the 411 is ff. A K70 CORE: 08 06 01 73 01 00 00, 12 00, then
byte 12 is ff."""
from pathlib import Path
from runpy import run_path

from v4.core.layout import NAMES

MOUSE = run_path(str(Path(__file__).with_name("corsair-bragi-mouse.py")))
message, described, answers = MOUSE["message"], MOUSE["described"], MOUSE["answers"]
RELEASE, INTERFACE, VERSION, GAP, FPS = "0100", 1, 0, 2.5, 25
# The number of a light is that of its key in the USB standard: 4 is A. Those after 100 are Corsair's own.
KEYS = dict(enumerate("""A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 1 2 3 4 5 6 7 8 9 0 Enter Esc Bksp Tab Space - = [ ] \\ Enter ; ' ` , . / Caps
F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau Ins Hm PgU Del End PgD → ← ↓ ↑ KPNum KP/ KP* KP- KP+ KPEnt KP1 KP2 KP3 KP4 KP5 KP6 KP7 KP8 KP9 KP0 KP. LShift Menu""".split(), 4))
KEYS |= dict(enumerate("LCtrl LShift LAlt Win RCtrl RShift RAlt Fn".split(), 105)) | {122: "Fn"}
MEDIA = {102: "KP-", 123: "KPNum", 126: "KP/", 124: "KP*", 125: "KP-", 113: "F2", 114: "F3", 128: "F1"}  # mute, stop, previous, play, next, brightness, lock, profile
MACROS = {131 + i: (i, 0) for i in range(6)}
SHORT = {123: "F1", 126: "F2", 124: "F3", 125: "F4", 102: "Pau", 113: "F2", 114: "F3", 128: "F1"}  # a keyboard without a number pad
SPACE = {0: "Space", 1: "Space"}
# 27 lights around the keys of a K70 PRO Mini, clockwise from the back left corner, as rows and columns of the full grid
RING = SPACE | dict(enumerate([*((1, 1 + i * 13 // 9) for i in range(10)), *((1 + i * 4 // 3, 14) for i in range(4)), *((5, 14 - i * 13 // 8) for i in range(9)),
                               *((5 - i * 4 // 3, 1) for i in range(4))], 59))
PRO = MEDIA | {137: "F7", 138: "F7", 140: "Space", 141: "Space"}
K95 = MEDIA | MACROS | {137 + i: (0, int(i * 21 / 18 + .5)) for i in range(19)}
K100 = MEDIA | MACROS | {137: "F2"} | {138 + i: (0, i) for i in range(22)} | {160 + i: (i * 6 // 11, 0) for i in range(11)} | {
    171 + i: (i * 6 // 11, 21) for i in range(11)} | {182 + i: (0, 0) for i in range(8)} | {190: "F7", 191: "F8", 192: "F9"}
FULL, TKL, SMALL = (6, 22, 0, 0), (6, 17, 0, 1), (5, 14, 1, 1)  # rows, columns, and which of the full grid is the first
# product: lights in a frame, the length of a report, whether it is RGB for each light on number 1, the grid, and what the lights are that are no usual keys
BOARDS = {"1b6e": (137, 64, 0, FULL, MEDIA | MACROS), "1ba1": (137, 64, 0, FULL, MEDIA | MACROS), "1ba0": (137, 64, 0, FULL, MEDIA | MACROS), "1b8d": (123, 64, 0, FULL, MEDIA),
          "1bad": (137, 64, 0, FULL, MEDIA | MACROS), "1bc7": (123, 64, 0, TKL, SHORT), "1bed": (123, 64, 0, TKL, SHORT), "1b89": (156, 64, 0, FULL, K95),
          "1baf": (123, 1024, 1, SMALL, SPACE), "1bb6": (123, 1024, 1, SMALL, RING), "1bd3": (123, 1024, 1, SMALL, RING), "1bfd": (123, 64, 1, FULL, MEDIA),
          "2b01": (125, 64, 1, TKL, SHORT), "1b73": (129, 1024, 1, TKL, SHORT | {1: "F6", 3: "F7"}), "1bb9": (129, 1024, 1, TKL, SHORT | {1: "F6", 3: "F7"}),
          "1bb3": (142, 1024, 1, FULL, PRO), "1bc4": (142, 1024, 1, FULL, PRO), "1bc6": (142, 1024, 1, FULL, PRO), "1bd4": (142, 1024, 1, FULL, PRO),
          "1b7c": (193, 1024, 1, FULL, K100), "1bc5": (193, 1024, 1, FULL, K100), "1b7d": (193, 1024, 1, FULL, K100)}


class Board:
    RELEASE, INTERFACE = RELEASE, INTERFACE

    def __init__(self, product):
        self.ID, self.number = f"1b1c:{product}", int(product, 16)
        if product == "1ba4":  # K55 PRO: five zones, and before them the light for Windows lock, which stays dark
            self.count, self.size, self.triples, self.LIGHTS, self.places = 6, 64, 0, 5, {i + 1: i for i in range(5)}
        else:
            self.count, self.size, self.triples, (rows, columns, top, left), more = BOARDS[product]
            self.LIGHTS, names = rows * columns, KEYS | more | ({41: "`"} if top else {})
            cells = {i: NAMES[name] if isinstance(name, str) else name for i, name in names.items() if i < self.count}
            self.places = {i: (row - top) * columns + column - left for i, (row, column) in cells.items() if row >= top and left <= column < left + columns}
        self.lights = self.triples, 0x22 if self.triples else 1
        self.DESCRIPTOR, self.ANSWERS = described(self.size), answers(product, self.size, *self.lights)
        self.OPENING, self.CLOSING = [self.out(8, 2, 0x12)], [self.out(8, 5, 1, self.lights[0]), self.out(8, 1, 3, 0, 1)]

    def out(self, *values):
        return message(self.size, *values)

    def part(self, light, rgb):
        """All colors: their length, as many as the first report takes, and the rest."""
        each = [rgb[self.places[i] * 3:self.places[i] * 3 + 3] if i in self.places else bytes(3) for i in range(self.count)]
        data = b"\x12\0" + b"".join(each) if self.triples else bytes(one[color] for color in range(3) for one in each)
        first, more = self.size - 7, self.size - 3
        return [self.out(8, 6, self.triples, len(data) & 255, len(data) >> 8, 0, 0, *data[:first]),
                *(self.out(8, 7, self.triples, *data[i:i + more]) for i in range(first, len(data), more))]

    def frame(self, rgb):
        return [self.out(8, 1, 3, 0, 2), self.out(8, 13, *self.lights), *self.part(0, rgb)]


def is_(product):
    global ID, LIGHTS, DESCRIPTOR, ANSWERS, OPENING, CLOSING, out, part, frame, NEVER, OTHERS, REFUSED, me
    me = Board(product)
    ID, LIGHTS, DESCRIPTOR, ANSWERS, OPENING, CLOSING, out, part, frame = me.ID, me.LIGHTS, me.DESCRIPTOR, me.ANSWERS, me.OPENING, me.CLOSING, me.out, me.part, me.frame
    # Its other interfaces, another vendor, and Corsair's K70 LUX RGB, K95 Platinum SE, Katar Pro V2, a receiver, MM700, K55 Core and K100 AIR.
    OTHERS = [(ID, "0100", 0), (ID, "0100", 2), ("1532" + ID[4:], "0100", 1), *((f"1b1c:{number}", "0100", 1) for number in (
        "1b33", "1b82", "1bba", "1ba6", "1b9b", "1bfe", "1bab"))]
    length, handle, resource = me.count * 3 + 2 * me.triples, *me.lights
    low, high = length & 255, length >> 8
    whole = frame(bytes(LIGHTS * 3))
    REFUSED = [([f"o 00{begins} 00{begins[2:4]}05" + "00" * (me.size - 3), *(line for line in ANSWERS if not line.startswith(f"o 00{begins} "))], tried)
               for begins, tried in (("08010300", [whole[0], CLOSING[1]]), (f"080d{handle:02x}{resource:02x}", [*whole[:2], CLOSING[1]]))]
    NEVER = [
        *(out(8, 2, what) for what in (1, 2, 3, 0x0F, 0x10, 0x13, 0x36, 0x41, 0x44, 0x4A, 0x5F)), ("a", bytes(65)),  # other reads
        out(8, 1, 1, 0, 4), out(8, 1, 2, 0, 0xE8, 3), out(8, 1, 0x44, 0, 3), out(8, 1, 0x4A, 0, 1), out(8, 1, 0x3A, 1), out(8, 1, 0x0D, 0, 1), out(8, 1, 0x37, 0, 1),  # polling, brightness, lock, radio, sleep
        out(8, 1, 3), out(8, 1, 3, 0, 3), out(8, 1, 3, 0, 4), out(8, 1, 3, 0, 2, 1), out(8, 1, 3, 1, 2),
        out(8, 13, 1, 2), out(8, 13, 2, 2), out(8, 13, 0, 2), out(8, 13, 0, 0x2E), out(8, 13, 1 - handle, resource), out(8, 13, handle, 0x23 - resource), out(8, 5, 1, 2), out(8, 5, 1, 1 - handle),
        out(8, 6, 1 - handle, 137, 0, 0, 0, *[1] * 50), out(8, 6, 2, 137, 0, 0, 0, 1), out(8, 6, 1, 8, 0, 0, 0, *[1] * 8), out(8, 7, 1 - handle, 1), out(8, 7, 2, 1),  # tables of keys
        out(8, 6, handle, low + 1, high, 0, 0, 0x12), out(8, 6, handle, low - 1, high, 0, 0, 0x12), out(8, 6, handle, low, high, 1, 0, 0x12), out(8, 6, handle, low, high + 1, 0, 0, 0x12),
        out(8, 8), out(8, 8, 1), out(8, 9), out(8, 9, 1), out(9, 1, 3, 0, 2), out(9, 13, *me.lights), out(0x80, 1, 3, 0, 2), out(0x80, 6, 0, low, high),
        out(7, 4, 2), out(7, 5, 2, 0, 3), out(7, 0x40, 1, 0, 1, 0xC0), out(7, 2, 0xAA), out(14, 1),  # the older keyboards
        ("o", b""), ("o", bytes(64)), ("o", bytes(me.size + 1)), ("o", whole[0][1][:-1]), ("o", whole[0][1] + b"\0"), ("o", b"\1" + whole[0][1][1:]), ("f", whole[0][1])]
    if len(whole) == 3:
        NEVER += [out(8, 7, handle), out(8, 7, handle, 1)]  # one report is enough
    if me.triples:
        NEVER += [out(8, 6, handle, low, high, 0, 0), out(8, 6, handle, low, high, 0, 0, 0x2B), out(8, 6, handle, low, high, 0, 0, 0x12, 1)]
    if me.size == 1024:
        NEVER += [out(8, 6, handle, low, high, 0, 0, 0x12, 0, *bytes(length - 2), 1)]


is_("1b6e")
assert part(0, bytes(68 * 3) + b"\xff" + bytes(63 * 3 + 2))[0] == out(*bytes.fromhex("0806009b010000" "00000000ff"))
_core = Board("1bfd")
assert _core.part(0, bytes(68 * 3) + b"\xff" + bytes(63 * 3 + 2))[0] == message(64, *bytes.fromhex("08060173010000" "1200" + "00" * 12 + "ff"))
assert [len(Board(p).part(0, bytes(396))) for p in ("1b6e", "1b89", "1bfd", "1b7c")] == [7, 8, 7, 1]
VARIANTS = ["k95", "core", "k100", "mini", "tkl", "k55"]
MORE = [Board(product) for product in [*BOARDS, "1ba4"] if product != "1b6e"]


def choose(variant):
    global MORE
    is_({"k95": "1b89", "core": "1bfd", "k100": "1b7c", "mini": "1bb6", "tkl": "1b73", "k55": "1ba4"}[variant])
    MORE = []


def valid(way, r):
    """Whether the sources know such a report for this keyboard, apart from the driver's own list."""
    if way != "o" or len(r) != me.size + 1 or r[0]:
        return False
    length = me.count * 3 + 2 * me.triples
    if r[1:8] == bytes((8, 6, me.triples, length & 255, length >> 8, 0, 0)):
        return (not me.triples or r[8:10] == b"\x12\0") and not any(r[8 + length:])
    if r[1:4] == bytes((8, 7, me.triples)):
        return len(frame(bytes(LIGHTS * 3))) > 3
    return (way, r) in [*OPENING, *frame(bytes(LIGHTS * 3))[:2], *CLOSING, out(8, 0x12)]  # the last is the sign of life, every 20 s
