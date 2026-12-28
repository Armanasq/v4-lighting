"""What a Roccat Sense Aimo mousepad should get, written from two sources and not from the driver:
OpenRGB (commit a4d6ce27) RoccatSenseAimoController.cpp GetMode, SetMode and SendDirect, its header, RGBController_RoccatSenseAimo.cpp (Direct), RoccatControllerDetect.cpp;
eruption (commit 00edb6b9) hwdevices/roccat_aimo_pad.rs: the same report with the colors, and the settings have the same form there.

Feature reports. 02 are the settings, 19 bytes: the profile, then for each of the two lights effect, speed, brightness, 00, red, green, blue, FF, and a last byte
"for the swarm theme". They can be read. The effect 0B shows what 03 brings: red, green, blue, FF for each light.
Chosen by this project: the last byte stays as it was, where OpenRGB writes 00, and at the end the settings go back as they were."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, spoiled

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "1e7d:343a", "0100", 0, 2, 0
OTHERS = [*(("1e7d:343a", "0100", i) for i in (1, 2, 5)), ("1e7d:343c", "0100", 0), ("1e7d:3a34", "0100", 0), ("1532:343a", "0100", 0)]
SIZES = ("f", 4, 1), ("f", 18, 2), ("f", 8, 3)  # as long as the source sends them


def described(*sizes, page=0xFF01):
    return descriptor(page, 1, *sizes)  # made up


DESCRIPTOR = described(*SIZES)
WRONG_SIZES = [described(SIZES[0], SIZES[1]), described(SIZES[0], ("f", 17, 2), SIZES[2]), described(SIZES[0], SIZES[1], ("f", 7, 3)), described(("o", 18, 2), ("o", 8, 3)), described(*SIZES, page=0xFF00)]
GAP, FPS, MARK = 2, 20, 1  # chosen by this project
KEEPS = "unknown"  # the settings are stored, once at each start; the source marks the live colors as not saved, and nobody has shown it
BEFORE = bytes.fromhex("02 00 0907fa00ff0000ff 0907fa00e68c00ff 80")  # what eruption sets at its start
ASK = ("a", bytes([2]) + bytes(18))
OPENING = [ASK]


def says(settings):
    return [f"a 02 {settings.hex()}"]


def live(rgb):
    return "f", bytes([3, *rgb[:3], 255, *rgb[3:6], 255])


def take(rgb, before=BEFORE):
    return "f", bytes([2, before[1], 0x0B, 0, 0, 0, *rgb[:3], 255, 0x0B, 0, 0, 0, *rgb[3:6], 255, before[18]])


def frame(rgb):
    return [take(rgb), live(rgb)]


def part(_, rgb):
    return [live(rgb)]


def valid(way, r):
    r = bytes(r)
    return (way, r) in (ASK, ("f", BEFORE)) or way == "f" and (len(r) == 9 and (way, r) == live(r[1:4] + r[5:8]) or len(r) == 19 and (way, r) == take(r[6:9] + r[14:17]))


ANSWERS, CLOSING = says(BEFORE), [("f", BEFORE)]
OTHER = bytes.fromhex("02 03 0109ff0001020300 0402400011223344 00")
CRASHED = says(take(bytes(range(1, 7)))[1])
OTHERWISE = {"answers": says(OTHER), "frame": lambda rgb: [take(rgb, OTHER), live(rgb)], "closing": [("f", OTHER)]}
CASES = [{"name": f"effect {effect}", "answers": says(one), "outputs": [], "lights": 2, "opening": OPENING, "frame": lambda rgb, one=one: [take(rgb, one), live(rgb)], "closing": [("f", one)]}
         for effect in (1, 3, 4, 9, 0x0A, 0x0B) for one in [bytes([2, 1, effect, 9, 8, 0, 1, 2, 3, 255, effect, 7, 6, 0, 4, 5, 6, 255, 1])]]
STRANGERS = [(answer, OPENING) for answer in ([], says(b"\3" + BEFORE[1:]), says(BEFORE[:18]), says(BEFORE[:2] + b"\0" + BEFORE[3:]), says(BEFORE[:10] + b"\x0c" + BEFORE[11:]), says(bytes(19)))]
MORE = [SimpleNamespace(ID="1e7d:343b", RELEASE=RELEASE, INTERFACE=0, LIGHTS=2, DESCRIPTOR=DESCRIPTOR, ANSWERS=ANSWERS, OPENING=OPENING, CLOSING=CLOSING, frame=frame)]
GOOD = take(bytes(range(1, 7)))[1]
NEVER = [*spoiled(take(bytes(6))), *spoiled(live(bytes(6))), *(("f", GOOD[:at] + bytes([GOOD[at] ^ 1]) + GOOD[at + 1:]) for at in (0, 1, 2, 3, 4, 5, 9, 10, 11, 12, 13, 17, 18)), ("f", OTHER),
         ("f", bytes([3, 1, 2, 3, 254, 1, 2, 3, 255])), ("f", bytes([3, 1, 2, 3, 255, 1, 2, 3, 0])), ("f", bytes([4, 0, 0, 255])), ("f", bytes([1, 255, 0, 0, 0])), ("f", b"\6" + bytes(95)),
         ("a", b"\1" + bytes(4)), ("a", b"\3" + bytes(8)), ("a", b"\2" + bytes(17))]
