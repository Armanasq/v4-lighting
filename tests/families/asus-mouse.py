"""What ASUS ROG and TUF mice should get, written from OpenRGB's AsusAuraMouseController and g-helper's AsusMouse, and not from the driver."""
from types import SimpleNamespace

VERSION = 0  # the firmware is not asked


def out(*data):
    return "o", bytes([0, *data]).ljust(65, b"\0")


def ask(number):
    return out(0x12, 3, number)


def effect(number, setting):
    """One part (0 logo, 1 wheel, 2 below, 3 all): effect, brightness, red, green, blue, direction, random colors, speed."""
    return out(0x51, 0x28, number, 0, *setting)


# Made up: the vendor page that OpenRGB asks for, 64 bytes in and out without a report number.
DESCRIPTOR = bytes.fromhex("0601ff0901a101150026ff00750895400902810209039102c0")


def mouse(line):
    """Number, interface, full brightness, parts, LEDs of the direct mode (0: it has none), the question (one for all parts, or one each), how it
    ends (one message for all, one each, or all lights 32) and what each part shows. "=" is the same as the part before. A "!" after the number:
    it refuses every question, "?": it sleeps and its answers are empty."""
    number, interface, full, parts, leds, question, end, *shown = line.split()
    full, parts, leds = int(full), int(parts), int(leds)
    settings = []
    for text in shown:
        settings.append(settings[-1] if text == "=" else bytes.fromhex(text))
    if question == "one":  # for the whole mouse: 3 blocks of 5 bytes, a byte of unknown meaning, then direction, random and speed once
        blocks = [s[:5] for s in settings] + [bytes.fromhex("0102776655")] * (3 - parts)
        answers = [ask(0)[1][:4], bytes.fromhex("12030000") + b"".join(blocks) + b"\x5a" + settings[0][5:]]
    else:  # the number of the part back is this test's guess, g-helper doesn't look at it
        answers = [a for i, s in enumerate(settings) for a in (ask(i)[1][:4], bytes([0x12, 3, i, 0]) + s[:5] + bytes([0x5A + i]) + s[5:])]
    asked = [ask(i) for i in range(1 if question == "one" else parts)] if question != "none" else []
    if number[4:]:  # the first question and 4 repeats, then no other part is asked
        answers[1::2] = [bytes.fromhex("ffaa") if number[4:] == "!" else a[:4] for a in answers[1::2]]
        asked = [ask(0)] * 5

    def frame(rgb):
        if leds:
            return [out(0x51, 0x29, min(5, leds - i), 0, i, *rgb[i * 3:i * 3 + 15]) for i in range(0, leds, 5)]
        return [effect(i, (0, full, *rgb[i * 3:i * 3 + 3])) for i in range(parts)]
    lights = leds or parts
    return SimpleNamespace(
        ID="0b05:" + number[:4], RELEASE="0100", INTERFACE=int(interface), LIGHTS=lights, DESCRIPTOR=DESCRIPTOR, VERSION=0,
        ANSWERS=[f"o {q.hex()} {a.ljust(64, bytes(1)).hex()}" for q, a in zip(answers[::2], answers[1::2])],
        OPENING=asked,
        CLOSING={"all": lambda: [effect(3, settings[0])], "each": lambda: [effect(i, s) for i, s in enumerate(settings)],
                 "grey": lambda: frame(bytes([32]) * lights * 3)}[end](), frame=frame)


main = mouse("197b 0 100 3 0 each each 0028c81e3c000000 01320fa05a000000 045a1450e6000000")
ID, RELEASE, INTERFACE, LIGHTS, ANSWERS, OPENING, CLOSING, frame = (
    getattr(main, name) for name in "ID RELEASE INTERFACE LIGHTS ANSWERS OPENING CLOSING frame".split())
OTHERS = [("0b05:197b", "0100", 1), ("0b05:197b", "0100", 2), ("1532:197b", "0100", 0), ("0b05:197c", "0100", 0), ("0b05:18cd", "0100", 2),
          ("0b05:189e", "0100", 0), ("0b05:189e", "0100", 1), ("0b05:1981", "0100", 0), ("0b05:1962", "0100", 0), ("0b05:1ace", "0100", 0),
          ("0b05:1ace", "0100", 2), ("0b05:18f8", "0100", 0)]
STRANGERS = [(["o 001203 1203"], [ask(0)])]  # it stops before the effect
ANSWERS_ALL = True
GAP, FPS = 1, 25  # ms between reports, frames in a second: chosen by this project


def part(light, rgb):
    """Only the part that changed. A mouse with a direct mode would get the whole frame."""
    return [frame(rgb)[light]]


# Effects: 00 static, 01 breathing, 02 all colors, 03 rainbow (reaction in some), 04 reaction, 05 comet, 06 battery, f0 off (ff in Keris and Impact II
# Wireless). g-helper gives only 00, 01, 02 and the reaction to one part (AsusMouse.cs 2031): the others go to all parts at once, if all told the same,
# else all lights get 32. So do those of 1847, which does not know "all" (OpenRGB).
# Not here: 18cd and 189e, whose messages differ or are not clear, those on Bluetooth (1981, 1962) and the dock of the Spatha X.
MORE = [mouse(line) for line in """
18dd 0 4 2 0 one all 0303c81e3c000000 =
1845 2 4 3 0 one all 0502ff00aa010000 = =
1877 2 4 3 0 one each 0004ff0080000000 010300ffff000000 0402ffeedd000000
18b1 2 4 3 0 one all 0304000000010007 = =
18a0 2 4 2 0 one all 0602102030000000 =
1c8d 0 100 2 0 none grey
197d 0 100 3 0 each all f000000000000000 = =
197f 0 100 3 0 each all 0546112233010100 = =
1a70 0 100 1 1 each each 0146a0b0c0000000
1a72 0 100 1 1 each all 0632010203000000
18e5 0 4 3 0 one all 03010000ff010001 = =
18e3 0 4 3 0 one all 0502ff00ff010100 = =
1958 0 4 2 0 one each 030111aa22000000 0004334455000000
1a18 0 100 3 9 each all 0350ff0000010009 = =
1a1a 0 100 3 9 each each 0014aabbcc000000 0228010101000000 043c998877000000
1977 0 100 3 5 each each 0064ff8000000000 = 0063ff8000000000
1979 0 100 3 5 each grey 0064ff8000000000 0a32112233000000 0114445566000000
1846 2 4 3 0 one all 030400000000008c = =
1906 0 4 3 0 one each 0004ff0080000000 0004ff0081000000 0004ff0080000000
1908 0 4 3 0 one grey 0004102030000000 0903405060000000 0102708090000000
1847 2 4 1 0 one each 0403350450000000
18e1 0 4 3 0 one each 0004ff0080000000 030200ffff000000 0101ffee11000000
1956 0 4 3 0 one all 0203000000000000 = =
19d2 0 4 3 0 one all 0001203040000000 = =
1947 0 4 2 0 one all 0604000000000000 =
1949 0 4 2 0 one all ff00000000000000 =
1a88 0 100 2 2 each all f000000000000000 =
195c 0 4 2 0 each each 0004506070000000 0103708090000000
195e 0 4 2 0 each all ff00000000000000 =
1960 0 4 2 0 each all 0402aa5500000000 =
1a66 0 100 1 1 each each 044b0a141e000000
1a68 0 100 1 1 each each 0219000000000000
1910 1 4 1 0 each each 030228323c000000
1a9b 2 100 1 0 each each 0164465064000000
1898 2 4 1 0 each grey 00096e7882000000
197b 0 100 3 0 each all 035f000000010005 = =
1910! 1 4 1 0 each grey 030228323c000000
197f! 0 100 3 0 each grey 0064ff8000000000 = =
1845! 2 4 3 0 one grey 0004ff0080000000 = =
197d? 0 100 3 0 each grey 0064ff8000000000 = =
18e5? 0 4 3 0 one grey 0004ff0080000000 = =
1a68? 0 100 1 1 each grey 0064ff8000000000
197b 0 100 3 0 each grey 0546112233010000 0064ff8000000000 =
197b 0 100 3 0 each grey 0064ff8000000000 = 035f000000010005
197f 0 100 3 0 each grey 0546112233010100 = 0546112234010100
197d 0 100 3 0 each grey 0064ff8000000000 f000000000000000 0132102030000000
1a18 0 100 3 9 each grey 0632010203000000 = 0432010203000000
1977 0 100 3 5 each grey 0350ff0000010009 = 0350ff0000010008
1a88 0 100 2 2 each grey f000000000000000 0064ff8000000000
195e 0 4 2 0 each grey 0004506070000000 ff00000000000000
1845 2 4 3 0 one grey 0304000000010007 0004ff0080000000 =
1906 0 4 3 0 one grey 0004ff0080000000 = 0602102030000000
18a0 2 4 2 0 one grey 0602102030000000 0402102030000000
1a70 0 100 1 1 each all 0546a0b0c0010000
1a70 0 100 1 1 each all f000000000000000
1a66 0 100 1 1 each all 0632010203000000
1847 2 4 1 0 one grey 0602350450000000
1847 2 4 1 0 one grey 0502350450010000
""".strip().split("\n")]

one = 0x51, 0x28, 0, 0
live = effect(0, (0, 100, 1, 2, 3))[1]
NEVER = [
    out(0x50, 3), out(0x50, 2, 0), out(0x50, 2, 1), out(0x50), out(0x50, 0x55),  # save, choose a profile
    *(out(0x51, 0x31, what, 0, value) for what in range(0x13) for value in (0, 1, 4)),  # DPI, polling, reaction time, snapping, angle and so on
    out(0x51, 0x35, 0xFF, 0, 0xFF, 1), out(0x51, 0x37, 0, 0, 2, 0, 15), out(0x51, 0x37), out(0x51, 0x44), out(0x51, 0x44, 0, 0, 1),  # lift, sleep, zones
    out(0x51, 0x21, 0, 0, 0xF0, 1, 0xF1, 1), out(0x51, 0x22, 0, 0, 1), out(0x51, 0x23), out(0x51, 0x2C, 0, 0, 0, 100),  # buttons, repeated fire, keyboards
    out(0x12), out(0x12, 0), out(0x12, 0, 1), out(0x12, 4), out(0x12, 4, 2), out(0x12, 4, 3), out(0x12, 5), out(0x12, 6), out(0x12, 7), out(0x12, 0x14),
    ask(3), ask(4), out(0x12, 3, 0, 1), out(0x12, 0x12),  # other questions
    out(0x51, 0x29, 3, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9), out(0x51, 0x29, 1, 0, 0, 1, 2, 3), out(0xC0, 0x81, 1, 0, 0, 1, 2, 3),  # direct: only others
    effect(4, (0, 100, 1, 2, 3)), effect(255, (0, 100, 1, 2, 3)), out(0x51, 0x28, 0, 1, 0, 100, 1, 2, 3), effect(0, (0, 101, 1, 2, 3)), effect(0, (0, 255, 1, 2, 3)),
    effect(0, (3, 100, 0, 0, 0, 1, 0, 5)), effect(2, (3, 100, 0, 0, 0, 0, 0, 5)), effect(0, (5, 100, 1, 2, 3, 1)), effect(1, (5, 100, 1, 2, 3, 1, 1)),
    effect(0, (6, 100, 1, 2, 3)), effect(2, (6, 100)), effect(0, (0xF0, 0)), effect(1, (0xFF, 0)),  # only for all parts at once
    effect(0, (7, 100, 1, 2, 3)), effect(3, (0xF0, 0)), effect(3, (0xFF, 0)), effect(3, (254, 100)),
    effect(0, (0, 100, 1, 2, 3, 1)), effect(0, (0, 100, 1, 2, 3, 0, 1)), effect(0, (0, 100, 1, 2, 3, 0, 0, 1)), effect(3, (3, 100, 0, 0, 0, 2, 0, 5)),
    effect(3, (3, 100, 0, 0, 0, 0, 1, 5)), effect(3, (3, 100)), effect(3, (5, 100, 1, 2, 3, 1, 1, 5)), effect(3, (5, 100, 1, 2, 3, 1, 2)),
    effect(0, (0, 100, 1, 2, 3, 0, 0, 0, 1)), ("o", live[:64] + b"\1"), ("o", bytes(65)), ("o", b""), ("o", live[:64]), ("o", live + b"\0"), ("o", live[:13]),
    ("o", b"\1" + live[1:]), ("f", live), ("a", live), ("f", ask(0)[1]), ("a", ask(0)[1])]


def valid(way, r):
    """Whether the sources know such a report for the Gladius III. Effect 6, the battery, is known to OpenRGB only. 3, 5 and 6 are for all parts."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1:3] == b"\x12\x03":
        return r[3] < 3 and not any(r[4:])
    number, zero, shown, bright = r[3:7]
    turn, random, speed = r[10:13]
    return (r[1:3] == b"\x51\x28" and number < 4 and not zero and shown < 7 and (number == 3 or shown in (0, 1, 2, 4))
            and bright <= 100 and turn <= (shown in (3, 5)) and random <= (shown == 5)
            and (speed > 0) == (shown == 3) and not any(r[13:]))
