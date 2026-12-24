"""What the lights of newer ASUS ROG monitors and the ASUS light bar should get, written from OpenRGB's AsusMonitorController and not from the driver."""
from types import SimpleNamespace

VERSION = 0  # the firmware is not asked


def out(*data):
    return "o", bytes([0xEC, *data]).ljust(65, b"\0")


# Made up: page ff72 and usage a1 are OpenRGB's, 64 bytes in and out with the number ec.
DESCRIPTOR = bytes.fromhex("0672ff09a1a10185ec150026ff00750895400902810209039102c0")
ASK = out(0xB0)
INIT = out(0x35, 0, 0, 0, 0xFF, 0, 0, 1)


def monitor(number, interface, lights):
    """The number of lights is byte 32 of the answer. All its other bytes are made up, the 30 at the start is what ASUS main boards answer."""
    def frame(rgb):
        return [out(0x40, 0x84, 0, lights, *rgb)]
    answer = bytes([0xEC, 0x30, *range(0x42, 0x60), lights, 0x71, 0x72]).ljust(65, b"\0")
    return SimpleNamespace(ID="0b05:" + number, RELEASE="0100", INTERFACE=interface, LIGHTS=lights, DESCRIPTOR=DESCRIPTOR, VERSION=0,
                           ANSWERS=["o ecb0 " + answer.hex()], OPENING=[ASK, INIT], CLOSING=frame(bytes([32]) * lights * 3), frame=frame)


main = monitor("1b2b", 1, 9)
ID, RELEASE, INTERFACE, LIGHTS, ANSWERS, OPENING, CLOSING, frame = (
    getattr(main, name) for name in "ID RELEASE INTERFACE LIGHTS ANSWERS OPENING CLOSING frame".split())
OTHERS = [("0b05:1b2b", "0100", 0), ("0b05:1b2b", "0100", 2), ("1532:1b2b", "0100", 1), ("0b05:1b2c", "0100", 1), ("0b05:1ac8", "0100", 1),
          ("0b05:1ace", "0100", 1), ("0b05:1ace", "0100", 2), ("0b05:19b6", "0100", 1), ("0b05:18f3", "0100", 1), ("0b05:19b9", "0100", 1)]
STRANGERS = [([f"o ecb0 {bytes([0xEC, 0x30, *bytes(30), count]).ljust(65, bytes(1)).hex()}"], [ASK]) for count in (0, 21, 255)] + [(["o ecb0 ec30"], [ASK])]
GAP, FPS = 2, 25  # ms between reports, frames in a second: chosen by this project


def part(light, rgb):
    """Always the whole frame."""
    return frame(rgb)


MORE = [monitor("1ba3", 1, 1), monitor("1bc9", 1, 20), monitor("1bb4", 1, 3), monitor("1c9b", 1, 9), monitor("1bca", 1, 12), monitor("1ac8", 2, 15),
        monitor("1b2b", 1, 2)]

nine = out(0x40, 0x84, 0, 9, *[7] * 27)[1]
NEVER = [
    out(0x3F, 0x55), out(0x3F, 0x55, 0, 1), out(0x82), out(0x52, 0x53, 0, 1), out(0x38), out(0x3B, 0, 0x1D, 0, 5),  # save, version and other words of ASUS main boards
    out(0x35), out(0x35, 0, 0, 0, 1), out(0x35, 0, 0, 0, 0, 0, 0, 1), out(0x35, 0, 0, 1, 0xFF, 0, 0, 1), out(0x35, 1, 0, 0, 0xFF, 0, 0, 1), out(0x35, 0, 0, 0, 0xFF, 0, 0, 0),
    out(0x35, 0, 0, 0, 0xFF, 0, 0, 2), out(0x35, 0, 0, 0, 0xFF, 0, 0, 1, 1), out(0x36, 0, 1, 0, 0xFF, 0, 0, 1),
    out(0xB0, 1), out(0xB0, 0, 1), out(0xB1), out(0xB0, *[0] * 62, 1),
    out(0x40, 0x84, 0, 0), out(0x40, 0x84, 0, 1, *[7] * 3), out(0x40, 0x84, 0, 8, *[7] * 24), out(0x40, 0x84, 0, 10, *[7] * 30), out(0x40, 0x84, 0, 20, *[7] * 60),
    out(0x40, 0x84, 0, 21, *[7] * 60), out(0x40, 0x84, 0, 255, *[7] * 60), out(0x40, 0x84, 1, 9, *[7] * 27), out(0x40, 4, 0, 9, *[7] * 27), out(0x40, 0, 0, 9, *[7] * 27),
    out(0x40, 0x84, 0, 9, *[7] * 28), ("o", nine[:64] + b"\1"), ("o", nine[:64]), ("o", nine + b"\0"), ("o", nine[:32]), ("o", b"\0" + nine[1:]), ("o", b"\xee" + nine[1:]),
    ("o", bytes(65)), ("o", b""), ("f", nine), ("a", nine), ("f", ASK[1]), ("a", ASK[1]), ("f", INIT[1])]


def valid(way, r):
    """Whether the source knows such a report for a monitor that said 9 lights."""
    r = bytes(r)
    return (way, r) in OPENING or way == "o" and len(r) == 65 and r[:5] == b"\xEC\x40\x84\0\x09" and not any(r[32:])
