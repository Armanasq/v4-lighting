"""What the MSI monitors with the 168 byte report 72 should get, written from OpenRGB (commit a4d6ce27) MSIMonitorController: MSIMonitorControllerDetect.cpp
lines 54-99 and 163, MSIMonitorController.cpp lines 28-36, 145-188 and 190-263, RGBController_MSIMonitor72.cpp lines 44-52 (Direct) and 508-565, and not from the driver.

Direct is mode 1 with the user's palette, brightness 100 and speed 0, as nothing sets it. Colour1 is the first light, the left one, also where the lights are
mirrored; Colour2 is black. The lights stand from byte 95 on, the rest of the 24 places is black, and the last byte says "not stored"."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

# Version: how many lights. Those of the table that are one simple line, without 8 (a circle) and 42 (a C)
LEFT_TO_RIGHT = {34: 9, 10: 9, 12: 9, 14: 14, 20: 12, 21: 18, 22: 24, 24: 12, 25: 24, 28: 9, 32: 7, 33: 7, 36: 9, 37: 22, 38: 20, 40: 12, 43: 21, 44: 9, 46: 9}
RIGHT_TO_LEFT = {5: 12, 17: 8, 29: 24, 30: 21, 39: 8, 41: 14}
VARIANTS = ("5", "22")
ID, RELEASE, INTERFACE = "1462:3fa4", "0100", 0
OTHERS = [("1462:3fa4", "0100", 1), ("1462:3fa4", "0100", 2), ("1462:3fa5", "0100", 0), ("1462:7c37", "0100", 0), ("1532:3fa4", "0100", 0)]


def described(way="f", size=167):
    return descriptor(1, 0, ("i", 63, 1), ("o", 63, 1), (way, size, 0x72))  # made up from page 1, usage 0


DESCRIPTOR = described()
WRONG_SIZES = [described("f", 168), described("f", 166), described("o", 167)]
ASK = ("o", pad(64, [1, 0xB0]))
OPENING = [ASK]
GAP, FPS = 5, 20  # 5 ms is the source's (MSI_MONITOR_PIPE_IDLE_MS), the frames are chosen by this project
MARK = 2  # bytes in front of the first color


def answer(version, *begin):
    """01 5A, a byte that the source does not explain (4 is made up), and the version."""
    return ["o 01b0 " + pad(64, [*(begin or (1, 0x5A, 4)), version]).hex()]


# Unknown, two blocks, advanced, a circle, a C, the older report 71, no version, no 5A, and an answer that ends before the version
STRANGERS = [(answer(version), OPENING) for version in (9, 45, 255, 11, 13, 15, 31, 47, 8, 42, 1, 2, 3, 4, 6, 7, 0)] + [
    (answer(34, 1, 0xA5, 4), OPENING), (answer(34, 1, 0, 0), OPENING), (["o 01b0 015a04"], OPENING)]


def monitor(version):
    lights = {**LEFT_TO_RIGHT, **RIGHT_TO_LEFT}[version]
    order = range(lights) if version in LEFT_TO_RIGHT else range(lights)[::-1]
    base = pad(168, [0x72, *[1, 0, 0, 0, 0, 100, 0, 0, 0, 0x80, 0] * 2])
    color = ("f", base, {**rgb_at(2, 3, [0]), **rgb_at(13, 3, [0]), **rgb_at(95, 3, order)})
    frame, part, valid = family([color], also=[ASK], whole=True)

    def changed(*places):
        r = bytearray(base)
        for at, byte in places:
            r[at] = byte
        return "f", bytes(r)

    never = [
        *spoiled(color[:2]), *spoiled(ASK), changed((167, 1)), changed((167, 255)),  # stored
        *(changed((1, mode), (12, mode)) for mode in (0, 2, 3, 5, 6, 9, 24, 25, 26, 33)), changed((1, 0)), changed((12, 0)), changed((10, 0), (21, 0)),
        changed((6, 50), (17, 50)), changed((6, 0), (17, 0)), changed((5, 1), (16, 1)), changed((7, 9), (18, 9)), changed((11, 1)), changed((22, 1)),
        changed((23, 9)), changed((94, 9)), changed((2, 9)), changed((13, 9)),  # the first array, Colour1 without its light
        *[changed((95 + lights * 3, 9)), changed((166, 9))] * (lights < 24),    # a light that it doesn't have
        *(("o", pad(64, start)) for start in ([1, 0xB1], [1, 0xB0, 1], [1], [1, 0x5A], [1, 0xBB])),
        ("f", pad(78, [0x71, 1, 0, 0, 0, 1, 100, 0, 0, 0, 0, 0, 1])), ("f", pad(168, [0x71])), ("f", pad(168, [0x82])), ("f", pad(168, [0x72]))]
    return SimpleNamespace(ID=ID, RELEASE=RELEASE, INTERFACE=INTERFACE, DESCRIPTOR=DESCRIPTOR, OPENING=OPENING, LIGHTS=lights, VERSION=version, ANSWERS=answer(version),
                           frame=frame, part=part, valid=valid, NEVER=never, CLOSING=frame(soft(lights)))  # no way back in the source: a soft white stays


def choose(variant):
    globals().update(vars(monitor(int(variant))))


choose(34)
MORE = [monitor(version) for version in (*LEFT_TO_RIGHT, *RIGHT_TO_LEFT)]
