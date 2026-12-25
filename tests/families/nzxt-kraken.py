"""What an NZXT Kraken X42, X52, X62, X72 (1e71:170e) or M22 (1715) should get, written from the sources and not from native/nzxt_kraken.c.

 liquidctl 292dc561  driver/kraken2.py: set_color with "super-fixed" on the channel "sync", speed "normal", direction "forward": 02 4C, channel 0, mode 0,
                     speed 2, the logo as green, red, blue, then the 8 LEDs of the ring as red, green, blue; filled up to 65 bytes (_WRITE_LENGTH)
 OpenRGB a4d6ce27    NZXTKrakenController.cpp: UpdateEffect and SendEffect: the same bytes, filled up to 64; ToLogoColor changes only the logo;
                     RGBController_NZXTKraken.cpp: DeviceUpdateLEDs: channel 0 (sync), normal speed; SetupZones: the logo, then the ring of 8
 docs/kraken-x2-m2-guide.md of liquidctl, line 10: what is set lasts as long as the cooler has power

Difference: 64 or 65 bytes in all. So the descriptor has to say it.
Chosen by this project and in no source: another size is refused, nothing at the start (liquidctl's would set the pump) and at the end, GAP, FPS, RELEASE, DESCRIPTOR.
The cooler tells its version by itself in the report 04, but nobody waits for that: VERSION is 0.
"""
from types import SimpleNamespace

ID, RELEASE, INTERFACE = "1e71:170e", "0100", 0
LIGHTS, VERSION = 9, 0
OPENING, ANSWERS, CLOSING = [], [], []
GAP, FPS, MARK = 0, 20, 5  # five bytes, then colors
VARIANTS = ("64",)


def descriptor(size, number=2):
    """A vendor page (FF00), the status 04 from the device (that number: the kernel's nzxt-kraken2.c, 64 bytes: both sources), and a report of `size` bytes and its number to it."""
    return bytes.fromhex("0600ff0901a101150026ff0075088504953f09018102") + bytes([0x85, number, 0x95, size, 9, 1, 0x91, 2, 0xC0])


def report(*data, size=None):
    return "o", bytes(data).ljust(size or SIZE, b"\0")


def frame(rgb):
    """The one report for a whole frame."""
    return [report(2, 0x4C, 0, 0, 2, rgb[1], rgb[0], rgb[2], *rgb[3:])]


def part(light, rgb):
    """The reports when only this light changed: the same one."""
    return frame(rgb)


def choose(variant=""):
    size = int(variant or 65)
    globals().update(SIZE=size, DESCRIPTOR=descriptor(size - 1), OTHERS=[
        (ID, RELEASE, 1), ("1e71:170d", RELEASE, 0), ("1e71:170f", RELEASE, 0), ("1e71:1714", RELEASE, 0), ("1e71:1711", RELEASE, 0), ("1e71:2007", RELEASE, 0), ("2433:170e", RELEASE, 0),
        *((ID, RELEASE, 0, {"descriptor": one}) for one in (*map(descriptor, (0, 16, 32, 62, 65, 128)), descriptor(size - 1, 3)))])
    globals().update(NEVER=never(), MORE=[SimpleNamespace(ID="1e71:1715", RELEASE=RELEASE, INTERFACE=0, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[], LIGHTS=9, frame=frame, CLOSING=[])])


def never():
    good = frame(bytes([9]) * 27)[0][1]
    return [
        # the pump (C0, 40) and the fan (80, 00): each point of a profile, and at once
        *(report(2, 0x4D, base + i, 20 + i, duty) for base in (0x80, 0xC0) for i in (0, 1, 35) for duty in (0, 50, 100)), *(report(2, 0x4D, base, 0, duty) for base in (0, 0x40) for duty in (0, 100)),
        report(2, 0x4D), report(2, 0x4B), report(2, 0x4E), report(2), report(1), report(0), report(0, 2, 0x4C), report(3, 0x4C, 0, 0, 2), report(2, 0),
        *(report(2, 0x4C, 0, mode, 2, 9, 9, 9) for mode in range(1, 16)),  # effects
        *(report(2, 0x4C, channel, 0, 2, 9, 9, 9) for channel in (1, 2, 3, 4, 8, 0x10, 0x20, 255)),  # only logo, only ring, moving, backwards
        *(report(2, 0x4C, 0, 0, speed, 9, 9, 9) for speed in (0, 1, 3, 4, 5, 0x0A, 0x22, 0x42, 255)),  # other speeds, sizes and steps
        report(*good[:32], 1), ("o", good[:-1] + b"\1"), ("o", good[:-1]), ("o", good + b"\0"), ("o", good.ljust(129 - SIZE, b"\0")[:129 - SIZE]), ("o", good[:32]), ("o", good[:5]),
        ("o", b""), ("o", b"\2"), ("o", good[1:]), ("o", b"\0" + good), ("f", good), ("a", good), ("a", b"\2" + bytes(SIZE - 1)), ("a", b"\4" + bytes(63))]


def valid(way, r):
    """Whether the sources know such a report for a whole frame, apart from the list above."""
    return way == "o" and len(r) == SIZE and r[:5] == bytes([2, 0x4C, 0, 0, 2]) and not any(r[32:])


choose()
# By hand from SendEffect and UpdateEffect: the logo 010203 as 020103, the ring red, green, blue, 000000 ... and at its end FEDCBA.
assert frame(bytes.fromhex("010203" "ff0000" "00ff00" "0000ff" + "00" * 12 + "fedcba"))[0][1].hex() == (
    "024c000002" "020103" "ff0000" "00ff00" "0000ff" + "00" * 12 + "fedcba" + "00" * 33)
