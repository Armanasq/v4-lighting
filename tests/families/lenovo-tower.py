"""What a Lenovo Legion T5 (boards 3787 and 378B) should get, written from the source and not from native/lenovo_tower.c.

 OpenRGB a4d6ce27  Controllers/LenovoMotherboardController (facts only). LenovoMotherboardController.cpp: SetMode lines 50 to 89 (two messages for a
                   zone), DisableSync, Apply and SendCommand 91 to 117. LenovoMotherboardController.h: the zones and the commands.
                   RGBController_LenovoMotherboard.cpp: Direct (mode 1, speed 1, brightness 4), DeviceUpdateLEDs 243 to 284: all zones, then 42, then 2D.
                   LenovoMotherboardControllerDetect.cpp: usage FF89:CC, and only the boards 3787 and 378B are known not to store every change.

Chosen by this project and in no source: rising order (OpenRGB begins with the CPU fan), only the zones that changed (OpenRGB: always all), the ambient
light 18 is left alone (OpenRGB sends it, without a color), nothing for the zones 10 and 18 that 378B has not connected (OpenRGB sends them too),
interface 0, nothing at the opening and at the end, GAP, FPS. RELEASE is unknown.
"""
ID, RELEASE, INTERFACE, VERSION = "17ef:c955", "", 0, 0
FORMS = {
    "": dict(BOARD="3787", ZONES=(0x10, 0x11, 0x12, 0x13, 0x14, 0x17)),  # front fans 1, rear fan, top, CPU fan, front fans 2, logo
    "378b": dict(BOARD="378B", ZONES=(0x11, 0x12, 0x13, 0x14, 0x17)),  # rear fan, top, CPU fan, bottom fans, logo
}
VARIANTS = tuple(FORMS)[1:]
GAP, FPS = 1, 20
# Made up from what the source says: one collection, a feature report CC with 63 bytes behind the number.
DESCRIPTOR = bytes.fromhex("0689ff09cca10185cc150026ff007508953f09ccb102c0")
SHORT, OUTPUT, ELSE, UNNUMBERED = (DESCRIPTOR.replace(*map(bytes.fromhex, pair)) for pair in (
    ("953f", "953e"), ("b102", "9102"), ("0689ff09cc", "0689ff0910"), ("85cc", "")))
OTHERS = [(ID, RELEASE, 1), (ID, RELEASE, 2), ("17ef:c956", RELEASE, 0), ("17ef:c950", RELEASE, 0), ("1532:c955", RELEASE, 0), ("048d:c955", RELEASE, 0),
          *[(ID, RELEASE, 0, {"descriptor": d}) for d in (SHORT, OUTPUT, ELSE, UNNUMBERED)]]
OTHER_BOARDS = [None, "", "378b", "3786", "3788", "378A", "378C", "378", "3787B", "378B0", " 3787", "3787 ", "03787", "3716", "LNVNB161216", "X" * 120]
ANSWERS, OPENING, CLOSING = [], [], []


def report(*start):
    return "f", bytes([0xCC, *start]).ljust(64, b"\0")


END = [report(0x42, 0, 0), report(0x2D, 0xFF, 0xFF)]  # nothing takes turns, then show it


def lit(zone, rgb):
    """The two messages of one zone: mode 1, speed 1, brightness 4, color. In the second one that stands from byte 33 on."""
    return [report(zone, 1, 1, 4, *rgb), report(0x28, 6, *bytes(30), zone, 1, 1, 4, *rgb)]


def frame(rgb):
    """All reports for the first frame."""
    return [r for i, zone in enumerate(ZONES) for r in lit(zone, rgb[i * 3:][:3])] + END


def part(light, rgb):
    """The reports when only this light changed."""
    return lit(ZONES[light], rgb[light * 3:][:3]) + END


def valid(way, r):
    """Whether the source knows such a report for this board, apart from the list above."""
    return (way, r) in END or way == "f" and len(r) == 64 and any((way, r) == one for zone in ZONES for at in (5, 37) for one in lit(zone, r[at:at + 3]))


def whole(text):
    return "f", bytes.fromhex(text).ljust(64, b"\0")


def choose(variant=""):
    """Switch this file to one of the boards."""
    globals().update(FORMS[variant])
    count, last = len(ZONES), 0x17
    rest = [zone for zone in range(256) if zone not in ZONES]
    second = bytes([0xCC, 0x28, 6]).ljust(33, b"\0")
    # By hand, byte for byte, and not with lit(): only the logo red-ish on black, then nothing new, then the first and the last light.
    dark, logo = bytes(count * 3), bytes((count - 1) * 3) + bytes((0xAB, 0xCD, 0xEF))
    first = f"{ZONES[0]:02x}"
    end = [whole("cc420000"), whole("cc2dffff")]
    pictures = [(dark, [whole(text) for zone in ZONES for text in (f"cc{zone:02x}010104000000", "cc2806" + "00" * 30 + f"{zone:02x}010104000000")] + end),
                (logo, [whole("cc17010104abcdef"), whole("cc2806" + "00" * 30 + "17010104abcdef")] + end),
                (logo, []),
                (bytes((1, 2, 3)) + dark[3:], [whole(f"cc{first}010104010203"), whole("cc2806" + "00" * 30 + f"{first}010104010203"),
                                               whole("cc17010104000000"), whole("cc2806" + "00" * 30 + "17010104000000")] + end)]
    a, b = lit(last, (9, 8, 7))
    never = [
        report(0x5E), report(0x5E, 0, 0), report(0x5E, 0xFF, 0xFF), report(0x5E, 1),  # stores
        report(0x2D), report(0x42, 1), report(0x42, 0, 1), report(0x42, 0xFF, 0xFF), report(0x42, 0, 0, 1), report(0x42, 1, 1),  # sync on
        report(0x2D, 0, 0), report(0x2D, 0xFF), report(0x2D, 0xFF, 7), report(0x2D, 0, 0xFF), report(0x2D, 0xFF, 0xFF, 0xFF), report(0x2D, 0xFF, 0xFF, 0, 1),
        *[report(zone, 1, 1, 4, 9, 8, 7) for zone in rest], *[report(0x28, 6, *bytes(30), zone, 1, 1, 4, 9, 8, 7) for zone in rest],
        report(0x18, 1, 2, 4), report(0x18, 0, 2, 4), report(0x18, 0, 2, 1), report(0x28, 6, *bytes(30), 0x18, 1, 2, 4), report(0x28, 6, *bytes(30), 0x18, 0, 2, 4),
        *[one for mode in (0, 2, 3, 4, 5, 6, 9, 0x0A, 0x0B, 0x0C, 0xFF) for one in (report(last, mode, 1, 4, 9, 8, 7), report(0x28, 6, *bytes(30), last, mode, 1, 4, 9, 8, 7))],
        *[one for speed in (0, 2, 3, 4, 5, 0xFF) for one in (report(last, 1, speed, 4, 9, 8, 7), report(0x28, 6, *bytes(30), last, 1, speed, 4, 9, 8, 7))],
        *[one for bright in (0, 1, 2, 3, 5, 0x64, 0xFF) for one in (report(last, 1, 1, bright, 9, 8, 7), report(0x28, 6, *bytes(30), last, 1, 1, bright, 9, 8, 7))],
        *[report(0x28, two, *bytes(30), last, 1, 1, 4, 9, 8, 7) for two in (0, 1, 5, 7, 0xFF)], report(0x28), report(0x28, 6), report(0x28, 6, last, 1, 1, 4, 9, 8, 7),
        report(0x28, 6, last, *bytes(29), last, 1, 1, 4, 9, 8, 7), ("f", second + bytes((last, 1, 1, 4, 9, 8, 7, last, 1, 1, 4, 9, 8, 7)) + bytes(17)),  # twice
        report(last, 1, 1, 4, 9, 8, 7, 1), report(last, 1, 1, 4, 9, 8, 7, last, 1, 1, 4, 9, 8, 7), report(0x28, 6, *bytes(30), last, 1, 1, 4, 9, 8, 7, 1),
        report(last, 1, 1, 4, 9, 8, 7, *bytes(55), 1), report(0x28, 6, *bytes(30), last, 1, 1, 4, 9, 8, 7, *bytes(23), 1),
        report(0x28, 6, 1, *bytes(29), last, 1, 1, 4, 9, 8, 7), report(0x28, 6, *bytes(29), 1, last, 1, 1, 4, 9, 8, 7),
        report(0x28, 6, *bytes(29), last, 1, 1, 4, 9, 8, 7), report(0x28, 6, *bytes(31), last, 1, 1, 4, 9, 8, 7), report(), report(0xFF), report(0x60), report(0x34), report(0x32),
        *[one for way, r in (a, b, *END) for one in ((way, r[:-1]), (way, r + b"\0"), (way, r[1:]), (way, b"\0" + r), (way, b"\0" + r[1:]), (way, r[:8]), ("o", r), ("o", b"\0" + r), ("a", r))],
        ("f", b""), ("f", b"\xcc"), ("f", bytes(64)), ("o", b""), ("a", b"\xcc" + bytes(63)), ("a", bytes(64))]
    globals().update(LIGHTS=count, PICTURES=pictures, NEVER=never)


choose()
