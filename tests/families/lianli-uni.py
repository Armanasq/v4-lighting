"""What a Lian Li Uni hub or Strimer Plus should get, written from the sources and not from native/lianli_uni.c.

 default (a100, Uni SL)   W-Connect's docs/protocol.md: the real descriptor (lines 31 to 39), the list of messages (78 to 85), 4 fans of 16 (85), 20 ms (53)
                          lian-li-linux 896593b3, ene6k77/controller.rs: set_fan_quantity (103 to 147), stop_merge (473), static effect with its speed and brightness
 "a103", "a105" (SL V2)   lianli-unihub-rgb's unihub_rgb.py: 353 bytes for all (23 to 38), start (91), colors R B G (98), commit (111), the limit of 460 (119),
                          static color (127 to 143). a105 is what its author has; a103 "should also work"
 "a104" (AL V2)           louver's devices.py: _Device (144), set_leds (299) and _commit (209), set_fan_count (240), set_mb_rgb_sync (259)
 "a200" (Strimer Plus)    louver's devices.py: StrimerPlus (385), set_mb_rgb_sync (431), set_leds (459), 40 ms, 255 bytes

Differences: a103 and a105 get start and effect as FEATURE reports from lian-li-linux, with a frame message 60 00 04 at the end, and OUTPUT reports without
one from unihub_rgb.py and OpenRGB; so they stand here. OpenRGB talks to the a104 like to an a103, louver (measured with one) does not. OpenRGB sends all of the
a200's messages as output reports, colors before the effect, and says that the first six ports have 20 lights; louver has features, the effect first and 27.
OpenRGB says "all 12 ports" (0F FF) at the end, louver all that are there, this project those with lights. louver sends an a104 always 6 fans of colors.
For the a100 every source gives a whole fan ONE color; that its 16 addresses can differ is only said (protocol.md line 85), and nobody shows it.
Chosen by this project and in no source: one end for all outputs, quantity for each output with lights and only with a whole frame, that a part leaves out the start
except for SL V2, the limit of 460 for all products (the source has it only for SL V2), KEEPS, FPS, RELEASE, that nothing is asked and nothing sent on closing,
the DESCRIPTOR but for the a100 (sizes of louver and unihub_rgb.py; the a103's feature report is unknown).
"""
from fractions import Fraction

RELEASE, INTERFACE, TOLD, KEEPS = "0100", 1, True, True
VERSION, GAP, FPS = 0, 20, 4
OPENING, CLOSING, ANSWERS = [], [], []
MA = 2400, None  # the most mA for one output, 80% of 3 A as nobody gives a figure: 1 for a light and 20 more for each color at 255
# WHITE, what is left of 255 by that, by hand from the output with the most lights: (2400 - 64) * 255 // 20 = 29784 for 192 colors; (2400 - 96) ..
# = 29376 for 288; (2400 - 90) .. = 29452 for 270; 27 lights take only 1647 mA. Then comes the limit of 460.
VARIANTS = "a103", "a105", "a104", "a200"
FORMS = {  # None of these is dimmed by its plug, so that a change stays on its output. MOST: lights of an output, FAN: lights of a fan, SIZES: bytes of a feature and an output report
    "": dict(ID="0cf2:a100", OUTPUTS=[48, 0, 5, 64], FAN=16, MOST=64, SIZES=(11, 353), MARK=2, WHITE=155),
    "a103": dict(ID="0cf2:a103", OUTPUTS=[96, 37, 0, 1], FAN=16, MOST=96, SIZES=(11, 353), MARK=4, WHITE=102),
    "a105": dict(ID="0cf2:a105", OUTPUTS=[0, 16, 0, 90], FAN=16, MOST=96, SIZES=(11, 353), MARK=4, WHITE=109),
    "a104": dict(ID="0cf2:a104", OUTPUTS=[90, 0, 5, 30], FAN=20, MOST=120, SIZES=(7, 353), MARK=2, WHITE=109),
    "a200": dict(ID="0cf2:a200", OUTPUTS=[20, 0, 27, 0, 0, 0, 27, 0, 0, 0, 0, 5], FAN=27, MOST=27, SIZES=(7, 255), MARK=2, WHITE=255),
}


def feature(*data):
    return "f", bytes([0xE0, *data]).ljust(SIZES[0], b"\0")


def output(*data):
    return "o", bytes([0xE0, *data]).ljust(SIZES[1], b"\0")


def colors(port, lights):
    """Red, blue, green. The LEDs take no more than 460 together."""
    dim = lambda v, light: v * 460 // sum(light) if sum(light) > 460 else v
    return output(0x30 | port, *(dim(light[c], light) for light in lights for c in (0, 2, 1)))


def split(outputs, rgb):
    """The lights of each output, after the tightest plug has dimmed the whole frame, as in nollie.py."""
    starts = [sum(outputs[:i]) for i in range(len(outputs))]
    limits = [((MA[0] - count) * 255 // 20, sum(rgb[at * 3:(at + count) * 3])) for at, count in zip(starts, outputs) if count]
    may, total = min((limit for limit in limits if limit[1] > limit[0]), key=lambda one: Fraction(*one), default=(1, 1))
    rgb = bytes(v * may // total for v in rgb)
    lights = [tuple(rgb[i:i + 3]) for i in range(0, len(rgb), 3)]
    return [(number, [lights.pop(0) for _ in range(count)]) for number, count in enumerate(outputs) if count]


def lit(number, lights, whole):
    """What one output gets."""
    fans, kind = -(-len(lights) // FAN), ID[5:]
    if kind == "a100":
        return [feature(0x10, 0x32, number << 4 | fans)] * whole + [colors(number, lights), feature(0x10 | number, 1, 0, 0, 0)]
    if kind == "a104":  # each ring is a port of its own; a fan has 8 lights inside and then 12 outside
        inner, outer = ([light for i, light in enumerate(lights) if (i % 20 < 8) == inside] for inside in (True, False))
        return [feature(0x10, 0x60, number + 1, fans)] * whole + [
            colors(number * 2, inner), feature(0x10 | number * 2, 1, 0, 0, 0), colors(number * 2 + 1, outer), feature(0x11 | number * 2, 1, 0, 0, 0)]
    if kind == "a200":
        return [feature(0x10 | number, 1, 0, 0, 0), colors(number, lights)]
    return [output(0x10, 0x60, number << 4 | fans), colors(number, lights), output(0x10 | number, 1, 0, 0, 0)]


def ends(outputs):
    """(what a whole frame begins with, what shows it)"""
    ports = sum(1 << number for number, count in enumerate(outputs) if count)
    return {"a100": ([feature(0x10, 0x30, 0), feature(0x10, 0x34)], [feature(0x60, 0, 1)]),
            "a104": ([feature(0x10, 0x61, 0)], [feature(0x60, 0, 1), feature(0x10, 0x63, 0, 1, 2, 3)]),
            "a200": ([feature(0x10, 0x40, 0), feature(0x2C, 0, 0)], [feature(0x2C, ports >> 8, ports & 255)])}.get(ID[5:], ([], []))


def framed(outputs):
    first, last = ends(outputs)
    return lambda rgb: first + sum((lit(number, lights, True) for number, lights in split(outputs, rgb)), []) + last


def changed(rgb):
    """The reports when every light changed, but not the set-up."""
    return sum((lit(number, lights, False) for number, lights in split(OUTPUTS, rgb)), []) + ends(OUTPUTS)[1]


def part(light, rgb):
    """The reports when only this light changed."""
    changed = next(i for i in range(len(OUTPUTS)) if light < sum(OUTPUTS[:i + 1]))
    return lit(changed, dict(split(OUTPUTS, rgb))[changed], False) + ends(OUTPUTS)[1]


def after(way, r):
    """How many ms must pass after this report (louver: cmd_delay)."""
    return 40 if ID == "0cf2:a200" else 0


# By hand from the lines above. The first light is 010203; the last is FEDCBA, whose sum is 660: 254 * 460 / 660 = 177 (B1), 220 -> 153 (99), 186 -> 129 (81).
BY_HAND = {
    "a100": ([0, 17], ["e0103000" + "00" * 7, "e01034" + "00" * 8, "e0103212" + "00" * 7, "e031010302" + "00" * 45 + "b18199" + "00" * 300, "e01101" + "00" * 8,
                       "e0600001" + "00" * 7]),
    "a103": ([0, 17], ["e0106012" + "00" * 349, "e031010302" + "00" * 45 + "b18199" + "00" * 300, "e01101" + "00" * 350]),
    "a104": ([0, 30], ["e0106100000000", "e0106002020000", "e032010302" + "00" * 348, "e0120100000000", "e033" + "00" * 39 + "b18199" + "00" * 309, "e0130100000000",
                       "e0600001000000", "e0106300010203"]),
    "a200": ([0] * 9 + [20], ["e0104000000000", "e02c0000000000", "e0190100000000", "e039010302" + "00" * 54 + "b18199" + "00" * 193, "e02c0200000000"]),
}
BY_HAND["a105"] = BY_HAND["a103"]


def choose(variant=""):
    globals().update(FORMS[variant])
    kind, ports = ID[5:], len(OUTPUTS)
    outputs, wanted = BY_HAND[kind]
    assert [r.hex() for _, r in framed(outputs)(bytes([1, 2, 3]) + bytes(sum(outputs) * 3 - 6) + bytes([0xFE, 0xDC, 0xBA]))] == wanted
    # The a100's is real; the others are like it, with their own sizes.
    describe = lambda page, out=SIZES[1]: bytes.fromhex(f"06{page}09a1a10185e00910150026ff007508954081020911150026ff00750896{(out - 1).to_bytes(2, 'little').hex()}9102090495{SIZES[0] - 1:02x}b102c0")
    globals().update(LIGHTS=sum(OUTPUTS), frame=framed(OUTPUTS), DESCRIPTOR=describe("72ff"),
                     TOO_MANY=[[MOST + 1], [0] * (ports - 1) + [MOST + 1], [MOST + 1] * ports],
                     # Uni AL, SL Infinity, SL Redragon, the first Uni hub: these speak other languages or nobody here has read them
                     OTHERS=[(ID, RELEASE, 0), (ID, RELEASE, 2), (ID, RELEASE, 1, {"descriptor": describe("00ff")}), (ID, RELEASE, 1, {"descriptor": describe("72ff", 65)}), ("0416:" + kind, RELEASE, 1)]
                     + [("0cf2:" + other, RELEASE, 1) for other in ("a101", "a102", "a106", "7750", "a0ff", "a107", "a201")],
                     CASES=[dict(name=str(lights), answers=ANSWERS, outputs=lights, lights=sum(lights), opening=[], frame=framed(lights), closing=[])
                            for lights in ([64] * 4, [0, 0, 0, 1], [16, 17, 0, 0], [32, 33, 15, 49])])
    assert kind != "a100" or DESCRIPTOR.hex(" ") == ("06 72 ff 09 a1 a1 01 85 e0 09 10 15 00 26 ff 00 75 08 95 40 81 02 09 11 15 00 26 ff 00 75 08 96 "
                                                     "60 01 91 02 09 04 95 0a b1 02 c0")
    if variant:  # families_check.py can do cases only without a variant
        del globals()["CASES"]
    fans, rings = MOST // FAN, ports * (2 if kind == "a104" else 1)
    effect = [(0x10 | port, 1) for port in range(rings)]
    known = {"a100": [(0x10, 0x30), (0x10, 0x34), (0x60, 0, 1), *effect, *((0x10, 0x32, bank << 4 | n) for bank in range(4) for n in range(1, 5))],
             "a104": [(0x10, 0x61), (0x60, 0, 1), (0x10, 0x63, 0, 1, 2, 3), *effect, *((0x10, 0x60, bank + 1, n) for bank in range(4) for n in range(1, 7))],
             "a200": [(0x10, 0x40), *effect, *((0x2C, ports >> 8, ports & 255) for ports in range(4096))]}
    start = [output(*data) for data in [*effect, *((0x10, 0x60, bank << 4 | n) for bank in range(4) for n in range(1, 7))]]
    globals().update(KNOWN={feature(*data) for data in known[kind]} if kind in known else set(start),
                     ROOM=[fans * ((8, 12)[port % 2] if kind == "a104" else FAN) * 3 for port in range(rings)])
    globals().update(NEVER=never())


def never():
    kind, rings = ID[5:], len(ROOM)
    wrong = [
        # the fans of all these hubs, and what asks for their speed or the firmware
        *((0x20 | bank, 0, duty) for bank in range(4) for duty in (0, 7, 40, 50, 100)), (0x2F, 0, 50), (0x24, 0, 50),
        *((0x10, sync, mask << bank) for sync in (0x31, 0x42, 0x62) for mask in (0x10, 0x11, 1) for bank in range(4)), *((0x10, sync, v) for sync in (0x31, 0x42, 0x62) for v in (0, 0xF0, 0xFF)),
        (0x50, 0), (0x50, 1), (0x50, 2), (0x50,), (0x51,),
        # the mainboard's colors, merged outputs, and set-up of products that are none of these
        (0x10, 0x30, 1), (0x10, 0x41, 1), (0x10, 0x41, 0), (0x10, 0x61, 1), (0x10, 0x40, 1), (0x10, 0x33, 0, 1, 2, 3), (0x10, 0x33), (0x10, 0x43, 1), (0x10, 0x43),
        (0x10, 0x63, 3, 2, 1, 0), (0x10, 0x63), (0x60, 0, 0), (0x60, 0, 4), (0x60,), (0x60, 1, 1), (0,), (0xFF,), (0x70,), (0x10, 0xFF), (0x10,),
        # effects of the hub, other speeds, directions and brightness
        *((0x10 | port, mode) for port in range(rings) for mode in (0, 2, 4, 5, 24, 28, 34, 35, 255)),
        *((0x10 | port, 1, *more) for port in range(rings) for more in ((2,), (255,), (0, 1), (0, 0, 8), (0, 0, 2), (0, 0, 255), (0, 0, 0, 1))),
        # ports that are not there
        *((0x10 | port, 1) for port in range(rings, 16))]
    # the set-up of the others among these products
    theirs = {"a100": [(0x10, 0x30), (0x10, 0x34), (0x10, 0x32, 3), (0x10, 0x32, 0x31)], "a103": [(0x10, 0x60, 0x16), (0x10, 0x60, 6), (0x10, 0x60, 0x31)],
              "a104": [(0x10, 0x61), (0x10, 0x60, 1, 3), (0x10, 0x60, 4, 6), (0x10, 0x63, 0, 1, 2, 3)], "a200": [(0x10, 0x40), (0x2C, 0, 1), (0x2C, 0x0F, 0xFF)]}
    wrong += [data for other, setup in theirs.items() if other != kind.replace("a105", "a103") for data in setup]
    wrong += {"a100": [(0x10, 0x32, n) for n in (0, 5, 6, 0x15, 0x41, 0xF1)], "a104": [(0x10, 0x60, *n) for n in ((0, 3), (5, 3), (1, 0), (1, 7), (4, 255))],
              "a200": [(0x2C, 0x10, 0), (0x2C, 0xFF, 0xFF), (0x2C, 0, 1, 1)]}.get(kind, [(0x10, 0x60, n) for n in (0, 7, 0x17, 0x41, 0xF6)])
    good = [r for _, r in frame(bytes([9]) * (LIGHTS * 3))]
    setup, shown = (next(r for r in good if (r[1] & 0xF0 == 0x30) == color) for color in (False, True))
    way = "o" if kind in ("a103", "a105") else "f"
    return [make(*data) for data in wrong for make in (feature, output)] + [
        # colors for ports that are not there, more than an output takes, colors and set-up in the other kind of report, other lengths, another report number
        *(output(0x30 | port, 9, 9, 9) for port in range(rings, 16)), *(output(0x30 | port, *bytes(room), 1) for port, room in enumerate(ROOM)),
        output(0x30, *bytes(SIZES[1] - 3), 1), ("f", shown), ("a", shown), ("f", shown[:SIZES[0]]), ("o", shown[:-1]), ("o", shown + b"\0"), ("o", shown[:65]), ("o", b"\0" + shown[1:]),
        ("o" if way == "f" else "f", setup), ("a", setup), ("o" if way == "f" else "f", setup[:1] + setup[1:].ljust(SIZES[way == "f"] - 1, b"\0")[:SIZES[way == "f"] - 1]), (way, setup[:-1]),
        (way, setup[:4]), (way, setup[:65].ljust(65, b"\0")), (way, setup + b"\0"), (way, b"\1" + setup[1:]), (way, b""), (way, b"\xe0"), ("a", bytes([0xE0]).ljust(65, b"\0"))]


def valid(way, r):
    """Whether the source of this product knows such a report, for any number of fans."""
    if (way, r) in KNOWN:
        return True
    port = r[1] - 0x30 if len(r) == SIZES[1] and r[0] == 0xE0 else -1
    return way == "o" and 0 <= port < len(ROOM) and not any(r[2 + ROOM[port]:])


choose()
