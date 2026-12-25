"""What an ASUS mainboard with an Aura chip should get, written from the sources and not from native/asus_aura.c.

OpenRGB a4d6ce27: AsusAuraUSBController.cpp, AsusAuraMainboardController.cpp, RGBController_AsusAuraUSB.cpp. liquidctl 292dc561: aura_led.py and
its test. Choices of this project: SetGen1's message (EC 52 53) is left out and only its loop is done, always in rising order; no header gets more
lights than the user said, than 120 or than the controller tells; at the end every effect channel gets Rainbow, also of a header without lights.

0b05:1bed has no lights of its own, only headers. The names and tables of both boards are from their owners' logs (OpenRGB issues 5755 and 6068), and those
logs show that they were lit without EC 52 53. Neither log has an answer about the effect channels, so one is made up here and the other board is silent.
A name counts only on the product where an owner had it.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import limited

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
from families_check import colors

INTERFACE, TOLD, LONGEST = 2, True, 120  # 120: the project's choice
KNOWN = ["6K75-0109", "6K75-0202", "6K75-0207", "AR32-0207"], ["AR36-0104", "AR36-0106"]  # on 18f3, 1939 and 19af, and on 1bed: the project's choice
# Made up, apart from the usage FF72:A1 that OpenRGB looks for, the report number EC and 64 bytes behind it.
DESCRIPTOR = bytes.fromhex("0672ff09a1a10185ec150026ff0075089540090281020903 9102c0")
# The place of each part (0 the mainboard, then the headers) among the effect channels, None for a fixed channel that is not the mapped one.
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


def table(start):
    return "o ecb0 " + (bytes.fromhex("ec300000" + start)).ljust(65, b"\0").hex()


def told(reported, most, own):
    """Made up in the form that ReadChannelInfo reads, EC 31 channel type 00 max: type 1x is fixed, 2x the header x, 0 the end of the list."""
    return [info(channel, 0x20 | part - 1, most[part - 1]) if part else info(channel, 0x10 | channel, own) for channel, part in reported.items()] + [info(len(reported), 0, 0)]


# OWN and HEADERS are the bytes 1B and 02 of the table. OUTPUTS is what the user says for each header; without it only the board's own LEDs are left.
# MOST is what the controller tells as "max LEDs" of each header, made up; None: it says nothing about its channels.
BOARD_19AF = dict(
    # Recorded from a ProArt Z690-Creator WiFi (liquidctl's test_aura_led.py): AULA3-AR32-0207, 3 headers, 1 LED of its own. The table
    # names 2 RGB headers, more than LEDs: OpenRGB then takes the number of RGB headers as 0 and keeps the 1 LED.
    NAME="AR32-0207", TABLE=table("1e9f03010000783c00010000783c00010000783c0000000000000001040201f4"), OWN=1, HEADERS=3, RELEASE="", VERSION=0x0207,
    OUTPUTS=[47, 0, 100], MOST=[120, 120, 60], REPORTED={0: 0, 1: None, 2: None, 3: 1, 4: 2, 5: 3},  # as the constructor's comment has it: 0-2 fixed, 3-5 the headers
    WHITE=165)
FORMS = {
    "": dict(BOARD_19AF, ID="0b05:19af"), "18f3": dict(BOARD_19AF, ID="0b05:18f3"), "1939": dict(BOARD_19AF, ID="0b05:1939"),  # all the same but for the number
    "1bed": dict(  # issue 5755
        ID="0b05:1bed", NAME="AR36-0104", TABLE=table("1e9f03010000783c00010000783c00010000783c00000000" + "00" * 12 + "00000000030301f400000000"), OWN=0, HEADERS=3,
        RELEASE="0100", VERSION=0x0104, OUTPUTS=[0, 21, 60], MOST=[120, 60, 40], REPORTED={0: None, 1: 1, 2: 3, 3: 2}, WHITE=250),
    "1bed-106": dict(  # issue 6068. Without channel information the headers count from 0, because no channel is the mainboard's
        ID="0b05:1bed", NAME="AR36-0106", TABLE=table("101f04010000783c00010000783c00010000783c00010500783c00000000" + "00" * 6 + "000000030702021200000000"), OWN=0, HEADERS=4,
        RELEASE="", VERSION=0x0106, OUTPUTS=[1, 0, 120, 33], MOST=None, REPORTED={0: 1, 1: 2, 2: 3, 3: 4}, WHITE=80)}
VARIANTS = tuple(FORMS)[1:]
GAP, FPS = 1, 20  # chosen by this project
# rog.asus.com, support FAQ 1056087: 3 A for a header, and 80% of that is this project's choice. WHITE by hand: n lights of a header take n mA dark, so 2400 - n are
# left for colors that ask 60 n. 60 lights: 2340 of 3600, 255 x 0.65 = 165.75. 40 lights: 2360 of 2400, 250.75. 120 lights: 2280 of 7200, 80.75.
MA = 2400, None


def direct(channel, rgb):
    """One channel whole: 20 lights in a report, the last one with 80 in the channel shows them. Nothing for a channel without lights."""
    count = len(rgb) // 3
    return [report(0x40, channel | 0x80 * (at + 20 >= count), at, min(20, count - at), *rgb[at * 3:][:60]) for at in range(0, count, 20)]


def parts(leds, lengths, rgb):
    """The colors of the mainboard, which is channel 4, and of each header, which count from 0."""
    begins = [leds + sum(lengths[:i]) for i in range(len(lengths))]
    return [direct(4, rgb[:leds * 3])] + [direct(i, rgb[at * 3:][:n * 3]) for i, (at, n) in enumerate(zip(begins, lengths))]


def dimmed(leds, lengths, rgb):
    """The whole frame, as far as each header stands it."""
    return limited(rgb, [(leds + sum(lengths[:i]), n, MA[0]) for i, n in enumerate(lengths)])


def build(effects, leds, lengths):
    """What follows from the effect channels, the mainboard's own LEDs and the effective lengths."""
    def frame(rgb):
        """All reports for the first frame: direct mode (FF) for each effect channel, then the colors, as far as each header stands them."""
        rgb = dimmed(leds, lengths, rgb)
        return [report(0x35, channel, 0, 0, 0xFF) for channel in sorted(effects)] + sum(parts(leds, lengths, rgb), [])

    closing = []
    for channel, own in sorted(effects.items()):  # Rainbow (5), then the color, black, with the bits of the part's places: mainboard first
        closing.append(report(0x35, channel, 0, 0, 5))
        if own is not None:
            mask = (1 << leds) - 1 if own == 0 else 1 << leds + own - 1
            closing.append(report(0x36, mask >> 8, mask & 255, 0))
    return {"frame": frame, "closing": closing, "lights": leds + sum(lengths)}


def part(light, rgb):
    """The reports when only this light of colors() changed: each part whose bytes are then others. The limit dims the whole frame, so that can be more than its own."""
    before, now = (parts(OWN, LENGTHS, dimmed(OWN, LENGTHS, some)) for some in (colors(LIGHTS), rgb))
    return sum((new for old, new in zip(before, now) if old != new), [])


def more(channel, count):
    """One light more than the channel has: in the last report, as a further report, and with the last report left open for it. Of an empty one any light."""
    if not count:
        return [report(0x40, channel, 0, 20), *[report(0x40, 0x80 | channel, *rest) for rest in ((0, 20), (0, 1), (20, 1))]]
    last = (count - 1) // 20 * 20
    return [report(0x40, 0x80 | channel, last, count - last + 1), report(0x40, 0x80 | channel, count, 1), report(0x40, 0x80 | channel, last + 20, 1),
            report(0x40, channel, last, 20)]


def never():
    """What must not go out."""
    after = len(REPORTED)
    wrong = [
        report(0x3F, 0x55), report(0x52, 0x53, 0, 1), report(0x52, 0x53), report(0x31, 16), report(0x31, 255), report(0x31, 0, 1), report(0xB1, 1),  # save, SetGen1
        report(0x35, 0, 0, 1, 5), report(0x35, 0, 0, 1, 0), report(0x36, 0, 1, 1, 255),  # the effect of a computer that is off: part of saving
        report(0x35, after, 0, 0, 5), report(0x35, after, 0, 0, 255), report(0x35, 255, 0, 0, 255),  # channels that it did not tell
        report(0x35, 0, 1, 0, 5), report(0x35, 0, 0, 0, 20), report(0x35, 0, 0, 0, 14),
        report(0x36, 0, 1 << OWN + HEADERS), report(0x36, 1, 0), report(0x36, 0, 0xFF), report(0x36, 0, 0),
        *more(4, OWN), *[report(0x40, channel | last, 0, 20) for channel in range(HEADERS, 16) for last in (0, 0x80) if channel != 4 or not OWN], report(0x40, 0x80 | HEADERS, 40, 20), report(0x40, 0x85, 0, 1),  # not there
        report(0x40, 0x84, 0, 2, 1, 1, 1, 1, 1, 1), report(0x40, 0x84, 20, 20)]
    for header, (count, said) in enumerate(zip(LENGTHS, OUTPUTS)):
        last = max(count - 1, 0) // 20 * 20
        wrong += [*more(header, count), *direct(header, bytes(said * 3))[(count + 19) // 20:],  # the last: what the user wanted beyond the end
                  report(0x40, 0x80 | header, 120, 1), report(0x40, header, 0, 21), report(0x40, 0x80 | header, 0, 0), report(0x40, header, 10, 20),
                  report(0x40, 0x90 | header, 0, 20), report(0x40, 0x10 | header, 0, 20)]  # 10 in the channel: lights from 256 on
        if count:
            wrong += [report(0x40, 0x80 | header, last, count - last - 1), report(0x40, header, last, count - last),  # ends too soon, or never
                      report(0x40, 0x80 | header, last, count - last, *[1] * (count - last) * 3, 9)] + [report(0x40, 0x80 | header, 0, 20)] * (count > 20) + [
                report(0x40, 0x80 | header, 100, 20)] * (count < 120)
    return wrong + [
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
        places = {**({(1 << OWN) - 1: (0, OWN)} if OWN else {}), **{1 << OWN + i: (OWN + i, 1) for i in range(HEADERS)}}
        first, count = places.get(r[2] << 8 | r[3], (0, 0))
        return count > 0 and not r[4] and not any(r[5:5 + first * 3]) and not any(r[5 + (first + count) * 3:])
    if r[1] != 0x40:
        return False
    channel, last, at, count = r[2] & 0x7F, r[2] >> 7, r[3], r[4]
    length = {4: OWN, **dict(enumerate(LENGTHS))}.get(channel, 0)
    return at % 20 == 0 and at < length and count == min(20, length - at) and last == (at + 20 >= length) and not any(r[5 + count * 3:])


def choose(variant=""):
    """Switch this file to one of the boards."""
    globals().update(FORMS[variant])
    recorded = [named(NAME), TABLE]
    lengths = [min(said, LONGEST, most) for said, most in zip(OUTPUTS, MOST or [LONGEST] * HEADERS)]  # what counts
    answers = recorded + (told(REPORTED, MOST, 1) if MOST else [])
    opening = [report(0x82), report(0xB0)] + [r for channel in range(len(REPORTED) + 1 if MOST else 1) for r in ask(channel)]
    whole = build(REPORTED, OWN, lengths)
    here, elsewhere = KNOWN if ID[5:] != "1bed" else KNOWN[::-1]
    # Firmware that the project refuses by its name, some of it because OpenRGB lights it only after EC 52 53 (its issues 4222 and 5910), and what is
    # known only on the other products. Then the known one with a table that can't be: 5 headers, although channel 4 is the mainboard.
    names = [*elsewhere, "AR32-0309", "6K75-0309", "AR60-0111", "6K75-0206", "XX00-0207", "AR36-0105", "AR36-0204", "AR36-010", "AR3-0207"]
    five = answers[1][:len("o ecb0 ec3000001e9f")] + "05" + answers[1][len("o ecb0 ec3000001e9f05"):]
    globals().update(
        LENGTHS=lengths, LIGHTS=whole["lights"], CLOSING=whole["closing"], frame=whole["frame"], ANSWERS=answers, OPENING=opening,
        OTHERS=[(ID, RELEASE, 0), (ID, RELEASE, 1), (ID, RELEASE, 3), ("0b05:19b6", RELEASE, 2), ("0b05:1aa6", RELEASE, 2), ("1532:" + ID[5:], RELEASE, 2)],
        STRANGERS=[([named(name), *answers[1:]], opening[:1]) for name in names if name not in here] + [([answers[0], five, *answers[2:]], opening[:2])])
    globals().update(NEVER=never())
    globals().pop("CASES", None)
    if not variant:  # families_check.py knows cases only for the family itself. Without channel information the controller tells no "max LEDs", so 120 is the only limit
        globals()["CASES"] = [
            {"name": "AR32 without channel information", "answers": recorded, "outputs": [20, 0, 33], "opening": opening[:4], **build(SILENT_AR32, OWN, [20, 0, 33])},
            {"name": "6K75 without channel information", "answers": [named("6K75-0207"), TABLE], "outputs": [1, 130, 21], "opening": opening[:4],
             **build(SILENT, OWN, [1, LONGEST, 21])},
            {"name": "nothing on the headers", "answers": answers, "outputs": [0, 0, 0], "opening": opening, **build(REPORTED, OWN, [0, 0, 0])}]


choose()
