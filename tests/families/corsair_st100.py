"""What a Corsair ST100 RGB should get. Written from these sources and not from the driver: OpenRGB CorsairPeripheralController (it decides
where they differ), OpenLinkHub st100, ckb-next led_mousepad.c and the notes of ckb-next/corsair-protocol."""
ID, RELEASE, INTERFACE, LIGHTS = "1b1c:0a34", "0100", 0, 9  # in the order of the device: 4 is the logo, the others go around the foot
# Another interface, another vendor, and Corsair's MM700, K70 RGB, Scimitar and Void Elite.
OTHERS = [("1b1c:0a34", "0100", 1), ("1532:0a34", "0100", 0), *((f"1b1c:{product}", "0100", 0) for product in ("1b9b", "1b13", "1b1e", "0a50"))]
# Made up: no source gives the real one. OpenRGB looks for the page FFC2; 64 bytes in and out.
DESCRIPTOR = bytes.fromhex("06c2ff0901a101150026ff007508954009018102954009019102c0")
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 10, 25  # ms between reports, frames in a second: chosen by this project


def out(*message):
    return "o", bytes([0, *message]).ljust(65, b"\0")


CLOSING = [out(7, 4, 1)]


def part(light, rgb):
    """The report when only this light changed: all colors."""
    return [out(7, 0x22, 9, 0, *rgb)]


def frame(rgb):
    """All reports for a whole frame: the program controls the stand, it sets the lights, the colors."""
    return [out(7, 4, 2), out(7, 5, 2, 0, 3)] + part(0, rgb)


NEVER = [
    out(14, 1), out(14, 5), ("f", out(14, 1)[1]), ("a", bytes(65)), out(14, 0x13, 0x10, 1), out(14, 0x15, 1), out(255, 1, 60),  # reads
    out(7, 2), out(7, 2, 1), out(7, 2, 0xAA), out(7, 2, 0xF0), out(7, 12, 0xF0, 1), out(7, 13, 0xF0),  # reset, bootloader, firmware
    out(7, 4), out(7, 4, 3), out(7, 5, 2), out(7, 5, 2, 0, 1), out(7, 5, 2, 0, 2), out(7, 5, 2, 0, 4),  # 1 is for mice, 4 for the mat
    out(7, 5, 8, 0, 1), out(7, 5, 9, 0, 1), out(7, 10, 0, 0, 1), out(7, 0x40, 20), out(7, 0x40, 1, 0, 0x60, 0xC0), out(7, 0x48, 0xA1),
    out(7, 0x13, 2, 0, 1), out(7, 0x13, 5, 0, 1), out(7, 0x13, 0x10, 1, 255), out(7, 0x13, 0xD0), out(7, 0x14, 3, 1, 1, 1, 1),  # stored
    out(7, 0x15, 1), out(7, 0x16, 1), out(7, 0x17, 5, 0, *b"lght_00.d"), out(7, 0x17, 9), out(7, 0xAA), out(7, 0xAD, 0, 0, 100),
    out(7, 0x22, 0), out(7, 0x22, 8), out(7, 0x22, 10), out(7, 0x22, 15), out(7, 0x22, 20), out(7, 0x22, 9, 1),  # 15: mat, 20: OpenLinkHub
    out(7, 0x22, 9, 0, *bytes(27), 1), out(7, 0x25), out(7, 0x27, 0, 0, 0xD8), out(7, 0x28, 1, 3, 1), out(0x7F, 1, 60),
    out(8, 1, 3, 0, 2), out(8, 13, 0, 1), out(8, 6, 0, 9),  # MM700
    ("o", b""), ("o", bytes(64)), ("o", bytes(65)), ("o", out(7, 0x22, 9)[1][:-1]), ("o", out(7, 0x22, 9)[1] + b"\0"),
    ("o", b"\1" + out(7, 0x22, 9)[1][1:]), ("f", out(7, 0x22, 9)[1])]


def valid(way, r):
    """Whether the sources know such a report for this stand, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    return r[1:5] == b"\7\x22\x09\0" and not any(r[32:]) or r[1:6] in (b"\7\4\1\0\0", b"\7\4\2\0\0", b"\7\5\2\0\3") and not any(r[6:])
