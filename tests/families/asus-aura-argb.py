"""What ASUS's "Aura Addressable" controller 18a3 should get, written from the sources and not from native/asus_aura.c.

OpenRGB a4d6ce27: AsusAuraUSBController.cpp, AsusAuraAddressableController.cpp, RGBController_AsusAuraUSB.cpp.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import limited

ID, RELEASE, INTERFACE = "0b05:18a3", "", 0
OUTPUTS, TOLD = [25, 0, 60, 7], True  # what the user says for each header. All count: they are below the project's 120, and the controller tells no limit
HEADERS, LIGHTS = 4, sum(OUTPUTS)  # the table below at 02
OTHERS = [("0b05:18a3", "", 1), ("0b05:18a3", "", 2), ("0b05:19b6", "", 0), ("1532:18a3", "", 0)]
# Made up, apart from the report number EC and 64 bytes behind it. OpenRGB looks at no usage for 18a3.
DESCRIPTOR = bytes.fromhex("0672ff09a1a10185ec150026ff0075089540090281020903 9102c0")


def report(*start):
    return "o", bytes([0xEC, *start]).ljust(65, b"\0")


# Made up in the form of 19af's recorded answers: AULA2-S072-0102 and a table of which OpenRGB reads only the number of headers.
ANSWERS = [
    "o ec82 " + (b"\xec\x02AULA2-S072-0102").ljust(65, b"\0").hex(),
    "o ecb0 " + bytes.fromhex("ec3000001e9f04000000783c00000000783c00000000783c00000000783c00000000").ljust(65, b"\0").hex()]
OPENING = [report(0x82), report(0xB0)]
VERSION = 0x0102
GAP, FPS = 1, 20  # chosen by this project
MA, WHITE = (2400, None), 165  # see asus-aura.py: the longest header has 60 lights here too


def direct(header, rgb):
    """One header whole: 20 lights in a report, the last one with 80 in the channel shows them. Nothing for a header without lights."""
    count = len(rgb) // 3
    return [report(0x40, header | 0x80 * (at + 20 >= count), at, min(20, count - at), *rgb[at * 3:][:60]) for at in range(0, count, 20)]


def parts(lengths, rgb):
    return [direct(i, rgb[sum(lengths[:i]) * 3:][:n * 3]) for i, n in enumerate(lengths)]


def build(lengths):
    """What follows from the lengths. A mode is set only for headers that have lights, as DeviceUpdateMode does."""
    def mode(number):
        return [report(0x3B, header, 0, number) for header, n in enumerate(lengths) if n]

    def frame(rgb):
        """All reports for the first frame: direct mode (FF) for each header, then the colors, as far as each header stands them."""
        rgb = limited(rgb, [(sum(lengths[:i]), n, MA[0]) for i, n in enumerate(lengths)])
        return mode(0xFF) + sum(parts(lengths, rgb), [])

    return {"frame": frame, "closing": mode(5), "lights": sum(lengths)}  # Rainbow, without a color


CLOSING, frame = build(OUTPUTS)["closing"], build(OUTPUTS)["frame"]
CASES = [{"name": "other lengths", "answers": ANSWERS, "outputs": [0, 120, 1, 20], "opening": OPENING, **build([0, 120, 1, 20])}]


def part(light, rgb):
    """The reports when only this light changed."""
    return parts(OUTPUTS, rgb)[next(i for i in range(HEADERS) if light < sum(OUTPUTS[:i + 1]))]


def more(header, count):
    """One light more than the header has: in the last report, as a further report, and with the last report left open for it."""
    last = (count - 1) // 20 * 20
    return [report(0x40, 0x80 | header, last, count - last + 1), report(0x40, 0x80 | header, count, 1), report(0x40, 0x80 | header, last + 20, 1),
            report(0x40, header, last, 20)]


NEVER = [
    report(0x3F, 0x55), report(0x52, 0x53, 0, 1), report(0x52, 0x53), report(0x31, 0), report(0x31, 1), report(0xB1),  # save, SetGen1, channel info
    report(0x35, 0, 0, 0, 5), report(0x35, 0, 0, 0, 255), report(0x36, 0, 1), report(0x38, 1, 1),  # only for mainboards
    report(0x3B, HEADERS, 0, 5), report(0x3B, 255, 0, 255), report(0x3B, 0, 1, 5), report(0x3B, 0, 0, 20), report(0x3B, 0, 0, 14), report(0x3B, 0, 0, 1, 1, 1, 1, 1),
    report(0x3B, 1, 0, 255), report(0x3B, 1, 0, 5), report(0x3B, 1, 0, 0),  # nothing hangs on header 2
    report(0x40, 1, 0, 20), report(0x40, 0x81, 0, 20), report(0x40, 0x81, 0, 1), report(0x40, 0x81, 0, 0), report(0x40, 0x81, 20, 1),
    *more(0, OUTPUTS[0]), *more(2, OUTPUTS[2]), *more(3, OUTPUTS[3]),
    report(0x40, 0x80, 0, 20), report(0x40, 0x80, 20, 4), report(0x40, 0, 20, 5), report(0x40, 0, 10, 20),  # ends too soon, never or between
    report(0x40, HEADERS, 0, 20), report(0x40, 0x80 | HEADERS, 40, 20), report(0x40, 0x84, 0, 1),  # 4 is a mainboard's own LEDs
    report(0x40, 0x80, 120, 1), report(0x40, 0x80, 100, 20), report(0x40, 0, 0, 21), report(0x40, 0x80, 0, 0),
    report(0x40, 0x90, 0, 20), report(0x40, 0x10, 0, 20), report(0x40, 0x80, 20, 5, *[1] * 15, 9),
    report(0x83), report(0x02), report(0x30), report(0), report(0xFF), report(0x82, 1), report(0xB0, 0, 1),
    ("o", bytes(65)), ("o", bytes([0xED]) + report(0x82)[1][1:]), ("o", report(0x82)[1][:64]), ("o", report(0x82)[1] + b"\0"), ("o", b"\xec\x82"), ("o", b""),
    ("f", report(0x82)[1]), ("a", bytes([0xEC]) + bytes(64))]


def valid(way, r):
    """Whether the sources know such a report for this controller and these lengths, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0] != 0xEC:
        return False
    if r[1] in (0x82, 0xB0):
        return not any(r[2:])
    length = OUTPUTS[r[2] & 0x7F] if r[2] & 0x7F < HEADERS else 0
    if r[1] == 0x3B:  # a color only for the modes that have one; OpenRGB has no mode 14 or 15 to choose
        colored = r[4] in (1, 2, 3, 7, 9)
        return r[2] < HEADERS and length > 0 and not r[3] and r[4] in (*range(14), 16, 17, 18, 19, 255) and not any(r[8 if colored else 5:])
    if r[1] != 0x40:
        return False
    last, at, count = r[2] >> 7, r[3], r[4]
    return at % 20 == 0 and at < length and count == min(20, length - at) and last == (at + 20 >= length) and not any(r[5 + count * 3:])
