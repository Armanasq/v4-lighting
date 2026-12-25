"""What the RGB Fusion 2 controller of a Gigabyte mainboard should get, written from the sources and not from native/gigabyte_fusion2.c.

 OpenRGB a4d6ce27  GigabyteRGBFusion2USBController.h: struct IT8297Report (what it answers), PktRGB (colors).
                   GigabyteRGBFusion2USBController.cpp: RefreshHardwareInfo lines 105 to 200, SetLedCount 419 to 467,
                   SetStripBuiltinEffectState 472 to 534, SetStripColors 626 to 699. GigabyteFusion2USB_Devices.h: 58, 59, 62 and 63 are the headers
                   (facts only). A 5711 has the last two as well: struct IT5711Calibration has the order of their colors, the answer to 61, which
                   is asked for right after 60 (lines 158 to 183).
 liquidctl         driver/rgb_fusion2.py: initialize(), an 8297 has 0 in front of its answer. tests/test_rgb_fusion2.py: both recorded answers.
 rgbc.cs           SetPixels: the numbers of lights are raised for one header, the rest stays as read; what isn't 0 to 4 is unknown.
 cougar-device.cpp the same 32, 34, 58 and 60 on a real 5702. ay-fusion.h lines 7 to 14: the recorded descriptor.

Nothing is recorded from a 5711: its answers and the second collection of its descriptor are made up. OpenRGB goes on if the answer to 61 is too short, and
then all bytes of a light land on one place; here such a board is refused. Issues 4416, 4571, 5021 and 5618: it is interface 1.

Chosen by this project and in no source: OUTPUTS, at most 256 lights, whole headers only, a used header without a color order is refused, no 61 for a 5711 whose
answer to 60 is refused (OpenRGB asks all the same), no reset and
no "beat" before, giving back the numbers of lights at the end, GAP, FPS and after(). RELEASE is unknown.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import limited

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
from families_check import colors

MA = 2400, None  # no figure of Gigabyte found: 80% of 3 A
# WHITE, by hand: 120 lights take 120 mA dark, so 2280 mA are left for colors that ask 7200: 255 x 0.31667 = 80.75. 256 lights: 2144 of 15360, 35.6.
# 100 lights: 2300 of 6000, 97.75. 60 lights: 2340 of 3600, 165.75.
# For each header: its number in color reports, its bit in 32, and where its number of lights stands, in the answer and, from byte 2 on, in 34.
CHANNEL, BIT, HALF = (0x58, 0x59, 0x62, 0x63), (1, 2, 8, 0x10), ((0, 0), (0, 4), (1, 0), (1, 4))
OLD = bytes.fromhex("0689ff09cca10185cc7508953fb100c0")  # recorded on a B760M AORUS ELITE
OWN_5711 = bytes.fromhex("0689ff0910a101855a7508950fb100c0")  # the usage is in the logs, the rest is made up


def info_5711(counts, first, second):
    """Made up in the form of the others: firmware 2.3.11.1, a flag for saved light, and the numbers of an IT5711. first, second: the orders of two headers."""
    return bytes.fromhex("cc01000f02030b01" + counts + "01") + b"IT5711-GIGABYTE V2.3.11.1".ljust(28, b"\0") + bytes.fromhex("00000000" + first + "00" + second + "00" + "0002010000011157" + "00000000")


FORMS = {
    # liquidctl test_rgb_fusion2.py, _INIT_5702_DATA and _INIT_8297_DATA: IT5702-GIGABYTE V1.0.10.0 and IT8297BX-GBX570
    "": dict(ID="048d:5702", INTERFACE=0, DESCRIPTOR=OLD, VERSION=0x0100, WHITE=80, OUTPUTS=[120, 33], ORDERS=None, INFO=bytes.fromhex(
        "cc01000701000a00000000004954353730322d47494741425954452056312e302e31302e30000000000102000200010002000100000102000001025700000000")),
    "8297": dict(ID="048d:8297", INTERFACE=0, DESCRIPTOR=OLD, VERSION=0x0100, WHITE=35, OUTPUTS=[0, 256], ORDERS=None, INFO=bytes.fromhex(
        "00010001010006000000000049543832393742582d47425835373000000000000000000000000000000000000200010002000100000102000001978200000000")),
    # Each header has another order, and so have the two behind them, which belong to lights of the board itself. ORDERS is the answer to 61
    "5711": dict(ID="048d:5711", INTERFACE=1, DESCRIPTOR=OWN_5711 + OLD, VERSION=0x0203, WHITE=97, OUTPUTS=[20, 100, 33, 45], INFO=info_5711("001030", "020001", "000102"),
                 ORDERS=bytes.fromhex("cc000000" "01020000" "02010000" "01000200" "00020100").ljust(64, b"\0")),
    # What it says about headers that are not used makes no sense, and that doesn't matter
    "5711-third": dict(ID="048d:5711", INTERFACE=1, DESCRIPTOR=OLD + OWN_5711, VERSION=0x0203, WHITE=165, OUTPUTS=[0, 0, 60, 0], INFO=info_5711("734021", "000000", "090909"),
                       ORDERS=bytes.fromhex("00000000" "00020100" "01010200" "00000000" "ffffffff").ljust(64, b"\0")),
}
VARIANTS = tuple(FORMS)[1:]
RELEASE, TOLD = "", True
GAP, FPS = 20, 20  # ay-fusion.h lines 85 to 92 (facts only): 20 ms between any two reports, because about 18 in a row 1 ms apart hung the chip
EACH = 19  # colors in a report


def report(*start):
    return "f", bytes([0xCC, *start]).ljust(64, b"\0")


ASK = "a", bytes([0xCC]) + bytes(63)


def after(way, r):
    """How many ms must follow a report."""
    return 0 if r[1] in CHANNEL else 50 if r[1] == 0x32 else 20


def answers(info, orders):
    return [f"f cc60 {info.hex()}"] + ([f"f cc61 {orders.hex()}"] if orders else [])


def raised(lengths, info):
    """The three bytes of 34: 0, 1, 2, 3, 4 stand for 32, 64, 256, 512, 1024 lights, two headers in each byte, the first of them in the lower half."""
    counts = bytearray(info[8:11])
    for count, (byte, shift) in zip(lengths, HALF):
        said, needed = counts[byte] >> shift & 15, 0 if count <= 32 else 1 if count <= 64 else 2
        if count and (said > 4 or said < needed):
            counts[byte] = counts[byte] & ~(15 << shift) | needed << shift
    return bytes(counts)


def used(lengths):
    return sum(bit for bit, count in zip(BIT, lengths) if count)


def direct(header, rgb, info, orders):
    """One header whole: where the bytes begin, how many follow, and then the colors in the order that the calibration gives: at which place
    blue, green and red stand."""
    blue, green, red = (info[44 + 4 * header:] if header < 2 else orders[4 * header - 4:])[:3]
    sent = []
    for at in range(0, len(rgb), EACH * 3):
        some = rgb[at:][:EACH * 3]
        colors = bytearray(len(some))
        colors[red::3], colors[green::3], colors[blue::3] = some[0::3], some[1::3], some[2::3]
        sent.append(report(CHANNEL[header], at & 255, at >> 8, len(some), *colors))
    return sent


def feeds(lengths):
    return [(sum(lengths[:i]), n, MA[0]) for i, n in enumerate(lengths)]


def asked(orders):
    return [report(0x60), ASK] + [report(0x61), ASK] * (orders is not None)


def build(lengths, info, orders):
    """What follows from the lengths and from what the board said."""
    counts, said = raised(lengths, info), info[8:11]

    def parts(rgb):
        rgb = limited(rgb, feeds(lengths))
        return [direct(i, rgb[sum(lengths[:i]) * 3:][:n * 3], info, orders) for i, n in enumerate(lengths)]

    def frame(rgb):
        """All reports for the first frame: numbers of lights if one is too small, built-in effect off, colors."""
        return [report(0x34, *counts)] * (counts != said) + [report(0x32, used(lengths))] + sum(parts(rgb), [])

    return {"opening": asked(orders), "frame": frame, "parts": parts, "closing": [report(0x32, 0)] + [report(0x34, *said)] * (counts != said), "lights": sum(lengths)}


def part(light, rgb):
    """The reports when only this light of colors() changed: each header whose bytes are then others. The limit dims the whole frame, so that can be more than its own."""
    before, now = (build(OUTPUTS, INFO, ORDERS)["parts"](some) for some in (colors(LIGHTS), rgb))
    return sum((new for old, new in zip(before, now) if old != new), [])


def but(info, changes):
    """The answer with other bytes. The changes are made up."""
    return bytes(changes.get(i, v) for i, v in enumerate(info))


def order(header, *places):
    return {44 + 4 * header + i: v for i, v in enumerate(places)}


def ordered(header, *places):
    """Both answers with this order for a header."""
    return (but(INFO, order(header, *places)), ORDERS) if header < 2 else (INFO, but(ORDERS, {4 * header - 4 + i: v for i, v in enumerate(places)}))


def case(name, lengths, changes):
    info = but(INFO, changes)
    return {"name": name, "answers": answers(info, None), "outputs": lengths, **build(lengths, info, None)}


def choose(variant=""):
    """Switch this file to one of the controllers."""
    globals().update(FORMS[variant])
    whole = build(OUTPUTS, INFO, ORDERS)
    other = but(INFO, {8: 0x01})
    strange = [((but(INFO, changes), ORDERS), 2) for changes in ({1: 0}, {1: 2}, {2: 1}, {11: 2}, {11: 3}, {0: 0x5A})] + [
        (ordered(header, *places), 2 if header < 2 else 4) for header, count in enumerate(OUTPUTS) if count for places in ((0, 0, 0), (3, 0, 1), (2, 0, 0), (0, 1, 2, 1))]
    opening, new = whole["opening"], ID == "048d:5711"
    strangers = [(answers(*both), opening[:asked]) for both, asked in strange] + [([f"f cc60 {INFO[:40].hex()}", *answers(INFO, ORDERS)[1:]], opening[:2])]
    if new:  # too short, no answer at all, and the answer to 60 once more: where the orders stand that has the firmware and the numbers of lights
        first = answers(INFO, None)
        strangers += [(first + [f"f cc61 {ORDERS[:size].hex()}"], opening) for size in (63, 20, 1)] + [(first, opening), (answers(INFO, INFO), opening)]
    lamps = bytes.fromhex("05590901a10185010902a100150026ff0075089516b102c0c0")  # made up: a HID LampArray
    at = INTERFACE
    globals().update(
        OPENING=opening, frame=whole["frame"], CLOSING=whole["closing"], LIGHTS=whole["lights"], ANSWERS=answers(INFO, ORDERS), NEVER=never(), STRANGERS=strangers,
        OTHERWISE={"answers": answers(other, ORDERS), **build(OUTPUTS, other, ORDERS)},
        CRASHED=answers(but(INFO, {8 + i: v for i, v in enumerate(raised(OUTPUTS, INFO))}), ORDERS),  # the numbers of lights are still raised
        # Each product on the interface of the others too. 8950 and 0414:a100 are other controllers of the same maker, 5a is another report number
        OTHERS=[(ID, RELEASE, 1 - at), (ID, RELEASE, 2), (ID, RELEASE, 0, {"descriptor": lamps}), (ID, RELEASE, at, {"descriptor": OWN_5711}),
                ("048d:5711", RELEASE, 0), ("048d:5702", RELEASE, 1), ("048d:8297", RELEASE, 1),
                ("048d:8950", RELEASE, at), ("0414:a100", RELEASE, at), ("1532:" + ID[5:], RELEASE, at)])
    globals().pop("CASES", None)
    if not variant:  # families_check.py knows cases only for the family itself
        globals()["CASES"] = [
            case("room for 512, and nonsense about a header that is not used", [20, 0], {8: 0x73, **order(0, 0, 1, 2), **order(1, 9, 9, 9)}),
            case("an unknown number of lights", [0, 256], {8: 0x51, 9: 0x34, 10: 0x02, **order(1, 1, 2, 0)}),
            case("one header is raised, one has room, and a flag for saved light", [33, 64], {8: 0x10, 9: 0x01, 11: 1, **order(0, 2, 1, 0), **order(1, 0, 2, 1)})]


def never():
    """What must not go out."""
    counts, said, mask = raised(OUTPUTS, INFO), INFO[8:11], used(OUTPUTS)
    wrong = [
        # effects of zones, apply, beat, calibration, keep, LampArray, save, calibration of a 5711, scan for strips
        *[(command, 0) for command in (*range(0x20, 0x28), 0x90, 0x91, 0x92)], (0x20, 1, *bytes(8), 1, 255), (0x25, 0x20, *bytes(8), 1, 90, 0, 1, 1, 1),
        (0x28,), (0x28, 0xFF), (0x28, 0xFF, 7), (0x31, 0), (0x31, 1), (0x33,), (0x33, *INFO[44:56]), (0x47, 0), (0x47, 1), (0x48, 0), (0x48, 1), (0x5E,),
        *[(0x61,)] * (ORDERS is None), (0x61, 1), (0x61, *bytes(61), 1), *[(command,) for command in range(0x38, 0x40)], (0x60, 1), (0x60, *bytes(61), 1), (0,), (0xFF,),
        # other headers, and bits that stand for them. 7B is what OpenRGB sends to a 5711: all headers and the board's own strips
        (0x32, 0x7B), (0x32, 0xFF), (0x32, mask, 1), (0x32, 0, 1), *[(0x32, bits | 1 << n) for n in range(8) if not mask >> n & 1 for bits in (0, mask)],
        *[(command, 0, 0, 3, 1, 1, 1) for command in (0x57, 0x5A, 0x5B, 0x64, 0x65, *CHANNEL[len(OUTPUTS):])], (0x34, *counts, 1)]
    # numbers of lights
    others = {(0x55, 0, 0), (0xFF, 0xFF, 0xFF), (0x44, 0, 0), (0x33, 0, 0), (said[0] | 0x40, *said[1:]), (0x22, 0x22, 0x22), (2, 0, 0), (0x22, 0x22, 0)} | {
        tuple(v ^ bit * (i == byte) for i, v in enumerate(counts)) for byte in range(3) for bit in (1, 0x10, 0x40)}
    wrong += [(0x34, *three) for three in sorted(others - {tuple(counts), tuple(said)})]
    for header, count in enumerate(OUTPUTS):
        size, last = count * 3, (count - 1) // EACH * EACH * 3
        here = CHANNEL[header]
        if not count:
            wrong += [(here,), (here, 0, 0, 57), (here, 0, 0, 3, 1, 1, 1)]
            continue
        wrong += [
            (here, last & 255, last >> 8, size - last + 3), (here, size & 255, size >> 8, 3), (here, last + 57 & 255, last + 57 >> 8, 57), (here, 0, 0, 0), (here, 0, 0, 60),
            (here, 0, 0, 54), (here, 0, 0, 56), (here, 3, 0, 57), (here, 19, 0, 57), (here, 0, 57, 57), (here, 0, 3, 57), (here, 0, 0, 57, *bytes(57), 1),
            (here, 0, 0, 57, *bytes(58), 1), (here, last & 255, last >> 8, size - last, *bytes(size - last), 1)]
    good = report(0x32, 0)[1]
    return [report(*data) for data in wrong] + [
        ("o", good), ("o", report(0x60)[1]), ("o", b"\0" + good), ("f", good[:-1]), ("f", good + b"\0"), ("f", good[1:]), ("f", b"\0" + good[1:]), ("f", b"\x5a" + good[1:]),
        ("f", b"\x5a" + bytes(16)), ("f", bytes(64)), ("f", b"\xcc\x60"), ("f", b"\xcc"), ("f", b""), ("a", ASK[1][:63]), ("a", ASK[1] + b"\0"),
        ("a", bytes(64)), ("a", b"\x5a" + bytes(16)), ("a", b"\x5a" + bytes(63)), ("a", b"")]


def valid(way, r):
    """Whether the sources know such a report for a board that answers like this and has these lights, apart from the lists above."""
    if way not in "fa" or len(r) != 64 or r[0] != 0xCC:
        return False
    if way == "a" or r[1] == 0x60 or r[1] == 0x61 and ORDERS:
        return not any(r[1 if way == "a" else 2:])
    if r[1] == 0x32:
        return not r[2] & ~used(OUTPUTS) and not any(r[3:])
    if r[1] == 0x34:
        return r[2:5] in (INFO[8:11], raised(OUTPUTS, INFO)) and not any(r[5:])
    lengths = dict(zip(CHANNEL, OUTPUTS))
    if r[1] not in lengths:
        return False
    at, size = r[2] | r[3] << 8, lengths[r[1]] * 3
    return at % 57 == 0 and at < size and r[4] == min(57, size - at) and not any(r[5 + r[4]:])


choose()
