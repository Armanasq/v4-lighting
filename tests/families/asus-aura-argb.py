"""What ASUS's "Aura Addressable" controller 18a3 should get, written from the sources and not from native/asus_aura.c.

OpenRGB a4d6ce27: AsusAuraUSBController.cpp, AsusAuraAddressableController.cpp, RGBController_AsusAuraUSB.cpp.
"""
ID, RELEASE, INTERFACE = "0b05:18a3", "", 0
HEADERS, RUN = 4, 120  # the table below at 02, and the project's choice
LIGHTS = HEADERS * RUN
OPTIONS = {"chains": {ID: [RUN] * HEADERS}}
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
CLOSING = [report(0x3B, header, 0, 5) for header in range(HEADERS)]  # Rainbow, without a color
VERSION = 0x0102
GAP, FPS = 1, 20  # chosen by this project


def direct(header, rgb):
    """One header whole: 20 lights in a report, the last one with 80 in the channel shows them."""
    return [report(0x40, header | 0x80 * (at == RUN - 20), at, 20, *rgb[at * 3:][:60]) for at in range(0, RUN, 20)]


def headers(rgb):
    return [direct(i, rgb[i * RUN * 3:][:RUN * 3]) for i in range(HEADERS)]


def frame(rgb):
    """All reports for the first frame: direct mode (FF) for each header, then the colors."""
    return [report(0x3B, header, 0, 0xFF) for header in range(HEADERS)] + sum(headers(rgb), [])


def part(light, rgb):
    """The reports when only this light changed."""
    return headers(rgb)[light // RUN]


NEVER = [
    report(0x3F, 0x55), report(0x52, 0x53, 0, 1), report(0x52, 0x53), report(0x31, 0), report(0x31, 1), report(0xB1),  # save, SetGen1, channel info
    report(0x35, 0, 0, 0, 5), report(0x35, 0, 0, 0, 255), report(0x36, 0, 1), report(0x38, 1, 1),  # only for mainboards
    report(0x3B, HEADERS, 0, 5), report(0x3B, 255, 0, 255), report(0x3B, 0, 1, 5), report(0x3B, 0, 0, 20), report(0x3B, 0, 0, 14), report(0x3B, 0, 0, 1, 1, 1, 1, 1),
    report(0x40, HEADERS, 0, 20), report(0x40, 0x80 | HEADERS, 100, 20), report(0x40, 0x84, 0, 1),  # 4 is a mainboard's own LEDs
    report(0x40, 0x80, 120, 1), report(0x40, 0x80, 100, 21), report(0x40, 0x80, 110, 20), report(0x40, 0, 0, 21), report(0x40, 0x80, 0, 0),
    report(0x40, 0x90, 0, 20), report(0x40, 0x10, 0, 20), report(0x40, 0x80, 0, 1, 1, 1, 1, 9),
    report(0x83), report(0x02), report(0x30), report(0), report(0xFF), report(0x82, 1), report(0xB0, 0, 1),
    ("o", bytes(65)), ("o", bytes([0xED]) + report(0x82)[1][1:]), ("o", report(0x82)[1][:64]), ("o", report(0x82)[1] + b"\0"), ("o", b"\xec\x82"), ("o", b""),
    ("f", report(0x82)[1]), ("a", bytes([0xEC]) + bytes(64))]


def valid(way, r):
    """Whether the sources know such a report for this controller, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0] != 0xEC:
        return False
    if r[1] in (0x82, 0xB0):
        return not any(r[2:])
    if r[1] == 0x3B:  # a color only for the modes that have one; OpenRGB has no mode 14 or 15 to choose
        colored = r[4] in (1, 2, 3, 7, 9)
        return r[2] < HEADERS and not r[3] and r[4] in (*range(14), 16, 17, 18, 19, 255) and not any(r[8 if colored else 5:])
    if r[1] != 0x40:
        return False
    header, last, at, count = r[2] & 0x7F, r[2] >> 7, r[3], r[4]
    if header >= HEADERS or at % 20 or any(r[5 + count * 3:]):
        return False
    return 1 <= count <= 20 and at + count <= RUN if last else count == 20 and at + 20 < RUN  # a shorter chain ends sooner
