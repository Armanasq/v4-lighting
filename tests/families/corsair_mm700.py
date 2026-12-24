"""What a Corsair MM700 RGB should get. Written from these sources and not from the driver: the USB trace of the maker's own program in issue
842 of ckb-next and OpenLinkHub mm700 (these two decide), ckb-next led_bragi.c, device_bragi.c (it decides how the lights are given back),
bragi_common.c and bragi_proto.h, and OpenRGB CorsairPeripheralV2Controller."""
ID, RELEASE, INTERFACE, LIGHTS = "1b1c:1b9b", "0100", 1, 3
# Its other interfaces, another vendor, and Corsair's MM800, K70 RGB, K100, K57, a wireless receiver and Harpoon Wireless.
OTHERS = [("1b1c:1b9b", "0100", 0), ("1b1c:1b9b", "0100", 2), ("1532:1b9b", "0100", 1), *((f"1b1c:{product}", "0100", 1) for product in (
    "1b3b", "1b13", "1b7c", "1b6e", "1ba6", "1b5e"))]
DESCRIPTOR = bytes.fromhex("0642ff0901a101150026ff007508954009018102954009019102c0")  # as seen on relatives
# From the trace: 0, the command again, 0 for no error, and to the question for the product 1b9b, low byte first. The device has no report
# numbers, so what is read begins with the message itself. The trace has no answer to closing a handle (5): assumed to look like the others.
ANSWERS = [f"o {begins} {bytes(answer).ljust(64, bytes(1)).hex()}" for begins, answer in (
    ("00080212", (0, 2, 0, 0x9B, 0x1B)), ("00080103", (0, 1)), ("00080d00", (0, 13)), ("00080600", (0, 6)), ("00080501", (0, 5)))]
VERSION = 0
GAP, FPS = 2.5, 25  # ms between reports, frames in a second: chosen by this project


def out(*message):
    return "o", bytes([0, *message]).ljust(65, b"\0")


OPENING = [out(8, 2, 0x12)]  # which product are you?
CLOSING = [out(8, 5, 1, 0), out(8, 1, 3, 0, 1)]  # closes handle 0; mode: the device itself


def part(light, rgb):
    """The report when only this light changed: 9 bytes for handle 0, all red, all green, all blue."""
    return [out(8, 6, 0, 9, 0, 0, 0, *rgb[0::3], *rgb[1::3], *rgb[2::3])]


def frame(rgb):
    """All reports for a whole frame: mode program, handle 0 for the lights (1), the colors."""
    return [out(8, 1, 3, 0, 2), out(8, 13, 0, 1)] + part(0, rgb)


NEVER = [
    *(out(8, 2, what) for what in (1, 2, 3, 0x0F, 0x10, 0x11, 0x13, 0x14, 0x36, 0x41, 0x5F)), ("a", bytes(65)),  # other reads
    out(8, 1, 1, 0, 4), out(8, 1, 2, 0, 0xE8, 3), out(8, 1, 2), out(8, 1, 0x44, 0, 3), out(8, 1, 7, 0, 1),  # polling, brightness, snap
    out(8, 1, 0x1E, 0, 1), out(8, 1, 0x1F, 0, 7), out(8, 1, 0x21, 0, 0x20, 3), out(8, 1, 0x2F, 0, 255),  # what mice have
    out(8, 1, 3), out(8, 1, 3, 0, 3), out(8, 1, 3, 0, 2, 1), out(8, 1, 3, 1, 2),
    out(8, 13, 0, 0x22), out(8, 13, 0, 0x10), out(8, 13, 0, 5), out(8, 13, 0, 6), out(8, 13, 0, 1, 1),  # K100, one color, pairing, its key
    out(8, 13, 1, 1), out(8, 13, 1, 5), out(8, 13, 2, 0x2E), out(8, 5, 1, 1), out(8, 5, 1, 2),  # other handles
    out(8, 7), out(8, 7, 0, 255), out(8, 8), out(8, 8, 1), out(8, 9), out(8, 9, 1),  # more to write, read from a handle
    out(8, 6, 1, 9), out(8, 6, 0, 3), out(8, 6, 0, 8), out(8, 6, 0, 10), out(8, 6, 0, 18), out(8, 6, 0, 9, 1),
    out(8, 6, 0, 9, 0, 0, 0, *bytes(9), 1), out(8, 6, 0, 11, 0, 0, 0, 0x12),
    out(9, 1, 3, 0, 2), out(9, 13, 0, 1), out(9, 6, 0, 9), out(0x80, 1, 3, 0, 2), out(0x80, 6, 0, 9),  # through a receiver, K57
    out(7, 4, 2), out(7, 5, 2, 0, 4), out(7, 0x22, 15), out(7, 2, 0xAA), out(14, 1),  # MM800
    ("o", b""), ("o", bytes(64)), ("o", bytes(65)), ("o", out(8, 6, 0, 9)[1][:-1]), ("o", out(8, 6, 0, 9)[1] + b"\0"),
    ("o", b"\1" + out(8, 6, 0, 9)[1][1:]), ("o", out(8, 6, 0, 9)[1].ljust(1025, b"\0")), ("f", out(8, 6, 0, 9)[1])]


def valid(way, r):
    """Whether the sources know such a report for this mat, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1:8] == b"\x08\x06\0\x09\0\0\0":
        return not any(r[17:])
    # The only one that is not sent here: the sign of life (0x12), which the sources send every 20 to 50 s.
    return r[1:6] in (b"\x08\1\3\0\1", b"\x08\1\3\0\2", b"\x08\x0d\0\1\0", b"\x08\5\1\0\0", b"\x08\x12\0\0\0", b"\x08\2\x12\0\0") and not any(r[6:])
