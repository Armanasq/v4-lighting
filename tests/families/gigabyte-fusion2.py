"""What the RGB Fusion 2 controller of a Gigabyte mainboard should get, written from the sources and not from native/gigabyte_fusion2.c.

 OpenRGB a4d6ce27  GigabyteRGBFusion2USBController.h: struct IT8297Report (what it answers), PktRGB (colors).
                   GigabyteRGBFusion2USBController.cpp: RefreshHardwareInfo lines 105 to 200, SetLedCount 419 to 467,
                   SetStripBuiltinEffectState 472 to 534, SetStripColors 626 to 699. GigabyteFusion2USB_Devices.h: 58 and 59 are the two headers.
                   (facts only)
 liquidctl         driver/rgb_fusion2.py: initialize(), an 8297 has 0 in front of its answer. tests/test_rgb_fusion2.py: both recorded answers.
 rgbc.cs           SetPixels: the numbers of lights are raised for one header, the rest stays as read; what isn't 0 to 4 is unknown.
 cougar-device.cpp the same 32, 34, 58 and 60 on a real 5702. ay-fusion.h lines 7 to 14: the recorded descriptor.

Chosen by this project and in no source: OUTPUTS, at most 256 lights, whole headers only, a header without a color order is refused, no reset and
no "beat" before, giving back the numbers of lights at the end, GAP, FPS and after(). RELEASE is unknown.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import limited

MA = 2400, None  # no figure of Gigabyte found: 80% of 3 A
# WHITE, by hand: 120 lights take 120 mA dark, so 2280 mA are left for colors that ask 7200: 255 x 0.31667 = 80.75. 256 lights: 2144 of 15360, 35.6.
FORMS = {
    # liquidctl test_rgb_fusion2.py, _INIT_5702_DATA and _INIT_8297_DATA: IT5702-GIGABYTE V1.0.10.0 and IT8297BX-GBX570
    "": dict(ID="048d:5702", WHITE=80, OUTPUTS=[120, 33], INFO=bytes.fromhex("cc01000701000a00000000004954353730322d47494741425954452056312e30"
                                                                  "2e31302e30000000000102000200010002000100000102000001025700000000")),
    "8297": dict(ID="048d:8297", WHITE=35, OUTPUTS=[0, 256], INFO=bytes.fromhex("00010001010006000000000049543832393742582d4742583537300000000000"
                                                                     "0000000000000000000000000200010002000100000102000001978200000000")),
}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE, TOLD, VERSION = "", 0, True, 0x0100  # both answers say firmware 1.0.x
GAP, FPS = 20, 20  # ay-fusion.h lines 85 to 92 (facts only): 20 ms between any two reports, because about 18 in a row 1 ms apart hung the chip
DESCRIPTOR = bytes.fromhex("0689ff09cca10185cc7508953fb100c0")  # recorded on a B760M AORUS ELITE
EACH = 19  # colors in a report


def report(*start):
    return "f", bytes([0xCC, *start]).ljust(64, b"\0")


OPENING = [report(0x60), ("a", bytes([0xCC]) + bytes(63))]


def after(way, r):
    """How many ms must follow a report."""
    return 0 if r[1] in (0x58, 0x59) else 50 if r[1] == 0x32 else 20


def answers(info):
    return [f"f cc60 {info.hex()}"]


def raised(lengths, info):
    """The three bytes of 34: 0, 1, 2, 3, 4 stand for 32, 64, 256, 512, 1024 lights, the first header in the lower half of the first byte."""
    first = info[8]
    for header, count in enumerate(lengths):
        said, needed = first >> 4 * header & 15, 0 if count <= 32 else 1 if count <= 64 else 2
        if count and (said > 4 or said < needed):
            first = first & ~(15 << 4 * header) | needed << 4 * header
    return bytes([first]) + info[9:11]


def used(lengths):
    return sum(1 << header for header, count in enumerate(lengths) if count)


def direct(header, rgb, info):
    """One header whole: where the bytes begin, how many follow, and then the colors in the order that the calibration gives: at which place
    blue, green and red stand."""
    blue, green, red = info[44 + 4 * header:][:3]
    sent = []
    for at in range(0, len(rgb), EACH * 3):
        some = rgb[at:][:EACH * 3]
        colors = bytearray(len(some))
        colors[red::3], colors[green::3], colors[blue::3] = some[0::3], some[1::3], some[2::3]
        sent.append(report(0x58 + header, at & 255, at >> 8, len(some), *colors))
    return sent


def build(lengths, info):
    """What follows from the lengths and from what the board said."""
    counts, said = raised(lengths, info), info[8:11]

    def parts(rgb):
        rgb = limited(rgb, [(sum(lengths[:i]), n, MA[0]) for i, n in enumerate(lengths)])
        return [direct(i, rgb[sum(lengths[:i]) * 3:][:n * 3], info) for i, n in enumerate(lengths)]

    def frame(rgb):
        """All reports for the first frame: numbers of lights if one is too small, built-in effect off, colors."""
        return [report(0x34, *counts)] * (counts != said) + [report(0x32, used(lengths))] + sum(parts(rgb), [])

    return {"opening": OPENING, "frame": frame, "parts": parts, "closing": [report(0x32, 0)] + [report(0x34, *said)] * (counts != said), "lights": sum(lengths)}


def part(light, rgb):
    """The reports when only this light changed: its header. Here the limit dims, and it moves with every light, so all headers."""
    return sum(build(OUTPUTS, INFO)["parts"](rgb), [])


def but(info, changes):
    """The answer with other bytes. The changes are made up."""
    return bytes(changes.get(i, v) for i, v in enumerate(info))


def order(header, *places):
    return {44 + 4 * header + i: v for i, v in enumerate(places)}


def case(name, lengths, changes):
    info = but(INFO, changes)
    return {"name": name, "answers": answers(info), "outputs": lengths, **build(lengths, info)}


def choose(variant=""):
    """Switch this file to one of the controllers."""
    globals().update(FORMS[variant])
    whole = build(OUTPUTS, INFO)
    other = but(INFO, {8: 0x01})
    header = 0 if OUTPUTS[0] else 1  # one that is used
    strange = [{1: 0}, {1: 2}, {2: 1}, {11: 2}, {11: 3}, order(header, 0, 0, 0), order(header, 3, 0, 1), order(header, 2, 0, 0), order(header, 0, 1, 2, 1),
               order(1, 1, 1, 2), {0: 0x5A}]
    globals().update(
        frame=whole["frame"], CLOSING=whole["closing"], LIGHTS=whole["lights"], ANSWERS=answers(INFO), NEVER=never(),
        # 5711 has more headers, 8950 and 0414:a100 are other controllers of the same maker, 5a is another report number
        OTHERWISE={"answers": answers(other), **build(OUTPUTS, other)},
        CRASHED=answers(but(INFO, {8 + i: v for i, v in enumerate(raised(OUTPUTS, INFO))})),  # the numbers of lights are still raised
        OTHERS=[(ID, RELEASE, 1), (ID, RELEASE, 2), ("048d:5711", RELEASE, 0), ("048d:8950", RELEASE, 0), ("0414:a100", RELEASE, 0), ("1532:5702", RELEASE, 0)],
        STRANGERS=[(answers(but(INFO, changes)), OPENING) for changes in strange] + [([f"f cc60 {INFO[:40].hex()}"], OPENING)])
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
        (0x28,), (0x28, 0xFF), (0x28, 0xFF, 7), (0x31, 0), (0x31, 1), (0x33,), (0x33, *INFO[44:52], *INFO[52:56]), (0x47, 0), (0x47, 1), (0x48, 0), (0x48, 1), (0x5E,),
        (0x61,), *[(command,) for command in range(0x38, 0x40)], (0x60, 1), (0x60, *bytes(61), 1), (0,), (0xFF,),
        # other headers, and bits that stand for them
        (0x32, 4), (0x32, 8), (0x32, mask | 8), (0x32, 0x7B), (0x32, 0xFF), (0x32, mask, 1), (0x32, 0, 1), *[(0x32, bit) for bit in (1, 2, 3) if bit & ~mask],
        *[(command, 0, 0, 3, 1, 1, 1) for command in (0x57, 0x5A, 0x62, 0x63, 0x64, 0x65)],
        # numbers of lights
        (0x34, counts[0], counts[1] ^ 1, counts[2]), (0x34, counts[0], counts[1], 1), (0x34, *counts, 1), (0x34, 0x55), (0x34, 0xFF, 0xFF, 0xFF), (0x34, 0x44), (0x34, 0x33),
        (0x34, said[0] | 0x40, *said[1:])]
    for header, count in enumerate(OUTPUTS):
        size, last = count * 3, (count - 1) // EACH * EACH * 3
        here = 0x58 + header
        if not count:
            wrong += [(here,), (here, 0, 0, 57), (here, 0, 0, 3, 1, 1, 1)]
            continue
        wrong += [
            (here, last & 255, last >> 8, size - last + 3), (here, size & 255, size >> 8, 3), (here, last + 57 & 255, last + 57 >> 8, 57), (here, 0, 0, 0), (here, 0, 0, 60),
            (here, 0, 0, 54), (here, 0, 0, 56), (here, 3, 0, 57), (here, 19, 0, 57), (here, 0, 57, 57), (here, 0, 3, 57), (here, 0, 0, 57, *bytes(57), 1),
            (here, 0, 0, 57, *bytes(58), 1), (here, last & 255, last >> 8, size - last, *bytes(size - last), 1)]
    good = report(0x32, 0)[1]
    return [report(*data) for data in wrong] + [
        ("o", good), ("o", OPENING[0][1]), ("o", b"\0" + good), ("f", good[:-1]), ("f", good + b"\0"), ("f", good[1:]), ("f", b"\0" + good[1:]), ("f", b"\x5a" + good[1:]),
        ("f", b"\x5a" + bytes(16)), ("f", bytes(64)), ("f", b"\xcc\x60"), ("f", b"\xcc"), ("f", b""), ("a", OPENING[1][1][:63]), ("a", OPENING[1][1] + b"\0"),
        ("a", bytes(64)), ("a", b"\x5a" + bytes(16)), ("a", b"\x5a" + bytes(63)), ("a", b"")]


def valid(way, r):
    """Whether the sources know such a report for a board that answers like this and has these lights, apart from the lists above."""
    if way not in "fa" or len(r) != 64 or r[0] != 0xCC:
        return False
    if way == "a" or r[1] == 0x60:
        return not any(r[1 if way == "a" else 2:])
    if r[1] == 0x32:
        return not r[2] & ~used(OUTPUTS) and not any(r[3:])
    if r[1] == 0x34:
        return r[2:5] in (INFO[8:11], raised(OUTPUTS, INFO)) and not any(r[5:])
    if r[1] not in (0x58, 0x59):
        return False
    at, size = r[2] | r[3] << 8, OUTPUTS[r[1] - 0x58] * 3
    return at % 57 == 0 and at < size and r[4] == min(57, size - at) and not any(r[5 + r[4]:])


choose()
