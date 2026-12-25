"""What the light controller AW-ELC of Alienware and Dell G computers should get, written from the sources and not from the driver:

 decides        OpenRGB AlienwareController.cpp and .h (UpdateMode in the mode Color, SendHIDReport, the tables of platforms)
 compared with  awelc-ctl: docs/protocol.md, protocol.py, constants.py and device.py, measured on a Dell G5 5590 with firmware 1.1.7.
                From _build_zone_map() there: lights of one color go into one selection
                alienfx-leds: protocol.py and devices.py, an Alienware m15 R7. AlienRGB_SDK.cpp and alienrgb-controls.h, its "V4"

Chosen by this project and in no source: the last frame, no more than 25 lights on a platform that OpenRGB does not know, FPS, RELEASE.
"""
FOUR = [0, 1, 2, 3]

# PLATFORM and SAID are what the device answers, IDS its zones. OpenRGB's zone_quirks_table and zone_ids_table go before SAID.
# Only 0601 with 4 zones was published. The wrong numbers in SAID are made up.
FORMS = {
    "": dict(PLATFORM=0x0601, SAID=4, IDS=FOUR),  # Dell G5 5590, which OpenRGB does not know
    "0551": dict(ID="187c:0551", PLATFORM=0x0601, SAID=4, IDS=FOUR),
    "0104": dict(PLATFORM=0x0104, SAID=13, IDS=[0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12]),  # Alienware 15 R4: there is no 3
    "0a01": dict(PLATFORM=0x0A01, SAID=4, IDS=[*range(16)]),  # Dell G7 15 7500, only in the table of numbers
    "0c01": dict(PLATFORM=0x0C01, SAID=32, IDS=FOUR),  # Dell G5 SE 5505
    "0e03": dict(PLATFORM=0x0E03, SAID=0, IDS=FOUR),  # Dell G15 5511
    "0e07": dict(PLATFORM=0x0E07, SAID=20, IDS=[16, 17, 18, 19]),  # Dell G15 5520
    "0e0a": dict(PLATFORM=0x0E0A, SAID=20, IDS=[16, 17, 18, 19]),  # Dell G15 5530
}
VARIANTS = tuple(FORMS)[1:]
BRIEF = tuple(form for form in VARIANTS if form != "0e07")  # one that differs in all is enough for the slow checks
RELEASE, INTERFACE, VERSION = "0200", 0, 0x0101  # firmware 1.1.7
GAP, FPS = 0, 1  # what must follow a report is in after()
RARE = True  # controllers of this kind have locked up, see the family's sources. Nobody knows the cause
MARK = 5  # 21 00 01 begins an animation and 21 00 03 plays it: they differ in the fifth byte

# The real one has 25 bytes: page FF00, usage 1, 33 bytes in and 33 bytes out, no report number. Published are only the first 7,
# 0600ff0901a101. The other 18 are made up to say the same.
DESCRIPTOR = bytes.fromhex("0600ff0901a101 150026ff00750895210901810209019102c0")


def choose(variant=""):
    """Switch this file to one of the forms."""
    globals().update({"ID": "187c:0550"}, **FORMS[variant])
    globals().update(LIGHTS=len(IDS), ANSWERS=[config(PLATFORM, SAID), FIRMWARE, *DONE], CLOSING=frame(bytes([32]) * (len(IDS) * 3)), NEVER=never(),
                     # played: byte 5 is not 0 if it failed, and all is 0 if it has crashed
                     REFUSED=[([wrong("0003210003", reply), config(PLATFORM, SAID), FIRMWARE, *DONE], 5 + 4 * len(IDS) - 1) for reply in ("00 03 21 00 03 01", "00")],
                     OTHERS=[(ID, RELEASE, 1), (ID, RELEASE, 2)] + [(number, RELEASE, INTERFACE) for number in (
                         "187c:100e", "187c:1013", "187c:1020", "187c:0530", "187c:0552", "1532" + ID[4:], "0d62" + ID[4:])])


def report(*data):
    return "f", bytes([0, 3, *data]).ljust(34, b"\0")


ASK = "a", bytes(34)


def control(what, slot=0xFFFF, command=0x21, *more):
    """UserAnimation(): what and slot are two bytes each, high byte first."""
    return report(command, what >> 8, what & 255, slot >> 8, slot & 255, *more)


def select(ids, loop=1, count=None):
    """SelectZones()"""
    count = len(ids) if count is None else count
    return report(0x23, loop, count >> 8, count & 255, *ids)


def action(rgb, mode=0, duration=2000, tempo=250):
    """ModeAction(): red, green, blue."""
    return report(0x24, mode, duration >> 8, duration & 255, tempo >> 8, tempo & 255, *rgb)


def answer(to, *data):
    """The device says the number of the command again and then its data."""
    return f"f 0003{to.hex()} {(bytes([0, 3]) + to + bytes(data)).ljust(34, bytes(1)).hex()}"


def config(platform, zones):
    return answer(b"\x20\2", platform >> 8, platform & 255, zones)


FIRMWARE = answer(b"\x20\0", 1, 1, 7)
DONE = [answer(b"\x21"), answer(b"\x23"), answer(b"\x24")]  # zeros after the command: made up. An answer equal to the report is an error for OpenRGB
OPENING = [report(0x20, 2), ASK, report(0x20, 0), ASK]


def wrong(starts, reply):
    return f"f {starts} {bytes.fromhex(reply).ljust(34, bytes(1)).hex()}"


# After a bad first answer the firmware is not asked for either.
STRANGERS = [([first, FIRMWARE, *DONE], OPENING[:2]) for first in (
    config(0x0601, 0), config(0x0601, 26), config(0x0601, 255), config(0x0E08, 100),
    wrong("00032002", "00 03 20 02 ff ff ff" + "ff" * 27),  # how firmware 1.1.7 answers a question that it does not know
    wrong("00032002", "00 03 20 00 01 01 07"), wrong("00032002", "00 03 20 03 00 02 00 61"), wrong("00032002", "00 03 21 02 06 01 04"),
    wrong("00032002", "00 00 20 02 06 01 04"), wrong("00032002", "00"))] + [
    ([config(0x0601, 4), second, *DONE], OPENING) for second in (
        wrong("00032000", "00 03 20 02 06 01 04"), wrong("00032000", "00 03 21 00 01 01 07"), wrong("00032000", "00"))]


def frame(rgb):
    """All reports for a whole frame: begin an animation in the slot that is not stored, for each color its lights and the color, play. Its answer
    is read too: UserAnimation() lines 381 to 407."""
    groups = {}
    for i, zone in enumerate(IDS):
        groups.setdefault(rgb[i * 3:][:3], []).append(zone)
    sent = [control(1), ASK]
    for color, ids in groups.items():
        sent += [select(ids), ASK, action(color), ASK]
    return sent + [control(3), ASK]


def part(light, rgb):
    """The reports when only this light changed: all of them."""
    return frame(rgb)


def after(way, r):
    """How many ms must pass after this report. SendHIDReport() means a second for "finish and play" and 60 for all others.
    It compares the high byte of the subcommand, so what it really waits is always 60: here the longer one counts, as its comment wants it."""
    return 0 if way == "a" else 1000 if r[2:5] == b"\x21\0\3" else 60


def never():
    """What must not go out."""
    power, good = range(0x5B, 0x61), action((9, 8, 7))[1]
    ids, outside = IDS, [zone for zone in (*range(32), 100, 255) if zone not in IDS]
    beyond = outside[-1]
    return [
        # animations: save, remove, play a stored one, set default, set startup, and numbers that nobody knows
        *(control(what, slot) for what in (2, 4, 5, 6, 7) for slot in (0xFFFF, 0x61, 8, 0xFF, 0, *power)), control(0), control(8), control(0xFFFF),
        *(control(what, slot) for what in (1, 3) for slot in (0x61, 8, 0xFF, 0xFF00, 0xFFFE, 0, 1, *power)),
        *(control(what, 0xFFFF, 0x21, *more) for what in (1, 3) for more in ((7, 0xD0), (0, 1), (0, 0, 1), (*bytes(24), 1))),
        report(0x21, 1, 0, 0xFF, 0xFF), report(0x21, 3, 0, 0xFF, 0xFF), report(0x21, 1, 0xFF, 0xFF), report(0x21, 3, 0xFF, 0xFF), report(0x21),
        # animations of the power states, which are stored
        *(control(what, slot, 0x22) for what in range(1, 8) for slot in (*power, 0x61, 0xFFFF)), report(0x22),
        # events, dimming, set color, reset, flash
        report(0x25), report(0x25, 0, 1), report(0x25, 1, 0, 1), *(report(0x26, dim, 0, len(ids), *ids) for dim in (0, 1, 50, 100)), report(0x26),
        report(0x27, 9, 8, 7, 0, len(ids), *ids), report(0x27, 0, 0, 0, 0, 1, ids[0]), report(0x27), report(0x28), report(0x28, 1), report(0x28, 0xFF),
        report(0xFF), report(0xFF, 1), report(0xFF, 0xFF, 0xFF), report(), report(1), report(0x1F), report(0x29),
        # other questions: status, animations, series, and the two known ones with something behind
        *(report(0x20, what) for what in (1, 3, 4, 5, 6, 7, 8, 0xFF)), report(0x20, 4, 0, 0x61), report(0x20, 5, 0, 0x61), report(0x20, 0, 1),
        report(0x20, 2, 1), report(0x20, 2, *bytes(29), 1),
        # selections: zones that don't exist, none, more or fewer than given, one twice, once instead of a loop, two bytes swapped, leftovers
        *(select([zone]) for zone in outside), select([*ids, beyond]), select([ids[0], beyond]), select([]), select([], count=1 if 0 not in ids else 2),
        select(ids, count=len(ids) + 1), select(ids, count=len(ids) - 1), select(ids[:1], count=2), select([ids[0]] * 2), select([*range(26)]), select([*range(28)]),
        select(ids, count=255), select(ids, count=0x100 + len(ids)), select(ids, count=len(ids) << 8), report(0x23, 1, len(ids), *ids),
        select(ids, loop=0), select(ids, loop=2), select(ids, loop=255), select([*ids, *bytes(28 - len(ids) - 1), 1], count=len(ids)),
        # actions: pulse, morph, OpenRGB's own numbers for its effects, other durations and tempos, awelc-ctl's, swapped bytes, two and three at once
        *(action((9, 8, 7), mode) for mode in (1, 2, 3, 4, 5, 255)), *(action((9, 8, 7), 0, duration) for duration in (
            0, 1, 0xFF, 0x1AC, 0x1F3, 0x5DC, 1999, 0x7CF, 0x7DC, 0x9C4, 0xD007, 0xFFFF)),
        *(action((9, 8, 7), 0, 2000, tempo) for tempo in (0, 1, 15, 100, 249, 0xFF, 0xFA00, 0xFFFF)), action((9, 8, 7), 0, 0xFFFF, 1),
        action((9, 8, 7, 0, 7, 0xD0, 0, 0xFA, 9, 8, 7)), action((9, 8, 7, *[0, 7, 0xD0, 0, 0xFA, 9, 8, 7] * 2)), action((9, 8, 7, 1)),
        action((9, 8, 7, *bytes(22), 1)), report(0x24), report(0x24, 9, 8, 7),
        # other ways, sizes and report numbers, and what older AlienFX devices get
        *(("o", r) for r in (good, good[1:], control(1)[1], control(3)[1], select(ids)[1], OPENING[0][1], bytes(34), bytes(33), b"")),
        *(("f", r) for r in (b"", b"\0", bytes(34), good[1:], good[1:] + b"\0", good[:11], good[:33], good + b"\0", good.ljust(65, b"\0"), good.ljust(1025, b"\0"),
                             control(3)[1][:33], control(3)[1] + b"\0")),
        *(("f", bytes([number]) + good[1:]) for number in (1, 2, 3, 0x24, 0xCC, 0xFF)), ("f", b"\3" + control(3)[1][1:]),
        *((way, bytes(data).ljust(size, b"\0")) for way in "of" for size in (9, 12, 34) for data in ((2, 7, 4), (2, 5), (2, 9), (2, 3, 1, 0, 0, 1, 255))),
        *(("a", bytes(size)) for size in (0, 1, 9, 33, 35, 65)), ("a", b"\3" + bytes(33)), ("a", good)]


def valid(way, r):
    """Whether the sources know such a report for this device, apart from the lists above."""
    if way == "a":
        return r == bytes(34)
    if way != "f" or len(r) != 34 or r[0] or r[1] != 3:
        return False
    if r[2] == 0x20:
        return r[3] in (0, 2) and not any(r[4:])
    if r[2] == 0x21:
        return r[3] == 0 and r[4] in (1, 3) and r[5:7] == b"\xff\xff" and not any(r[7:])
    if r[2] == 0x23:  # each zone once and in their order: that is how both programs collect them
        count = r[5]
        ids = [*r[6:6 + count]]
        return r[3:5] == b"\1\0" and 1 <= count <= 25 and set(ids) <= set(IDS) and ids == sorted(set(ids)) and not any(r[6 + count:])
    return r[2] == 0x24 and r[3:8] == b"\0\x07\xd0\0\xfa" and not any(r[11:])


choose()
