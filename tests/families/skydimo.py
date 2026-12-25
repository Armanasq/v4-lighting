"""What a Skydimo SK0902 (a headset stand with 7 x 7 lights) should get, written from the source and not from native/skydimo.c.

OpenRGB a4d6ce27, SkydimoController/SkydimoHIDController: SkydimoHIDController.cpp: CalculateCRC8 (line 17: polynomial 07, from 00), SendPacket (107), SetLEDs (140:
green, red, blue; pieces of 60 bytes; then the end); SkydimoHIDController.h: 64 bytes with the report number 01, 49 lights, places of the
end's bytes; ...Detect.cpp (21 to 25): interface 0, page FF00, usage 1.

The end's 1E at byte 60 is the checksum of the 60 bytes before it, and so the checksum of the whole, at the usual byte 63, comes out as its 00: OpenRGB does not say so.
The lights are in the order of the reports. RGBController_SkydimoHID.cpp (25) says where they are: up and down in turns, from the bottom left. Its table stands in LIGHT_PLACES.
Chosen by this project and in no source: KEEPS (nobody says how long it keeps the colors), nothing on opening and closing, GAP, FPS, RELEASE, DESCRIPTOR.
No source limits the brightness, and neither does this.
"""
ID, RELEASE, INTERFACE, LIGHTS, VERSION, KEEPS = "1a86:e316", "0100", 0, 49, 0, True
OPENING, CLOSING, ANSWERS = [], [], []
GAP, FPS, MARK = 0, 20, 3
# Column and row of each light, copied from the source; 10 mm from one to the next is this project's guess.
TABLE = "06050403020100" "10111213141516" "26252423222120" "30313233343536" "46454443424140" "50515253545556" "66656463626160"
LIGHT_PLACES = [(int(x) * 10000, int(y) * 10000, 0) for x, y in zip(TABLE[::2], TABLE[1::2])]


def descriptor(page=0xFF00, number=1, size=63):
    """Made up from the page, usage, report number and size of the source: input and output."""
    return bytes([6, *page.to_bytes(2, "little"), 9, 1, 0xA1, 1, 0x85, number, 0x15, 0, 0x26, 0xFF, 0, 0x75, 8, 0x95, size, 9, 1, 0x81, 2, 9, 1, 0x91, 2, 0xC0])


DESCRIPTOR = descriptor()
OTHERS = [(ID, RELEASE, 1), (ID, RELEASE, 2), (ID, RELEASE, 0, {"descriptor": descriptor(page=0xFF01)}), (ID, RELEASE, 0, {"descriptor": descriptor(page=0x0C)}), (ID, RELEASE, 0, {"descriptor": descriptor(size=62)}),
          # 7523 and the like are the maker's chips for serial ports, with which Skydimo's other lights work
          *((number, RELEASE, 0) for number in ("1a86:7523", "1a86:e315", "1a86:e317", "1a86:55d3", "1532:e316"))]


def checksum(data):
    """CRC-8 with 07: the rest of dividing the data by 107 as polynomials."""
    rest = int.from_bytes(data, "big") << 8
    while rest.bit_length() > 8:
        rest ^= 0x107 << rest.bit_length() - 9
    return rest


assert checksum(b"123456789") == 0xF4  # the known value of this CRC


def colors(first, *data):
    """One report of colors, from this light on."""
    start = bytes([1, first, 0, *data]).ljust(63, b"\0")
    return "o", start + bytes([checksum(start)])


END = "o", bytes([1, 0xFF, 0xFF, 49]).ljust(60, b"\0") + bytes([0x1E, 0, 0, 0])


def frame(rgb):
    """All reports for a frame: 20, 20 and 9 lights, and the end."""
    grb = [rgb[i + c] for i in range(0, LIGHTS * 3, 3) for c in (1, 0, 2)]
    return [colors(at // 3, *grb[at:at + 60]) for at in range(0, LIGHTS * 3, 60)] + [END]


def part(light, rgb):
    """The reports when only this light changed: all of them."""
    return frame(rgb)


# By hand from SetLEDs and SendPacket, the checksums bit by bit as in CalculateCRC8: the first light is 010203, the last FEDCBA.
assert [r.hex() for _, r in frame(bytes([1, 2, 3]) + bytes(141) + bytes([0xFE, 0xDC, 0xBA]))] == [
    "010000020103" + "00" * 57 + "5b", "011400" + "00" * 60 + "9e", "012800" + "00" * 24 + "dcfeba" + "00" * 33 + "47", "01ffff31" + "00" * 56 + "1e000000"]

assert checksum(END[1][:60]) == 0x1E and checksum(END[1][:63]) == 0

NEVER = [colors(*data) for data in (
    # other first lights, lights after the last one, a byte that is always 0
    *((first, 9, 9, 9) for first in (1, 9, 10, 19, 21, 39, 41, 49, 60, 80, 128, 254, 255)), (40, *bytes(27), 1), (40, *bytes(59), 1), (255, 49), (0xFF, 0, 1))] + [
    ("o", b"\1\0\1" + bytes(60) + bytes([checksum(b"\1\0\1" + bytes(60))])), ("o", b"\1\0\xff" + bytes(60) + bytes([checksum(b"\1\0\xff" + bytes(60))])),
    # wrong checksums
    ("o", colors(0, 9)[1][:63] + b"\0"), ("o", colors(20, 9, 8)[1][:63] + b"\1"), ("o", b"\1" + bytes(63)),
    # the end with other numbers
    *(("o", END[1][:at] + bytes([v]) + END[1][at + 1:]) for at, v in ((1, 0), (1, 1), (1, 0xFE), (2, 0), (2, 1), (2, 0xFE), (3, 0), (3, 48), (3, 50), (3, 255), (4, 1), (59, 1), (60, 0), (60, 0x1F), (61, 1), (63, 1))),
    ("o", b"\1" + b"\xff" * 63), ("o", b"\1"), ("o", b""), ("o", bytes(64)), ("o", bytes(65)), ("o", b"\2" + colors(0, 9)[1][1:]), ("o", b"\0" + colors(0, 9)[1]), ("o", b"\0" + END[1]),
    ("o", colors(0, 9)[1] + b"\0"), ("o", colors(0, 9)[1][:63]), ("o", END[1][:61]), ("o", END[1] + b"\0"), ("f", colors(0, 9)[1]), ("a", colors(0, 9)[1]), ("f", END[1]), ("a", END[1]), ("a", b"\1" + bytes(63))]


def valid(way, r):
    """Whether the source knows such a report."""
    if (way, r) == END:
        return True
    return way == "o" and len(r) == 64 and r[0] == 1 and r[1] in (0, 20, 40) and not r[2] and r[63] == checksum(r[:63]) and not (r[1] == 40 and any(r[30:63]))
