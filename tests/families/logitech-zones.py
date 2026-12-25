"""What a Logitech G733 headset, and in MORE a G213 keyboard, should get, written from Logitech's documents and three programs and not from the driver.

Logitech x8070 v7: tables 2 and 4 (questions), 6 and 7 (setZoneEffect: fixed color is effect ID 1, param4 = 2 is no ramp,
persistence 0 is RAM only), 14 (setSwControl: owner, sync events). The number of the feature and its version: Solaar's dump
of a 0AFE. libratbag hidpp20.c: this headset answers getInfo with error 5 and has 2 zones. The form of an error: Solaar base.py.
Logitech's draft of HID++ 2.0: every feature is looked up at the root (0), which tells its number and type, and then at the
feature set (1), which must tell the same. A type with 40 (hidden) or 20 (internal) is none of ours. iroot.rst: the root tells the version too.

G213 (046d:c336). Solaar docs/devices/G213 Prodigy Gaming Keyboard C366.txt: 8070 is number 0C, version 5. OpenRGB a4d6ce27 LogitechControllerDetect.cpp 1530: interface 1,
page FF43 usage 0602; LogitechG213Controller.cpp 59-83: 11 FF 0C 3A, zone, 1, R G B, 2. Its five lights are zones 1 to 5 and NOT 0 to 4: RGBController_LogitechG213.cpp
led_values 23-30, and lines 166-170: "Hardware region 0 is the whole keyboard". g810-led Keyboard.cpp 691 and 829-836 and help.cpp 118 have 1 to 5 too, and
OpenRGB sends the effects of the whole keyboard to zone 0 (LogitechG213Controller.h 21, .cpp 97). So a color for zone 0 would paint over the other four.
x8070 counts zones from 0, so with a zone 5 getInfo must say at least 6. MADE UP, no source has recorded these answers: that it says 6, the places of the zones (x8070
table 3: 1 is primary, 6 to 10 are primary_1 to _5) and the number of effects.
By hand, first light 11 22 33: 11 FF 0C 85 01 (take), then 11 FF 0C 35 01 01 11 22 33 02 and ten zeros, then zones 2 to 5: 11 FF 0C 35 02 01 00 00 00 02 ...
"""
from types import SimpleNamespace

ID, RELEASE, INTERFACE, LIGHTS = "046d:0afe", "0100", 3, 2
OTHERS = [("046d:0afe", "0100", 0), ("046d:0afe", "0100", 2), ("046d:0ac4", "0100", 3), ("046d:0a87", "0100", 3), ("1532:0afe", "0100", 3)]
KEYS = bytes.fromhex("05010906a101050719e029e71500250175019508810295067508150025650507190029658100c0")  # a boot keyboard, made up
# Made up from what this project knows of a real G213 (not checked again here): media keys, input only, and page FF43 usage 0602 with the long reports.
G213 = bytes.fromhex("050c0901a101850375109502150126ff0219012aff028100c0" "0643ff0a0206a101851175089513150026ff000902810009029100c0")
OTHERS += [("046d:c336", "0100", 1, {"descriptor": G213 + KEYS}), ("046d:c336", "0100", 1, {"descriptor": KEYS + G213}), ("046d:c336", "0100", 0, {"descriptor": G213}),
           ("046d:c337", "0100", 1, {"descriptor": G213})]
# 0ac4: G535, no lights. 0a87: G935, version 0 of feature 8070.
# Made up as Logitech's "HID++ 2.0 Collection Usages" describes it: page FF43, usage 0202, long reports only.
DESCRIPTOR = bytes.fromhex("0643ff0a0202a101851175089513150026ff000902810009029100c0")
FIXED = [1, 1]  # the effect number of "fixed color" in each zone: made up, OpenRGB uses 1 for the similar G933
GAP, FPS, MARK, VERSION = 1, 20, 5, 0


def say(feature, function, *data):
    """A long report to the headset itself, software id 5."""
    return "o", bytes([0x11, 0xFF, feature, function << 4 | 5, *data]).ljust(20, b"\0")


def answer(question, *data):
    """The same first four bytes, then the data."""
    return f"o {question[1].hex()} {(question[1][:4] + bytes(data)).ljust(20, bytes(1)).hex()}"


def feature(id, number, version=0, kind=0):
    """The two questions for a feature, and the two answers: number, type, version; and id, type."""
    first, second = say(0, 0, *id.to_bytes(2, "big")), say(1, 1, number)
    return [first, second], [answer(first, number, kind, version), answer(second, *id.to_bytes(2, "big"), kind)]


(SET, SAYS), (ROOT, TELLS) = feature(1, 1), feature(0x8070, 4, 3)
INFO = say(4, 0)
ZONES = [say(4, 1, zone) for zone in range(2)]
EFFECTS = [[say(4, 2, zone, effect) for effect in range(FIXED[zone] + 1)] for zone in range(2)]
TAKE, GIVE = say(4, 8, 1, 0), say(4, 8, 0, 0)
OPENING = [*SET, *ROOT, INFO, ZONES[0], *EFFECTS[0], ZONES[1], *EFFECTS[1]]
CLOSING = [GIVE]
# Feature 8070 is number 4, version 3. getInfo is refused. Zones: logo and primary, 4 effects each; first "disabled", then "fixed color".
ANSWERS = [*SAYS, *TELLS, f"o {INFO[1].hex()} {bytes([0x11, 0xFF, 0xFF, 4, 5, 5]).ljust(20, bytes(1)).hex()}",
           answer(ZONES[0], 0, 0, 2, 4, 1), answer(ZONES[1], 1, 0, 1, 4, 1),
           *(answer(EFFECTS[zone][effect], zone, effect, 0, effect) for zone in range(2) for effect in range(2)),
           answer(TAKE), answer(GIVE), "o 11ff0435 11ff0435" + "00" * 16]
# Answers that make it another device: the feature set isn't number 1, or names another feature or type, 8070 is hidden, or its version
# is 0 or 1, which can't say "not stored" (change log of x8070), though it can hand over the lights. With these nothing of 8070 is asked.
STRANGERS = [([answer(SET[0], 2), *ANSWERS], OPENING[:1]), ([answer(SET[1], 0, 3), *ANSWERS], OPENING[:2]), ([answer(ROOT[0]), *ANSWERS], OPENING[:3]),
             ([answer(ROOT[1], 0x80, 0x71), *ANSWERS], OPENING[:4]), ([answer(ROOT[1], 0x80, 0x70, 0x40), *ANSWERS], OPENING[:4]),
             *(([*feature(0x8070, 4, version, kind)[1], *ANSWERS], OPENING[:4]) for version, kind in ((3, 0x60), (3, 0x40), (3, 0x20), (0, 0), (1, 0)))]


def part(light, rgb):
    """The report when only this light changed: zone, effect, red, green, blue, no ramp, 6 unused, not stored."""
    return [say(4, 3, light, FIXED[light], *rgb[light * 3:][:3], 2)]


def frame(rgb):
    """All reports for a whole frame."""
    return [TAKE, *part(0, rgb), *part(1, rgb)]


def changed(report, at, *values):
    return [("o", report[1][:at] + bytes([value]) + report[1][at + 1:]) for value in values]


COLOR = part(1, bytes([9, 8, 7, 6, 5, 4]))[0]
NEVER = [
    *changed(COLOR, 16, 1, 2, 3, 4, 8, 255),             # stored, or for another power mode
    *changed(COLOR, 4, 2, 3, 255), *changed(COLOR, 5, 0, 2, 3, 4, 10, 255),  # zones it doesn't have, other effects
    *changed(COLOR, 9, 0, 1, 3, 255), *(r for at in (*range(10, 16), 17, 18, 19) for r in changed(COLOR, at, 1)),
    *changed(TAKE, 4, 2, 255), *changed(TAKE, 5, 1), *changed(GIVE, 5, 1), *changed(TAKE, 6, 1),
    *(say(4, function, *data) for function in (4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15) for data in ((), (0, 1, 1), (0, 2, 1))),
    say(4, 1, 2), say(4, 1, 255), say(4, 2, 0, 4), say(4, 2, 2, 0), say(4, 0, 1),
    *(say(0, 0, *feature) for feature in ((0, 3), (0, 5), (0, 0xC2), (0, 0xD0), (0x81, 0), (0x81, 1), (0x18, 2), (0x80, 0x71), (0, 0))), say(0, 1),
    *(say(1, function, 1) for function in range(16) if function != 1), say(1, 1), say(1, 1, 0, 4), say(1, 1, 4, 1), say(1, 1, 4, 0, 1),  # feature set
    *(say(feature, function, 1) for feature in (2, 3, 5, 6, 7, 8, 255) for function in (0, 1, 2, 3, 8)),  # keys, equalizer, sidetone, power
    *(r for report in (COLOR, TAKE, GIVE, *SET, *ROOT) for r in changed(report, 1, 0, 1, 2, 254)),   # another device number
    *(r for report in (COLOR, TAKE, SET[1]) for low in (0, 1, 7, 8, 10, 11, 13, 15) for r in changed(report, 3, report[1][3] & 0xF0 | low)),  # software id
    *(("o", COLOR[1][:size]) for size in (0, 1, 7, 19)), ("o", COLOR[1] + b"\0"), ("o", COLOR[1] + bytes(44)),
    *(("o", b"\x12" + COLOR[1][1:] + bytes(more)) for more in (0, 44)), *(("o", b"\x10" + r[1][1:7]) for r in (COLOR, TAKE, GIVE, INFO, SET[1])),
    *(("o", bytes([0x10, 0xFF, sub, 0xB5, 3, 0, 0])) for sub in (0x80, 0x81, 0x82, 0x83)), ("f", COLOR[1]), ("a", COLOR[1])]


def valid(way, r):
    """Whether such a report may go out to this headset: a question of the opening, one for
    a feature by its number, who owns the lights, or a zone's fixed color."""
    if (way, r) in OPENING + [TAKE, GIVE] or way == "o" and len(r) == 20 and r[:4] == b"\x11\xff\x01\x15" and r[4] and not any(r[5:]):
        return True
    return way == "o" and len(r) == 20 and r[:4] == b"\x11\xff\x04\x35" and r[4] < 2 and r[5] == FIXED[r[4]] and r[9] == 2 and not any(r[10:])


def keyboard():
    """The G213: feature 8070 is number 0C, and its lights are zones 1 to 5."""
    own, (root, tells) = 0x0C, feature(0x8070, 0x0C, 5)
    info, zones = say(own, 0), [say(own, 1, zone) for zone in range(6)]
    effects = [[say(own, 2, zone, effect) for effect in range(2)] for zone in range(6)]
    take, give = say(own, 8, 1, 0), say(own, 8, 0, 0)

    def draw(rgb):
        return [take, *(say(own, 3, zone, 1, *rgb[zone * 3 - 3:zone * 3], 2) for zone in range(1, 6))]

    assert draw(b"\x11\x22\x33" + bytes(12)) == [("o", bytes.fromhex(line).ljust(20, b"\0")) for line in (
        "11ff0c8501", "11ff0c35010111223302", "11ff0c35020100000002", "11ff0c35030100000002", "11ff0c35040100000002", "11ff0c35050100000002")]
    return SimpleNamespace(
        ID="046d:c336", RELEASE="0100", INTERFACE=1, LIGHTS=5, DESCRIPTOR=G213, frame=draw, CLOSING=[give],
        OPENING=[*SET, *root, info, *(question for zone in range(6) for question in (zones[zone], *effects[zone]))],
        ANSWERS=[*SAYS, *tells, answer(info, 6), *(answer(zones[zone], zone, 0, zone + 5 if zone else 1, 2 if zone else 5, 1) for zone in range(6)),
                 *(answer(effects[zone][effect], zone, effect, 0, effect) for zone in range(6) for effect in range(2)),
                 answer(take), answer(give), "o 11ff0c35 11ff0c35" + "00" * 16])


MORE = [keyboard()]
