"""What the lights of older ASUS ROG monitors should get, written from OpenRGB's AsusAuraMonitorController and not from the driver."""
from types import SimpleNamespace

VERSION = 0  # the firmware is not asked
ANSWERS, OPENING = [], []  # the source can read nothing


def write(place, value):
    """One value in the monitor: a feature report of 8 bytes, the last two zero."""
    return "f", bytes([3, 2, 0xA1, 0x80, place, value, 0, 0])


# Made up: page ffa0 and usage 1 are OpenRGB's, a feature of 7 bytes with the number 3. The interface 0 is a guess, the source names none.
DESCRIPTOR = bytes.fromhex("06a0ff0901a1018503150026ff00750895070902b102c0")


def display(number, first=16, begin=()):
    """Three lights from place first on, each red, blue, green, then 1 at a0. Some models want 0 at 20 and 30 before."""
    def frame(rgb):
        return [*(write(place, 0) for place in begin),
                *(write(first + i * 3 + j, rgb[i * 3 + color]) for i in range(3) for j, color in enumerate((0, 2, 1))), write(0xA0, 1)]
    return SimpleNamespace(ID="0b05:" + number, RELEASE="0100", INTERFACE=0, LIGHTS=3, DESCRIPTOR=DESCRIPTOR, VERSION=0, ANSWERS=[], OPENING=[],
                           CLOSING=frame(bytes([32]) * 9), frame=frame)


BEGIN = 0x20, 0x30
main = display("19b9", begin=BEGIN)
ID, RELEASE, INTERFACE, LIGHTS, CLOSING, frame = (getattr(main, name) for name in "ID RELEASE INTERFACE LIGHTS CLOSING frame".split())
OTHERS = [("0b05:19bb", "0100", 0), ("0b05:19b9", "0100", 1), ("0b05:19b9", "0100", 2), ("1532:19b9", "0100", 0), ("0b05:19ba", "0100", 0),
          ("0b05:1ace", "0100", 0), ("0b05:19b6", "0100", 0), ("0b05:1b2b", "0100", 0)]
GAP, FPS = 2, 10  # ms between reports, frames in a second: chosen by this project
MARK = 5  # all reports of a frame begin alike, the place is the fifth byte


def part(light, rgb):
    """Always the whole frame."""
    return frame(rgb)


MORE = [display("198c"), display("1919", first=0), display("1933"), display("1968", begin=BEGIN), display("186e", begin=BEGIN)]

red = write(16, 255)[1]
NEVER = [
    *(write(place, 1) for place in range(256) if place not in range(16, 25) and place != 0xA0),  # no place of a light, or not 0 at 20 and 30
    *(write(place, 0) for place in (*range(16), *range(25, 32), 0x21, 0x31, 0x9F, 0xA1, 0xFF)), write(0xA0, 0), write(0xA0, 2), write(0xA0, 255),
    ("f", red[:6] + b"\1\0"), ("f", red[:7] + b"\1"), ("f", b"\3\1" + red[2:]), ("f", b"\3\2\xa0" + red[3:]), ("f", red[:3] + b"\0" + red[4:]), ("f", red[:3] + b"\x81" + red[4:]),
    ("f", b"\0" + red[1:]), ("f", b"\1" + red[1:]), ("f", b"\xec" + red[1:]), ("f", red[:7]), ("f", red + b"\0"), ("f", red.ljust(65, b"\0")), ("f", b""), ("f", bytes(8)),
    ("o", red), ("a", red), ("a", b"\3" + bytes(7)), ("o", red.ljust(65, b"\0"))]


def valid(way, r):
    """Whether the source knows such a report for the PG32UQ."""
    return (way == "f" and len(r) == 8 and r[:4] == b"\3\2\xA1\x80" and not any(r[6:])
            and (16 <= r[4] <= 24 or (r[4], r[5]) in ((0x20, 0), (0x30, 0), (0xA0, 1))))
