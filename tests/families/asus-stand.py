"""What the ASUS ROG Balteus mouse mats and Throne headset stands should get, written from OpenRGB's AsusAuraMousematController and
AsusAuraHeadsetStandController and g-helper's Balteus, and not from the driver."""
from types import SimpleNamespace

VERSION = 0  # the firmware is not asked


def out(*data):
    return "o", bytes(data).ljust(65, b"\0")


def lights(report, first, rgb):
    """Up to 15 lights, a zero before the red, green and blue of each."""
    return out(report, 0xC0, 0x81, first, 0, *(b for i in range(0, len(rgb), 3) for b in (0, *rgb[i:i + 3])))


ASK = out(0xEE, 0x12, 3)
# Made up: the usage of the mats is OpenRGB's (page ff06, usage 1), the interface 0 is a guess. No source names the usage of the stands.
MAT = bytes.fromhex("0606ff0901a10185ee150026ff00750895400902810209039102c0")
STAND = bytes.fromhex("0601ff0901a101150026ff00750895400902810209039102c0")


def mat(number, shown, end="shown"):
    """What it shows: effect, speed (0 is the fastest), brightness 0 to 4, pattern, 0, red, green, blue."""
    shown = bytes.fromhex(shown)
    return SimpleNamespace(
        ID="0b05:" + number, RELEASE="0100", INTERFACE=0, LIGHTS=15, DESCRIPTOR=MAT, VERSION=0,
        ANSWERS=["o ee1203 " + (bytes.fromhex("ee12030000") + shown).ljust(65, b"\0").hex()], OPENING=[ASK],
        CLOSING=[out(0xEE, 0x51, 0x28, 0, 0, *shown) if end == "shown" else lights(0xEE, 0, bytes([32]) * 45)],
        frame=lambda rgb: [lights(0xEE, 0, rgb)])


def stand(number):
    """18 lights in two reports. No source can read what it shows."""
    def frame(rgb):
        return [lights(0, 0, rgb[:45]), lights(0, 1, rgb[45:])]
    return SimpleNamespace(ID="0b05:" + number, RELEASE="0100", INTERFACE=0, LIGHTS=18, DESCRIPTOR=STAND, VERSION=0, ANSWERS=[], OPENING=[],
                           CLOSING=frame(bytes([32]) * 54), frame=frame)


main = mat("1891", "0509030200c8501e")  # comet
ID, RELEASE, INTERFACE, LIGHTS, DESCRIPTOR, ANSWERS, OPENING, CLOSING, frame = (
    getattr(main, name) for name in "ID RELEASE INTERFACE LIGHTS DESCRIPTOR ANSWERS OPENING CLOSING frame".split())
OTHERS = [("1532:1891", "0100", 0), ("0b05:1892", "0100", 0), ("0b05:188f", "0100", 0), ("0b05:1ace", "0100", 0), ("0b05:19b6", "0100", 0),
          ("0b05:1898", "0100", 0), ("0b05:18d9", "0100", 1), ("0b05:1995", "0100", 0)]
STRANGERS = [(["o ee1203 ee1203"], [ASK])]  # it stops before the effect
GAP, FPS = 2, 25  # ms between reports, frames in a second: chosen by this project


def part(light, rgb):
    """Always the whole frame."""
    return frame(rgb)


MORE = [
    mat("1890", "000004ff00ff8040"), mat("1890", "010102020010a0f0"), mat("1890", "022a01ff00000000"),  # static, breathing at random, all colors
    mat("1891", "030e047100f500ff", "grey"),  # the rainbow, whose 7 colors can't be read
    mat("1891", "0414020300000000"),          # a wave over the plane, known to OpenRGB only
    mat("1891", "0901030000112233", "grey"), mat("1890", "000005ff00112233", "grey"),  # no known effect, no known brightness
    stand("18d9"), stand("18c5"), stand("1994")]


def effect(*shown):
    return out(0xEE, 0x51, 0x28, 0, 0, *shown)


white = lights(0xEE, 0, bytes([255]) * 45)[1]
NEVER = [
    out(0xEE, 0x50, 3), out(0xEE, 0x50, 0x55), out(0xEE, 0x50, 2, 1), out(0xEE, 0x50), out(0xEE, 0x51, 0x31, 0, 0, 1), out(0xEE, 0x51, 0x37),  # save and so on
    out(0xEE, 0x12), out(0xEE, 0x12, 0), out(0xEE, 0x12, 4), out(0xEE, 0x12, 5), out(0xEE, 0x12, 7), out(0xEE, 0x12, 0x12), out(0xEE, 0x12, 3, 1),  # questions
    out(0xEE, 0x12, 3, 0, 1), effect(3, 14, 4, 0x71), effect(3, 14, 4, 0x71, 0, 0xF5, 0, 0xFF),  # a rainbow without its colors
    effect(9, 1, 4, 0xFF, 0, 1, 2, 3), effect(0xFF, 1, 4, 0xFF), effect(5, 128, 4, 1, 0, 1, 2, 3), effect(5, 9, 5, 1, 0, 1, 2, 3), effect(5, 9, 4, 3, 0, 1, 2, 3),
    effect(5, 9, 4, 0xFF, 0, 1, 2, 3), effect(0, 0, 4, 0, 0, 1, 2, 3), effect(1, 1, 4, 3, 0, 1, 2, 3), effect(5, 9, 4, 1, 1, 1, 2, 3),
    effect(5, 9, 4, 1, 0, 1, 2, 3, 4), effect(0, 0, 4, 0xFF, 0, 1, 2, 3, 0, 0, 0, 1), out(0xEE, 0x51, 0x28, 1, 0, 0, 0, 4, 0xFF), out(0xEE, 0x51, 0x28, 0, 1, 0, 0, 4, 0xFF),
    out(0xEE, 0x51, 0x29, 1, 0, 0, 1, 2, 3), out(0xEE, 0x51, 0x2C, 0, 0, 0, 100),  # the live colors of mice, an effect of keyboards
    lights(0xEE, 1, b""), lights(0xEE, 1, bytes([9]) * 9), lights(0xEE, 15, bytes([9]) * 45), out(0xEE, 0xC0, 0x81, 0, 1), out(0xEE, 0xC0, 0x80), out(0xEE, 0xC0, 0x81, 0, 0, 1, 2, 3, 4),
    ("o", white[:61] + b"\1" + white[62:]), ("o", white[:64]), ("o", white + b"\0"), ("o", white[:5]), ("o", b"\0" + white[1:]), ("o", b"\xec" + white[1:]),
    ("o", bytes(65)), ("o", b""), ("f", white), ("a", white), ("f", ASK[1]), ("a", ASK[1])]


def valid(way, r):
    """Whether the sources know such a report for the mats. The rainbow is left out, as only its own 7 colors make it whole."""
    if way != "o" or len(r) != 65 or r[0] != 0xEE:
        return False
    if (way, bytes(r)) == ASK:
        return True
    if r[1:5] == b"\xC0\x81\0\0":
        return not any(r[5::4])
    shown, speed, bright, pattern = r[5:9]
    # The patterns of each effect, from OpenRGB. Speeds go to 127. Two colors: breathing 1, a cross (7), a starry night (8).
    known = {0: (255,), 1: (0, 1, 2), 2: (255,), 4: (0, 1, 2, 3), 5: (0, 1, 2), 6: (0, 1), 7: (255,), 8: (16, 17)}
    return (r[1:5] == b"\x51\x28\0\0" and pattern in known.get(shown, ()) and speed <= (127 if shown else 0) and bright <= 4 and not r[9]
            and not any(r[16 if (shown, pattern) == (1, 1) or shown > 6 else 13:]))
