"""What a Corsair Lighting Node should get, written from the sources and not from native/corsair_lighting_node.c.

 OpenRGB a4d6ce27    CorsairLightingNodeController.cpp: SetChannelLEDs (line 163), SendDirect (243), SendCommit (280), SendPortState (439), WriteAndRead
                     (511: 65 bytes out, 16 in, each report is answered), the note on 20 seconds (33); ...Detect.cpp: the products and their channels;
                     RGBController_CorsairLightingNode.cpp: at most 204 lights on a channel (leds_max)
 liquidctl 292dc561  driver/commander_pro.py and docs/developer/protocol/lighting_node_rgb.md: the same numbers of messages, 38 .. 01 is hardware control;
                     tests/test_commander_pro.py: the firmware's answer 00 00 09 D4
 OpenLinkHub         src/devices/lnpro, lncore, lt100: the same colors, 50 to a report

Differences: OpenLinkHub drives the LT100 (0c23) only on channel 0 and ends its colors with an empty piece at 64 hex; OpenRGB says that it has 2 channels, and so
it stands here. OpenLinkHub's Lighting Node CORE gets "software" after the colors. liquidctl's note has the 16 and 64 bytes the wrong way round, its code not.
OpenRGB shows each channel by itself, and after 5 s it sends only what shows, not the colors. liquidctl sends 37, 34, 38 .. 01, 35, 33 for an effect.
Chosen by this project and in no source: one 33 FF for all outputs, "software" only with a whole frame, whole frames again after 5000 ms, closing without
an effect, nothing for an output without lights, the power limit, GAP, FPS, RELEASE, DESCRIPTOR (its sizes are of the sources).
"""
from fractions import Fraction
from types import SimpleNamespace

RELEASE, INTERFACE, TOLD = "0100", 0, True
MA = 2400, None  # the most mA for one output, 80% of 3 A as nobody gives a figure: 1 for a light and 20 more for each color at 255
# A vendor page (FF00), input of 16 bytes and output of 64, no report number.
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff0075089510090181029540090291 02c0".replace(" ", ""))
LASTS = 5000
GAP, FPS, MARK = 0, 20, 6  # the pieces of red, green and blue differ in the sixth byte
VARIANTS = "core", "omega"
# WHITE, by hand: (2400 - 51) * 255 // 20 = 29949 for 153 colors, (2400 - 60) .. = 29835 for 180, (2400 - 50) .. = 29962 for 150.
FORMS = {  # with the products of the same kind. None of these is dimmed, so that a change stays on its output; CASES are
    "": dict(ID="1b1c:0c0b", OUTPUTS=[14, 51], WHITE=195, SAME_KIND=("1b1c:1d04", "1b1c:0c23")),  # Lighting Node PRO; SPEC OMEGA RGB, LT100
    "core": dict(ID="1b1c:0c1a", OUTPUTS=[60], WHITE=165, SAME_KIND=("1b1c:0c1e",)),  # Lighting Node CORE; LS100
    "omega": dict(ID="1b1c:1d04", OUTPUTS=[0, 50], WHITE=199, SAME_KIND=("1b1c:0c0b",)),
}


def report(*data):
    return "o", bytes([0, *data]).ljust(65, b"\0")


OPENING = [report(2)]
ANSWERS = ["o 0002 000009d4000000000000000000000000", "o 00 " + "00" * 16]
VERSION = 0x0009D4
SHOW = report(0x33, 0xFF)


def dimmed(outputs, rgb):
    """The tightest limit dims the whole frame, as in nollie.py."""
    starts = [sum(outputs[:i]) for i in range(len(outputs))]
    limits = [(MA[0], count, sum(rgb[at * 3:(at + count) * 3])) for at, count in zip(starts, outputs)]
    may, total = min((((ma - lights) * 255 // 20, total) for ma, lights, total in limits if total), key=lambda one: Fraction(*one), default=(0, 0))
    return bytes(v * may // total for v in rgb) if total > may else rgb


def pieces(outputs, rgb):
    """For each output its colors: 50 lights in three reports, all red, all green, all blue."""
    rgb, found = dimmed(outputs, rgb), []
    for channel, count in enumerate(outputs):
        mine, rgb = rgb[:count * 3], rgb[count * 3:]
        found.append([report(0x32, channel, at, min(50, count - at), color, *mine[color::3][at:at + 50]) for at in range(0, count, 50) for color in range(3)])
    return found


def framed(outputs):
    """All reports for a whole frame: for each output with lights "software" and the colors, then what shows them."""
    return lambda rgb: sum(([report(0x38, channel, 2), *mine] for channel, mine in enumerate(pieces(outputs, rgb)) if mine), []) + [SHOW]


def changed(rgb):
    """The reports when every light changed, but not whether the computer or the hub sets them."""
    return sum(pieces(OUTPUTS, rgb), []) + [SHOW]


def closed(outputs):
    return [report(0x38, channel, 1) for channel, count in enumerate(outputs) if count] + [SHOW]


def part(light, rgb):
    """The reports when only this light changed."""
    return pieces(OUTPUTS, rgb)[next(i for i in range(len(OUTPUTS)) if light < sum(OUTPUTS[:i + 1]))] + [SHOW]


# By hand from SendPortState, SendDirect and SendCommit: 51 lights on channel 1, all dark but the first (010203) and the last (FEDCBA).
assert [r.hex() for _, r in framed([0, 51])(bytes([1, 2, 3]) + bytes(147) + bytes([0xFE, 0xDC, 0xBA]))] == [
    "00380102" + "00" * 61, "00320100320001" + "00" * 58, "00320100320102" + "00" * 58, "00320100320203" + "00" * 58,
    "003201320100fe" + "00" * 58, "003201320101dc" + "00" * 58, "003201320102ba" + "00" * 58, "0033ff" + "00" * 62]
# And the limit: 100 white lights may have (2400 - 100) * 255 / 20 = 29325 together, that is 97 for each color.
assert dimmed([100], b"\xff" * 300) == bytes([97]) * 300


def choose(variant=""):
    globals().update(FORMS[variant])
    vendor = lambda *products: [("1b1c:" + product, RELEASE, 0) for product in products]
    outputs = len(OUTPUTS)
    globals().update(LIGHTS=sum(OUTPUTS), frame=framed(OUTPUTS), CLOSING=closed(OUTPUTS), TOO_MANY=[[205], [204, 205], [205, 205]] if outputs == 2 else [[205], [60, 1]],
                     REFUSED=[(ANSWERS[:1], 1)],
                     # Commander Pro and Obsidian 1000D (they have fans), Commander CORE, others with numbers close by
                     OTHERS=[(ID, RELEASE, 1), (ID, RELEASE, 2), (ID, RELEASE, 0, {"descriptor": DESCRIPTOR.replace(b"\x95\x40", b"\x95\x20")}), ("1e71:" + ID[5:], RELEASE, 0)] + vendor("0c10", "1d00", "0c1c", "0c32", "0c0a", "0c0c", "0c1b", "0c1f", "1d03", "1d05"),
                     CASES=[dict(name=str(lights), answers=ANSWERS, outputs=lights, lights=sum(lights), opening=OPENING, frame=framed(lights), closing=closed(lights))
                            for lights in ([204, 204], [0, 204], [1, 0], [100, 50], [30, 190])])
    if variant:  # families_check.py can do cases only without a variant
        del globals()["CASES"]
        globals().pop("LASTS", None)  # once is enough, it takes 5 s
    globals().update(NEVER=never(), MORE=[SimpleNamespace(ID=number, RELEASE=RELEASE, INTERFACE=0, DESCRIPTOR=DESCRIPTOR, ANSWERS=ANSWERS, OPENING=OPENING,
                                                          LIGHTS=LIGHTS, frame=frame, CLOSING=CLOSING) for number in SAME_KIND])


def never():
    wrong = [
        # fans, temperatures, voltages of the Commander Pro, whose language this is
        *((0x23, fan, duty) for fan in range(6) for duty in (0, 50, 100)), (0x23,), (0x24, 0, 3, 0xE8), (0x25, 0, 0), (0x25, 0, 0xFF, 7, 0xD0), (0x28, 2, 0, 1), (0x28,),
        (0x20,), (0x21,), (0x21, 0), (0x21, 5), (0x22,), (0x10,), (0x11,), (0x11, 1), (0x12,), (0x12, 2), (0x26, 0, 9),
        # effects of the hub, reset, temperature, brightness, number of lights, protocol
        (0x34,), (0x34, 1), (0x35, 0, 0, 10, 0, 1, 1, 0, 0xFF), (0x35, 0, 0, 10, 4, 0, 0, 0, 0xFF, 9, 9, 9), (0x35,), (0x35, 1, 0, 20), (0x36, 0), (0x36,), (0x37,), (0x37, 1),
        (0x39, 0, 100), (0x39, 1, 0), (0x39,), (0x3A, 0, 1, 10), (0x3A,), (0x3B, 0, 1), (0x3B,), (0x3C,), (0x3D,), (0x06,), (0x01,), (0x03,), (0,), (0xFF,), (0x31,),
        (0x02, 1), (0x33,), (0x33, 1), (0x33, 0xFE), (0x33, 0xFF, 1),
        # states and channels that are not there
        *((0x38, channel, state) for channel in range(len(OUTPUTS)) for state in (0, 3, 4, 255)), *((0x38, channel, state) for channel in (2, 3, 255) for state in (1, 2)),
        *((0x38, channel, 2, 1) for channel in range(3)), *((0x32, channel, 0, 14, color, 9) for channel in (2, 3, 255) for color in range(3)),
        (0x32, 0, 0x64, 8, 0), (0x32, 1, 0x64, 8, 2)]  # how OpenLinkHub ends the LT100's colors
    for channel, count in enumerate([*OUTPUTS, 0][:2]):
        if not count:
            wrong += [(0x38, channel, 1), (0x38, channel, 2), *((0x32, channel, 0, n, 0, 9) for n in (0, 1, 50))]
            continue
        size, last = min(50, count), (count - 1) // 50 * 50
        wrong += [(0x32, channel, 0, size, color) for color in (3, 4, 255)] + [(0x32, channel, 0, n, 0) for n in (0, size - 1, size + 1, 59, 255)]
        wrong += [(0x32, channel, start, size, 1) for start in (1, 49, 150, 204, 255)] + [(0x32, channel, last + 50, n, 1) for n in (0, 1, 50)]
        wrong += [(0x32, channel, last, count - last + 1, 1), (0x32, channel, last, count - last, 1, *bytes(count - last), 1), (0x32, channel, 0, size, 0, *bytes(size), 1),
                  (0x32, channel, 0, size, 2, *bytes(58), 1)]
    good = frame(bytes([9]) * (LIGHTS * 3))[1][1]
    return [report(*data) for data in wrong] + [
        ("o", good[:64]), ("o", good + b"\0"), ("o", good[1:]), ("o", b"\1" + good[1:]), ("o", good[:17]), ("o", SHOW[1][:17]), ("o", SHOW[1][:3]), ("o", b""), ("o", b"\0"),
        ("o", OPENING[0][1][:16]), ("o", good.ljust(1025, b"\0")), ("f", good), ("a", good), ("a", bytes(65)), ("f", SHOW[1]), ("a", bytes(17))]


def valid(way, r):
    """Whether the sources know such a report for a hub with these lights, apart from the lists above."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1] == 2:
        return not any(r[2:])
    if r[1] == 0x33:
        return r[2] == 0xFF and not any(r[3:])
    count = OUTPUTS[r[2]] if r[2] < len(OUTPUTS) else 0
    if r[1] == 0x38:
        return count > 0 and r[3] in (1, 2) and not any(r[4:])
    return r[1] == 0x32 and r[3] % 50 == 0 and r[3] < count and r[4] == min(50, count - r[3]) and r[5] <= 2 and not any(r[6 + r[4]:])


choose()
