"""What an ASUS mainboard with the Aura chip 19af should get, written from the sources and not from native/asus_aura.c.

OpenRGB a4d6ce27: AsusAuraUSBController.cpp, AsusAuraMainboardController.cpp, RGBController_AsusAuraUSB.cpp. liquidctl 292dc561: aura_led.py and
its test. Choices of this project: SetGen1's message (EC 52 53) is left out and only its loop is done, always in rising order; no header gets more
lights than the user said, than 120 or than the controller tells; at the end every effect channel gets Rainbow, also of a header without lights.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import limited

ID, RELEASE, INTERFACE = "0b05:19af", "", 2
BOARD, HEADERS, LONGEST = 1, 3, 120  # the table below at 1B, at 02, and the project's choice
OUTPUTS, TOLD, OWN = [47, 0, 100], True, BOARD  # what the user says for each header. Without it only the mainboard's own
MOST = [120, 120, 60]  # what the controller below tells as "max LEDs" of each header, made up
LENGTHS = [min(wanted, LONGEST, most) for wanted, most in zip(OUTPUTS, MOST)]  # what counts: 47, 0, 60
OTHERS = [("0b05:19af", "", 0), ("0b05:19af", "", 1), ("0b05:19af", "", 3), ("0b05:19b6", "", 2), ("1532:19af", "", 2)]
# Made up, apart from the usage FF72:A1 that OpenRGB looks for, the report number EC and 64 bytes behind it.
DESCRIPTOR = bytes.fromhex("0672ff09a1a10185ec150026ff0075089540090281020903 9102c0")
# The place of each part (0 the mainboard, then the headers) among the effect channels, None for a fixed channel that is not the mapped one.
REPORTED = {0: 0, 1: None, 2: None, 3: 1, 4: 2, 5: 3}  # as the constructor's comment has it: 0-2 fixed, 3-5 the headers
SILENT_AR32 = {0: 1, 1: 2, 2: 3, 3: 0}  # the constructor's fallback without channel information: AULA3-AR32 has the mainboard behind the headers
SILENT = {0: 0, 1: 1, 2: 2, 3: 3}  # and any other firmware before them


def report(*start):
    return "o", bytes([0xEC, *start]).ljust(65, b"\0")


def ask(channel):
    """ReadChannelInfo for one effect channel: select it, then request what it is."""
    return [report(0x31, channel), report(0xB1)]


def info(channel, kind, most):
    """The answer to ask(). The request does not name the channel, so here it already waits after the selection."""
    return f"o ec31{channel:02x} " + bytes([0xEC, 0x31, channel, kind, 0, most]).ljust(65, b"\0").hex()


def named(name):
    return "o ec82 " + (b"\xec\x02AULA3-" + name.encode()).ljust(65, b"\0").hex()


# Recorded from a ProArt Z690-Creator WiFi (liquidctl's test_aura_led.py): AULA3-AR32-0207, 3 headers, 1 LED of its own. The table
# names 2 RGB headers, more than LEDs: OpenRGB then takes the number of RGB headers as 0 and keeps the 1 LED.
RECORDED = [named("AR32-0207"), "o ecb0 " + bytes.fromhex("ec3000001e9f03010000783c00010000783c00010000783c0000000000000001040201f4").ljust(65, b"\0").hex()]
# Made up in the form that ReadChannelInfo reads, EC 31 channel type 00 max: type 1x is fixed, 2x the header x, 0 the end of the list.
ANSWERS = RECORDED + [info(c, 0x10 | c, 1) for c in range(3)] + [info(3 + i, 0x20 | i, most) for i, most in enumerate(MOST)] + [info(6, 0, 0)]
OPENING = [report(0x82), report(0xB0)] + [r for channel in range(len(REPORTED) + 1) for r in ask(channel)]
VERSION = 0x0207
# Firmware that the project refuses by its name, some of it because OpenRGB lights it only after EC 52 53 (its issues 4222 and 5910).
# Then the known one with a table that can't be: 5 headers, although channel 4 is the mainboard.
STRANGERS = [([named(name), *ANSWERS[1:]], OPENING[:1]) for name in ("AR32-0309", "6K75-0309", "AR36-0104", "AR60-0111", "6K75-0206", "XX00-0207")] + [
    ([ANSWERS[0], ANSWERS[1].replace("ec3000001e9f03", "ec3000001e9f05"), *ANSWERS[2:]], OPENING[:2])]
GAP, FPS = 1, 20  # chosen by this project
# rog.asus.com, support FAQ 1056087: 3 A for a header, and 80% of that is this project's choice. By hand for 60 lights: 2400 - 60 dark = 2340 mA for
# colors that ask 60 x 60 = 3600: 255 x 0.65 = 165.75.
MA, WHITE = (2400, None), 165


def direct(channel, rgb):
    """One channel whole: 20 lights in a report, the last one with 80 in the channel shows them. Nothing for a channel without lights."""
    count = len(rgb) // 3
    return [report(0x40, channel | 0x80 * (at + 20 >= count), at, min(20, count - at), *rgb[at * 3:][:60]) for at in range(0, count, 20)]


def parts(leds, lengths, rgb):
    """The colors of the mainboard, which is channel 4, and of each header, which count from 0."""
    begins = [leds + sum(lengths[:i]) for i in range(len(lengths))]
    return [direct(4, rgb[:leds * 3])] + [direct(i, rgb[at * 3:][:n * 3]) for i, (at, n) in enumerate(zip(begins, lengths))]


def build(effects, leds, lengths):
    """What follows from the effect channels, the mainboard's own LEDs and the effective lengths."""
    def frame(rgb):
        """All reports for the first frame: direct mode (FF) for each effect channel, then the colors, as far as each header stands them."""
        rgb = limited(rgb, [(leds + sum(lengths[:i]), n, MA[0]) for i, n in enumerate(lengths)])
        return [report(0x35, channel, 0, 0, 0xFF) for channel in sorted(effects)] + sum(parts(leds, lengths, rgb), [])

    closing = []
    for channel, own in sorted(effects.items()):  # Rainbow (5), then the color, black, with the bits of the part's places: mainboard first
        closing.append(report(0x35, channel, 0, 0, 5))
        if own is not None:
            mask = (1 << leds) - 1 if own == 0 else 1 << leds + own - 1
            closing.append(report(0x36, mask >> 8, mask & 255, 0))
    return {"frame": frame, "closing": closing, "lights": leds + sum(lengths)}


MAIN = build(REPORTED, BOARD, LENGTHS)
LIGHTS, CLOSING, frame = MAIN["lights"], MAIN["closing"], MAIN["frame"]
# The same product with other answers. Without channel information the controller tells no "max LEDs", so 120 is the only limit.
CASES = [
    {"name": "AR32 without channel information", "answers": RECORDED, "outputs": [20, 0, 33], "opening": OPENING[:4], **build(SILENT_AR32, BOARD, [20, 0, 33])},
    {"name": "6K75 without channel information", "answers": [named("6K75-0207"), RECORDED[1]], "outputs": [1, 130, 21], "opening": OPENING[:4],
     **build(SILENT, BOARD, [1, LONGEST, 21])},
    {"name": "nothing on the headers", "answers": ANSWERS, "outputs": [0, 0, 0], "opening": OPENING, **build(REPORTED, BOARD, [0, 0, 0])}]


def part(light, rgb):
    """The reports when only this light changed."""
    return parts(BOARD, LENGTHS, rgb)[next(i for i in range(HEADERS + 1) if light < BOARD + sum(LENGTHS[:i]))]


def more(channel, count):
    """One light more than the channel has: in the last report, as a further report, and with the last report left open for it."""
    last = (count - 1) // 20 * 20
    return [report(0x40, 0x80 | channel, last, count - last + 1), report(0x40, 0x80 | channel, count, 1), report(0x40, 0x80 | channel, last + 20, 1),
            report(0x40, channel, last, 20)]


NEVER = [
    report(0x3F, 0x55), report(0x52, 0x53, 0, 1), report(0x52, 0x53), report(0x31, 16), report(0x31, 255), report(0x31, 0, 1), report(0xB1, 1),  # save, SetGen1
    report(0x35, 0, 0, 1, 5), report(0x35, 0, 0, 1, 0), report(0x36, 0, 1, 1, 255),  # the effect of a computer that is off: part of saving
    report(0x35, len(REPORTED), 0, 0, 5), report(0x35, len(REPORTED), 0, 0, 255), report(0x35, 255, 0, 0, 255),  # channels that it did not tell
    report(0x35, 0, 1, 0, 5), report(0x35, 0, 0, 0, 20), report(0x35, 0, 0, 0, 14),
    report(0x36, 0, 1 << 1 + HEADERS), report(0x36, 1, 0), report(0x36, 0, 0xFF), report(0x36, 0, 0),
    *more(4, BOARD), *more(0, LENGTHS[0]), *more(2, LENGTHS[2]), *direct(2, bytes(OUTPUTS[2] * 3))[2:],  # the last: what the user wanted for header 3
    report(0x40, 1, 0, 20), report(0x40, 0x81, 0, 20), report(0x40, 0x81, 0, 1), report(0x40, 0x81, 0, 0), report(0x40, 0x81, 20, 1),  # nothing hangs there
    report(0x40, 0x80, 0, 20), report(0x40, 0x80, 40, 6), report(0x40, 0, 40, 7), report(0x40, 0, 10, 20),  # ends too soon, never or between
    report(0x40, HEADERS, 0, 20), report(0x40, 0x80 | HEADERS, 40, 20), report(0x40, 0x85, 0, 1),  # headers that the board does not have
    report(0x40, 0x80, 120, 1), report(0x40, 0x80, 100, 20), report(0x40, 0, 0, 21), report(0x40, 0x80, 0, 0),
    report(0x40, 0x90, 0, 20), report(0x40, 0x10, 0, 20),  # 10 in the channel: lights from 256 on
    report(0x40, 0x84, 0, 2, 1, 1, 1, 1, 1, 1), report(0x40, 0x84, 20, 20), report(0x40, 0x80, 40, 7, *[1] * 21, 9),
    report(0x3B, 0, 0, 5), report(0x38, 1, 1), report(0x38, 0, 1), report(0x83), report(0x02), report(0x30), report(0), report(0xFF),
    report(0x82, 1), report(0xB0, 0, 1), report(0x35, 0, 0, 0, 5, 1), ("o", bytes(65)), ("o", bytes([0xED]) + report(0x82)[1][1:]),
    ("o", report(0x82)[1][:64]), ("o", report(0x82)[1] + b"\0"), ("o", b"\xec\x82"), ("o", b""), ("f", report(0x82)[1]), ("a", bytes([0xEC]) + bytes(64))]


def valid(way, r):
    """Whether the sources know such a report for this board and these lengths, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0] != 0xEC:
        return False
    if r[1] in (0x82, 0xB0, 0xB1):
        return not any(r[2:])
    if r[1] == 0x31:
        return r[2] < 16 and not any(r[3:])
    if r[1] == 0x35:  # OpenRGB has no mode 14 or 15 to choose
        return r[2] in REPORTED and not r[3] and not r[4] and r[5] in (*range(14), 16, 17, 18, 19, 255) and not any(r[6:])
    if r[1] == 0x36:  # one channel at a time, its color at its place
        places = {(1 << BOARD) - 1: (0, BOARD), **{1 << BOARD + i: (BOARD + i, 1) for i in range(HEADERS)}}
        first, count = places.get(r[2] << 8 | r[3], (0, 0))
        return count > 0 and not r[4] and not any(r[5:5 + first * 3]) and not any(r[5 + (first + count) * 3:])
    if r[1] != 0x40:
        return False
    channel, last, at, count = r[2] & 0x7F, r[2] >> 7, r[3], r[4]
    length = {4: BOARD, **dict(enumerate(LENGTHS))}.get(channel, 0)
    return at % 20 == 0 and at < length and count == min(20, length - at) and last == (at + 20 >= length) and not any(r[5 + count * 3:])
