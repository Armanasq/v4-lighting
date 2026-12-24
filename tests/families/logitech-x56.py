"""What the stick of a Logitech X56 should get, written from OpenRGB's LogitechX56Controller.cpp and not from the driver.

SetColor() there: feature report 9 with 64 bytes; byte 2 is 2 for brightness (byte 3, 0 to 100) and 3 for the color (bytes 3 to 5).
Save() there, report 1, stores: never sent.
"""
ID, RELEASE, INTERFACE, LIGHTS = "0738:2221", "0100", 2, 1
OTHERS = [("0738:2221", "0100", 0), ("0738:2221", "0100", 1), ("0738:2222", "0100", 2), ("046d:2221", "0100", 2)]
# Made up: OpenRGB only tells page FF00, usage 1. A feature report 9 with 63 bytes.
DESCRIPTOR = bytes.fromhex("0600ff0901a1018509150026ff007508953f0901b102c0")
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0
GAP, FPS = 1, 20  # ms between reports, frames in a second: chosen by this project, the source gives no limit


def tell(*data):
    return "f", bytes([9, 0, *data]).ljust(64, b"\0")


def frame(rgb):
    """Both reports, for every color."""
    return [tell(2, 100), tell(3, *rgb[:3])]


def part(light, rgb):
    """The reports when only this light changed: the same."""
    return frame(rgb)


COLOR = tell(3, 9, 8, 7)[1]
NEVER = [
    ("f", bytes([1, 1]).ljust(64, b"\0")), ("f", bytes([1, 0]).ljust(64, b"\0")), ("o", bytes([1, 1]).ljust(64, b"\0")),  # save
    *(tell(2, brightness) for brightness in (0, 1, 50, 99, 101, 255)), tell(2, 100, 1), *(tell(command, 100) for command in (0, 1, 4, 5, 255)),
    *(("f", COLOR[:at] + b"\1" + COLOR[at + 1:]) for at in (0, 1, *range(6, 64))), *(("f", bytes([number]) + COLOR[1:]) for number in (0, 2, 8, 10, 0x11)),
    *(("f", COLOR[:size]) for size in (0, 1, 6, 63)), ("f", COLOR + b"\0"), ("f", bytes(64)), ("o", COLOR), ("a", COLOR), ("a", bytes([9]) + bytes(63))]


def valid(way, r):
    """Whether such a report may go out: full brightness, or a color."""
    return way == "f" and len(r) == 64 and r[:2] == b"\x09\x00" and (r[2] == 2 and r[3] == 100 and not any(r[4:]) or r[2] == 3 and not any(r[6:]))
