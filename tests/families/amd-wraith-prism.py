"""What an AMD Wraith Prism cooler (2516:0051) should get, written from the sources and not from native/wraith_prism.c.

 OpenRGB a4d6ce27  AMDWraithPrismController.cpp: SendEnableCommand(true): 41 03; SendApplyCommand: 51 28 00 00 E0; SendDirectPacket: C0 01, how many, 0, then
                   number, red, green, blue of each; every one is answered with 64 bytes; RGBController_AMDWraithPrism.cpp: SetupZones: the logo is 0, the
                   fan 1, the ring 8 to 2 and 10 to 9 (hex); DeviceUpdateMode: "Direct" is 41 03 and apply; DeviceUpdateLEDs: logo and fan in one
                   report, the ring in the next; ...Detect.cpp: interface 1, page FF00
 cm-rgb            ctrl.py: restore(): load 50, 41 03, 41, apply; 50 55 saves

Difference: 41 03 switches direct mode on in OpenRGB and is "power off" in cm-rgb, which uses it only on the way back.
Chosen by this project and in no source: only the report with the change, restore() without its first message, FPS, RELEASE, and in DESCRIPTOR all but the page
and the 64 bytes. What the cooler answers, but for the text of its firmware, is in no source either: here it repeats the first bytes.
"""
ID, RELEASE, INTERFACE = "2516:0051", "0100", 1
RING = [8, 7, 6, 5, 4, 3, 2, 0x10, 0x0F, 0x0E, 0x0D, 0x0C, 0x0B, 0x0A, 9]
LIGHTS, VERSION = 17, 0
GAP, FPS = 0, 20


def descriptor(page, size=64):
    """A page, usage 1, input and output of 64 bytes, no report number."""
    return bytes([6, page & 255, page >> 8]) + bytes.fromhex("0901a101150026ff0075089540090181020901") + bytes([0x95, size, 0x91, 2, 0xC0])


DESCRIPTOR = descriptor(0xFF00)
OTHERS = [(ID, RELEASE, 0), (ID, RELEASE, 2), (ID, RELEASE, 1, {"descriptor": descriptor(0xFF01)}), (ID, RELEASE, 1, {"descriptor": descriptor(0x0C)}), (ID, RELEASE, 1, {"descriptor": descriptor(0xFF00, 32)}),
          ("2516:0050", RELEASE, 1), ("2516:0052", RELEASE, 1), ("2516:0173", RELEASE, 1), ("1022:0051", RELEASE, 1)]


def report(*data, fill=0):
    return "o", bytes([0, *data]).ljust(65, bytes([fill]))


DIRECT, APPLY = report(0x41, 3), report(0x51, 0x28, 0, 0, 0xE0)
OPENING = [report(0x12, 0x20)]  # GetFirmwareVersionString: its text is in bytes 8, 10, 12 ... of the answer
CLOSING = [report(0x50), report(0x41, 3), report(0x41), APPLY]
ANSWERS = [f"o 00{starts} {bytes.fromhex(starts).ljust(64, bytes(1)).hex()}" for starts in ("4103", "4100", "5128", "5000", "c00102", "c0010f")] + [f"o 001220 {(bytes([0x12, 0x20] + [0] * 6) + 'V1.03'.encode('utf-16-le')).ljust(64, bytes(1)).hex()}"]
STRANGERS = [([f"o 001220 {bytes([0x12, 0x20]).ljust(64, bytes(1)).hex()}"], OPENING)]  # it only says back what it hears


def colors(numbers, rgb):
    return report(0xC0, 1, len(numbers), 0, *(v for i, number in enumerate(numbers) for v in (number, *rgb[i * 3:i * 3 + 3])))


def both(rgb):
    return [colors([0, 1], rgb), colors(RING, rgb[6:])]


def frame(rgb):
    """All reports for a whole frame."""
    return [DIRECT, APPLY, *both(rgb)]


def part(light, rgb):
    """The reports when only this light changed."""
    return [both(rgb)[light > 1]]


# By hand from SendDirectPacket: logo 010203, fan 040506, the ring dark but for its first and last light (FF0000, FEDCBA).
assert [r.hex() for _, r in frame(bytes([1, 2, 3, 4, 5, 6, 0xFF]) + bytes(41) + bytes([0xFE, 0xDC, 0xBA]))] == [
    "004103" + "00" * 62, "00512800" "00e0" + "00" * 59, "00c0010200" "00010203" "01040506" + "00" * 52,
    "00c0010f00" "08ff0000" "07000000" "06000000" "05000000" "04000000" "03000000" "02000000" "10000000" "0f000000" "0e000000" "0d000000" "0c000000" "0b000000" "0a000000" "09fedcba"]

NEVER = [
    report(0x50, 0x55), *(report(0x50, value) for value in (1, 2, 0x54, 0x56, 0xAA, 255)), report(0x50, 0, 0x55), report(0x55), report(0x51, 0x55),  # 50 55 saves
    *(report(0x51, 0x2C, 1, 0, channel, 0xFF, 0x20, mode, 0xFF, 255, 9, 9, 9, 0, 0, 0, fill=0xFF) for channel, mode in ((0, 0xFF), (1, 3), (2, 0xFF), (5, 1), (6, 1), (7, 5), (9, 0xC3), (0x0A, 0x4A))),
    report(0x51, 0x2C, 1, 0, 0xFE), report(0x51, 0xA0, 1, 0, 0, 3, 0, 0, 5, 6, *[7] * 15), report(0x51, 0xA0, 1), report(0x51, 0x96),  # effects, and which light follows which
    report(0x51, 0x71, 0, 0, 1, 0, 0xFF, 0x4A, 2, 0, 0xFF, 0x4A, 3, 0, 0xFF, 0x4A, 4, 0, 0xFF, 0x4A), report(0x51, 0x71),  # mirage
    report(0x41, 0x80), report(0x41, 1), report(0x41, 2), report(0x41, 4), report(0x41, 3, 1), report(0x41, 0, 1), report(0x40), report(0x42), report(0x43),
    report(0x12), report(0x12, 0x21), report(0x12, 0x20, 1), report(0x52, 0x28), report(0x52, 0x2C, 1, 0, 5), report(0x52),  # questions that nobody needs
    report(0x51, 0x28), report(0x51, 0x28, 0, 0, 0xE1), report(0x51, 0x28, 0, 0, 0xE0, 1), report(0x51, 0x28, 1, 0, 0xE0), report(0x51), report(0), report(0xFF),
    colors([0], [9] * 3), colors([1], [9] * 3), colors([1, 0], [9] * 6), colors([0, 2], [9] * 6), colors([0, 1, 2], [9] * 9), colors([0, 0x11], [9] * 6), colors([0xFF, 1], [9] * 6),
    colors(RING[:14], [9] * 42), colors(RING[::-1], [9] * 45), colors([*RING[:14], 0x11], [9] * 45), colors([*RING[:14], 0], [9] * 45), colors([0, *RING[1:]], [9] * 45), colors([], []),
    report(0xC0, 1, 2, 1, 0, 9, 9, 9, 1, 9, 9, 9), report(0xC0, 1, 2, 0, 0, 9, 9, 9, 1, 9, 9, 9, 2), report(0xC0, 2, 2, 0, 0, 9, 9, 9, 1, 9, 9, 9), report(0xC0, 0, 2, 0, 0, 9, 9, 9, 1, 9, 9, 9),
    report(0xC0, 1, 0x10, *both([9] * 51)[1][1][4:]), report(0xC0, 1, 0x0E, *both([9] * 51)[1][1][4:]), report(0xC0, 1, 255), report(0xC1, 1, 2, 0, 0, 9, 9, 9, 1, 9, 9, 9),
    ("o", APPLY[1][:64]), ("o", APPLY[1] + b"\0"), ("o", APPLY[1][1:]), ("o", b"\1" + APPLY[1][1:]), ("o", APPLY[1][:6]), ("o", b""), ("o", b"\0"), ("o", bytes(65)),
    ("f", APPLY[1]), ("a", APPLY[1]), ("a", bytes(65)), ("f", report(0x50)[1])]


def valid(way, r):
    """Whether the sources know such a report on the way there or back, apart from the list above."""
    if way != "o" or len(r) != 65:
        return False
    if (way, r) in (*OPENING, DIRECT, APPLY, *CLOSING):
        return True
    numbers = {2: [0, 1], 15: RING}.get(r[3], [])
    return r[:3] == b"\0\xc0\1" and not r[4] and len(numbers) > 0 and [*r[5::4]][:len(numbers)] == numbers and not any(r[5 + len(numbers) * 4:])
