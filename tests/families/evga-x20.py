"""What an EVGA X20 mouse should get, by cable or through its receiver, written from OpenRGB (commit a4d6ce27) EVGAMouseController.cpp SetMode, SetLed,
SetLedAndActivate, RefreshDeviceState, ReadPacketOrWait, IsAsleepPacket and IsResponseNotReadyPacket, its header, EVGAMouseControllerDetect.cpp, RGBController_EVGAMouse.cpp
DeviceUpdateMode (Static), and not from the driver.

Feature reports of 65 bytes with the number 0; 2 stands for the receiver and 0 for the cable at byte 3. To each the mouse says something: A0 at byte 1 is
"not ready", A4 "asleep". 80 at byte 6 asks for one of three lights, whose effect, brightness, speed, count of colors and colors are the answer. 81 sets its effect
(and there the source has 0 at byte 3 for the receiver too), 00 effect, brightness, speed and colors.
tests/original_check.py compares frame() with what that code sends when it is compiled.
Chosen by this project: an answer has to have 1D 02 80 02 at bytes 4 to 7, as both that the source names; when it is given back; the byte that says
when an effect begins (13) goes back as it was, which the source does not use."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, spoiled

RELEASE, INTERFACE, LIGHTS, VERSION = "0100", 2, 3, 0
GAP, FPS, MARK = 10, 5, 9  # the source's 10 ms, which it leaves only through the receiver
KEEPS = ONCE = True  # the source marks this mode with "automatic save", and it has a battery


def described(way="f", size=64, page=0xFFFF):
    return descriptor(page, 0, (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o"), described(size=63), described(size=39), described(page=0xFF00)]
STEADY, BREATHING, RAINBOW, PULSE, TRIGGER = 1, 2, 3, 4, 6
BEFORE = [(STEADY, 80, 50, 0, b"\1\2\3"), (BREATHING, 100, 30, 0, b"\4\5\6\7\x08\x09"), (TRIGGER, 60, 0, 2, bytes(range(10, 31)))]  # effect, brightness, speed, when, colors


def report(*start):
    return "f", bytes(start).ljust(65, b"\0")


def setting(light, effect, bright, speed, when, colors, first=0):
    return report(0, first, 0, AIR, 0x1D, 2, 0, 2, light, effect, bright, speed, 0, when, len(colors) // 3, *colors)


def mode(light, effect):
    return report(0, 0, 0, 0, 0x1D, 2, 0x81, 1, light, effect)


HEARD = ("a", bytes(65))


def question(light):
    return report(0, 0, 0, AIR, 0x1D, 2, 0x80, 2, light)


def says(settings, status=0):
    """The answers to the three questions; after everything else it is ready at once."""
    lines = []
    for light, (effect, bright, speed, when, colors) in enumerate(settings):
        answer = bytes([0, status, 0, AIR, 0x1D, 2, 0x80, 2, light, effect, bright, speed, 0, when, len(colors) // 3, *colors]).ljust(65, b"\0")
        lines.append(f"f {question(light)[1][:9].hex()} {answer.hex()}")
    return [*lines, f"f 00 {bytes(65).hex()}"]


def read_after(reports):
    return [one for each in reports for one in (each, HEARD)]


def whole(rgb):
    return read_after([*(mode(light, STEADY) for light in range(3)), *(setting(light, STEADY, 100, 0, 0, rgb[light * 3:][:3]) for light in range(3))])


frame = whole


def part(light, rgb):
    return read_after([setting(light, STEADY, 100, 0, 0, rgb[light * 3:][:3])])


def closing(settings):
    """Each light's effect, then all that belongs to it. "Activating some modes requires two identical packets": breathing."""
    return read_after([*(mode(light, one[0]) for light, one in enumerate(settings)),
                       *(setting(light, *one, first) for light, one in enumerate(settings) for first in ((0, 0xA1) if one[0] == BREATHING else (0,)))])


def valid(way, r):
    r = bytes(r)
    if way == "a":
        return r == HEARD[1]
    if way != "f" or len(r) != 65:
        return False
    if r[6] == 0x80:
        return r[8] < 3 and (way, r) == question(r[8])
    if r[6] == 0x81:
        return r[8] < 3 and r[9] in (1, 2, 3, 4, 6) and (way, r) == mode(*r[8:10])
    return (r[8] < 3 and r[9] in (1, 2, 3, 4, 6) and r[10] <= 100 and r[11] <= 100 and r[13] <= 2 and 1 <= r[14] <= 7 and r[1] in (0, 0xA1) and
            (way, r) == setting(*r[8:12], r[13], r[15:15 + 3 * r[14]], r[1]))


def choose(variant=""):
    global ID, AIR, ANSWERS, OPENING, CLOSING, OTHERS, NEVER, STRANGERS, CRASHED, OTHERWISE, CASES
    ID, AIR = ("3842:2402", 2) if variant else ("3842:2420", 0)
    ANSWERS, OPENING, CLOSING = says(BEFORE), read_after([question(light) for light in range(3)]), closing(BEFORE)
    OTHERS = [*((ID, RELEASE, i) for i in (0, 1, 3)), ("3842:2422", RELEASE, 2), ("3842:2403", RELEASE, 2), ("1532:" + ID[5:], RELEASE, 2)]
    ours = [(STEADY, 100, 0, 0, bytes(range(light, light + 3))) for light in (1, 4, 7)]
    CRASHED = says(ours)
    after = [(RAINBOW, 100, 10, 0, bytes(range(21)))] * 3
    OTHERWISE = {"answers": says(after), "frame": frame, "closing": closing(after)}
    CASES = [{"name": f"effect {effect}", "answers": says([(effect, 5, 6, 1, b"\1\2\3" * count)] * 3), "outputs": [], "lights": 3, "opening": OPENING, "frame": frame,
              "closing": closing([(effect, 5, 6, 1, b"\1\2\3" * count)] * 3)} for effect, count in ((1, 1), (2, 2), (3, 7), (4, 7), (6, 1))]
    bad = [says(BEFORE, 0xA4), *(says([(effect, 1, 1, 0, b"\1\2\3")] * 3) for effect in (0, 5, 7, 255)), says([(1, 101, 1, 0, b"\1\2\3")] * 3), says([(1, 1, 101, 0, b"\1\2\3")] * 3),
           says([(1, 1, 1, 0, b"")] * 3), says([(1, 1, 1, 0, bytes(24))] * 3), [line.replace("1d02800200", "1d02810200", 2).replace("1d02810200", "1d02800200", 1) for line in ANSWERS]]
    STRANGERS = [(answers, OPENING[:2]) for answers in bad]
    good = [question(0), mode(1, 1), setting(2, 1, 100, 0, 0, b"\1\2\3")]
    NEVER = [*(wrong for one in good for wrong in spoiled(one) if wrong != HEARD), *(mode(light, 1) for light in range(3, 256)), *(mode(0, effect) for effect in range(256) if effect not in (1, 2, 3, 4, 6)),
             *(report(*good[2][1][:at], value, *good[2][1][at + 1:]) for at in (*range(8), 12, 18, 30, 64) for value in (0x5A, 0x7F)), *(question(light) for light in range(3, 256)),
             *(setting(0, 1, 100, 0, 0, bytes(3 * count)) for count in (0, 8, 9)), setting(0, 1, 101, 0, 0, b"\1\2\3"), setting(0, 1, 1, 101, 0, b"\1\2\3"), setting(0, 1, 1, 1, 3, b"\1\2\3"),
             report(*[0] * 3, 2 - AIR, *good[2][1][4:]), report(*mode(0, 1)[1][:3], 2, *mode(0, 1)[1][4:]), report(), ("a", bytes(64)), ("a", b"\1" + bytes(64))]


VARIANTS = ("air",)
choose()
