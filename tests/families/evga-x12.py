"""What an EVGA X12 mouse should get, written from the sources and not from native/evga_x12.c.

 OpenRGB a4d6ce27  EVGAUSBController/EVGAX12Controller/EVGAX12Controller.cpp: GetReport lines 220 to 255 (a question is sent and then read),
                   SetModeReport 110 to 126, SetStaticReport 159 to 218. EVGAX12Controller.h: the four slots. EVGAX12ControllerDetect.cpp: 3842:2422,
                   interface 1, page 8 usage 4B. RGBController_EVGAX12.cpp: "Lighting changes are volatile", names of the lights.
 OpenRGB #5776     the same, tried on a real mouse: a set report starts from zeros, since bytes left from an answer make the mouse drop it silently.

Slots: 0 both sides, 1 the right side (can be written, has no light of its own), 2 wheel, 3 logo.
Chosen by this project and in no source: giving back what was read, and reading only that back, not the colors of frames, GAP, FPS. RELEASE is unknown.
"""
ID, RELEASE, INTERFACE, LIGHTS = "3842:2422", "", 1, 3
SLOTS = (0, 2, 3)  # side, wheel, logo
OTHERS = [(ID, RELEASE, 0), (ID, RELEASE, 2), ("3842:2420", RELEASE, 1), ("3842:2423", RELEASE, 1), ("1532:2422", RELEASE, 1)]
# Made up, apart from page 8, usage 4B, report 7 and its 40 bytes. #5776 says that interface 1 has four collections, but not which others.
DESCRIPTOR = bytes.fromhex("0508094ba1018507150026ff0075089527094bb102c0")
VERSION, GAP, FPS = 0, 10, 20


def report(*start):
    return "f", bytes([7, 0xEA, *start]).ljust(40, b"\0")


# Made up in the form that GetLightingState reads: the slots from byte 4 on. The rest at the end is there to be left out of what is sent.
MODES = bytes([1, 1, 0, 1])
COLORS = bytes([200, 1, 2, 3, 77, 4, 5, 6, 90, 7, 8, 9, 255, 10, 11, 12])
ANSWERS = [f"f 07ea0101 {(bytes([7, 0xEA, 1, 1]) + MODES + bytes(24) + bytes([0x5A] * 8)).hex()}",
           f"f 07ea0102 {(bytes([7, 0xEA, 1, 2]) + COLORS + bytes([1, 1, 1, 1]) + bytes(8) + bytes([0xA5] * 8)).hex()}"]
ASK = ("a", bytes([7]) + bytes(39))
OPENING = [report(1, 1), ASK, report(1, 2), ASK]


def static(slots):
    """Brightness, red, green, blue for each slot, and 1 for each: "start with profile"."""
    return report(2, 2, *slots, 1, 1, 1, 1)


def closing(colors, modes, flags):
    """The mouse drops reports without a word, so each is read back, as SetStaticReport does it. Here it took both at once."""
    return [report(2, 2, *colors, *flags), report(1, 2), ASK, report(2, 1, *modes), report(1, 1), ASK]


CLOSING = closing(COLORS, MODES, [1] * 4)


def part(light, rgb):
    """The reports when only this light changed: all colors. Slot 1 stays 0, as in OpenRGB."""
    slots = bytearray(16)
    for i, slot in enumerate(SLOTS):
        slots[slot * 4:slot * 4 + 4] = bytes([255]) + rgb[i * 3:][:3]
    return [static(slots)]


def frame(rgb):
    """All reports for the first frame: the colors, then the mode that shows them (1, static)."""
    return part(0, rgb) + [report(2, 1, 1, 0, 1, 1)]


def answers(modes, colors, flags=(1, 1, 1, 1)):
    return [f"f 07ea0101 {(bytes([7, 0xEA, 1, 1]) + bytes(modes)).ljust(40, bytes(1)).hex()}",
            f"f 07ea0102 {(bytes([7, 0xEA, 1, 2]) + bytes(colors) + bytes(flags)).ljust(40, bytes(1)).hex()}"]


# After a crash it shows the last frame. As soon as the first report of the closing has arrived it says what was there before.
DROPS = [(4, CLOSING[:3] + CLOSING), (7, CLOSING[:3] * 2 + CLOSING), (99, CLOSING[:3] * 3 + CLOSING[3:] * 3)]  # it takes the second, the third, none
OTHERWISE = {"answers": answers((0, 0, 0, 1), [5] * 16), "frame": frame, "closing": closing([5] * 16, (0, 0, 0, 1), [1] * 4)}
CRASHED, BACK = answers((1, 0, 1, 1), part(0, bytes(range(1, 10)))[0][1][4:20]), 1
FLAGS = (0, 1, 0, 1)
CASES = [{"name": "a mouse that doesn't start with the profile everywhere", "answers": answers((0, 1, 1, 0), COLORS, FLAGS), "outputs": [], "lights": 3,
          "opening": OPENING, "frame": frame, "closing": closing(COLORS, (0, 1, 1, 0), FLAGS)}]
GOOD = part(0, bytes(range(1, 10)))[0][1]
NEVER = [
    *[report(2, command, 1, 1, 1, 1) for command in (0, *range(3, 256))], *[report(1, command) for command in (0, *range(3, 256))],  # not known
    *[report(way, command) for way in (0, 3, 4, 0xFF) for command in (1, 2)], report(), report(1, 1, 1), report(1, 2, 1), report(1, 1, *bytes(35), 1),
    report(2, 1, 2, 0, 2, 2), report(2, 1, 1, 0, 1, 255), report(2, 1, 1, 2, 1, 1), report(2, 1, 1, 0, 1, 1, 1), report(2, 1, 1, 0, 1, 1, *bytes(31), 1),  # modes
    report(2, 2), report(2, 2, *COLORS), report(2, 2, *COLORS, 1, 1, 1, 0), report(2, 2, *COLORS, 0, 1, 1, 1), report(2, 2, *COLORS, 2, 1, 1, 1),
    report(2, 2, *COLORS, 1, 1, 1, 1, 1), report(2, 2, *COLORS, 1, 1, 1, 1, *bytes(15), 1), report(2, 2, *COLORS, 1, 1, 1, 1, *bytes(8), *[0xA5] * 8),
    report(2, 2, *COLORS[:4], 255, 1, 1, 1, *COLORS[8:], 1, 1, 1, 1),  # a color for the slot without a light
    ("f", GOOD[:39]), ("f", GOOD + b"\0"), ("f", GOOD[1:]), ("f", b"\0" + GOOD), ("f", b"\0" + GOOD[1:]), ("f", b"\6" + GOOD[1:]), ("f", b"\7\xeb" + GOOD[2:]), ("f", bytes(40)),
    ("f", b""), ("f", b"\7"), ("o", GOOD), ("o", OPENING[0][1]), ("o", ASK[1]), ("a", ASK[1][:39]), ("a", ASK[1] + b"\0"), ("a", bytes(40)), ("a", b"\6" + bytes(39)), ("a", b"\7")]


def valid(way, r):
    """Whether the sources know such a report for this mouse, apart from the lists above. Slot 1 is only 0 or what was read."""
    if way == "a":
        return r == ASK[1]
    if way != "f" or len(r) != 40 or r[:2] != b"\x07\xea":
        return False
    if r[2] == 1:
        return r[3] in (1, 2) and not any(r[4:])
    if r[2] != 2:
        return False
    if r[3] == 1:
        return all(mode in (0, 1) for mode in r[4:8]) and r[5] in (0, MODES[1]) and not any(r[8:])
    return r[3] == 2 and r[8:12] in (bytes(4), COLORS[4:8]) and r[20:24] == bytes([1] * 4) and not any(r[24:])
