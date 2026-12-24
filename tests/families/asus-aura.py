"""What an ASUS mainboard with the Aura chip 19af should get, written from the sources and not from native/asus_aura.c.

OpenRGB a4d6ce27: AsusAuraUSBController.cpp, AsusAuraMainboardController.cpp, RGBController_AsusAuraUSB.cpp. liquidctl 292dc561: aura_led.py and
its test. Without SetGen1 (EC 52 53) and the channel info (EC 31, EC B1), as OpenRGB did it until 1b01bbb7: in c82a6052 effect channel 0 is the mainboard, then one for each header.
"""
ID, RELEASE, INTERFACE = "0b05:19af", "", 2
BOARD, HEADERS, RUN = 1, 3, 120  # the table below at 1B, at 02, and the project's choice (the table's 78 is also 120)
LIGHTS = BOARD + HEADERS * RUN
OPTIONS = {"chains": {ID: [RUN] * HEADERS}}
OTHERS = [("0b05:19af", "", 0), ("0b05:19af", "", 1), ("0b05:19af", "", 3), ("0b05:19b6", "", 2), ("1532:19af", "", 2)]
# Made up, apart from the usage FF72:A1 that OpenRGB looks for, the report number EC and 64 bytes behind it.
DESCRIPTOR = bytes.fromhex("0672ff09a1a10185ec150026ff0075089540090281020903 9102c0")


def report(*start):
    return "o", bytes([0xEC, *start]).ljust(65, b"\0")


# Recorded from a ProArt Z690-Creator WiFi (liquidctl's test_aura_led.py): AULA3-AR32-0207, 3 headers, 1 LED of its own. The table
# names 2 RGB headers, more than LEDs: OpenRGB then takes the number of RGB headers as 0 and keeps the 1 LED.
ANSWERS = [
    "o ec82 " + bytes.fromhex("ec0241554c41332d415233322d30323037").ljust(65, b"\0").hex(),
    "o ecb0 " + bytes.fromhex("ec3000001e9f03010000783c00010000783c00010000783c0000000000000001040201f4").ljust(65, b"\0").hex()]
OPENING = [report(0x82), report(0xB0)]
# Rainbow (5): the effect of a channel, then its color, which is black. Its place among the colors is the bit in the mask: board first.
CLOSING = [r for channel in range(1 + HEADERS) for r in (report(0x35, channel, 0, 0, 5), report(0x36, 0, 1 << channel, 0))]
VERSION = 0x0207
# Firmware that OpenRGB lights only after EC 52 53 (its issues 4222 and 5910), and one nobody has seen: asked for its name, no more.
# Then the known one with a table that can't be: 5 headers, although channel 4 is the mainboard.
STRANGERS = [([ANSWERS[0].replace(b"AR32-0207".hex(), name.encode().hex()), ANSWERS[1]], OPENING[:1]) for name in ("AR32-0309", "6K75-0309", "AR36-0104", "AR60-0111", "XX00-0207")] + [
    ([ANSWERS[0], ANSWERS[1].replace("ec3000001e9f03", "ec3000001e9f05")], OPENING)]
GAP, FPS = 1, 20  # chosen by this project


def direct(channel, rgb):
    """One channel whole: 20 lights in a report, the last one with 80 in the channel shows them."""
    count = len(rgb) // 3
    return [report(0x40, channel | 0x80 * (at + 20 >= count), at, min(20, count - at), *rgb[at * 3:][:60]) for at in range(0, count, 20)]


def channels(rgb):
    """The reports of each channel: the mainboard is 4, the headers count from 0."""
    return [direct(4, rgb[:BOARD * 3])] + [direct(i, rgb[(BOARD + i * RUN) * 3:][:RUN * 3]) for i in range(HEADERS)]


def frame(rgb):
    """All reports for the first frame: direct mode (FF) for each effect channel, then the colors."""
    return [report(0x35, channel, 0, 0, 0xFF) for channel in range(1 + HEADERS)] + sum(channels(rgb), [])


def part(light, rgb):
    """The reports when only this light changed."""
    return channels(rgb)[0 if light < BOARD else 1 + (light - BOARD) // RUN]


NEVER = [
    report(0x3F, 0x55), report(0x52, 0x53, 0, 1), report(0x52, 0x53), report(0x31, 0), report(0x31, 1), report(0xB1),  # save, SetGen1, channel info
    report(0x35, 0, 0, 1, 5), report(0x35, 0, 0, 1, 0), report(0x36, 0, 1, 1, 255),  # the effect of a computer that is off: part of saving
    report(0x35, 1 + HEADERS, 0, 0, 5), report(0x35, 255, 0, 0, 255), report(0x35, 0, 1, 0, 5), report(0x35, 0, 0, 0, 20), report(0x35, 0, 0, 0, 14),
    report(0x36, 0, 1 << 1 + HEADERS), report(0x36, 1, 0), report(0x36, 0, 0xFF), report(0x36, 0, 0),
    report(0x40, HEADERS, 0, 20), report(0x40, 0x80 | HEADERS, 100, 20), report(0x40, 0x85, 0, 1),  # headers that the board does not have
    report(0x40, 0x80, 120, 1), report(0x40, 0x80, 100, 21), report(0x40, 0x80, 110, 20), report(0x40, 0, 0, 21), report(0x40, 0x80, 0, 0),
    report(0x40, 0x90, 0, 20), report(0x40, 0x10, 0, 20),  # 10 in the channel: lights from 256 on
    report(0x40, 0x84, 0, 2, 1, 1, 1, 1, 1, 1), report(0x40, 0x84, 1, 1), report(0x40, 0x84, 20, 20), report(0x40, 0x80, 0, 1, 1, 1, 1, 9),
    report(0x3B, 0, 0, 5), report(0x38, 1, 1), report(0x38, 0, 1), report(0x83), report(0x02), report(0x30), report(0), report(0xFF),
    report(0x82, 1), report(0xB0, 0, 1), report(0x35, 0, 0, 0, 5, 1), ("o", bytes(65)), ("o", bytes([0xED]) + report(0x82)[1][1:]),
    ("o", report(0x82)[1][:64]), ("o", report(0x82)[1] + b"\0"), ("o", b"\xec\x82"), ("o", b""), ("f", report(0x82)[1]), ("a", bytes([0xEC]) + bytes(64))]


def valid(way, r):
    """Whether the sources know such a report for this board, apart from the driver's own list."""
    if way != "o" or len(r) != 65 or r[0] != 0xEC:
        return False
    if r[1] in (0x82, 0xB0):
        return not any(r[2:])
    if r[1] == 0x35:  # OpenRGB has no mode 14 or 15 to choose
        return r[2] <= HEADERS and not r[3] and not r[4] and r[5] in (*range(14), 16, 17, 18, 19, 255) and not any(r[6:])
    if r[1] == 0x36:  # one channel at a time, its color at its place
        places = [BOARD + i for i in range(HEADERS)]
        mask, first, count = r[2] << 8 | r[3], 0, BOARD
        if mask != (1 << BOARD) - 1:
            first, count = next((p for p in places if mask == 1 << p), None), 1
        return first is not None and not r[4] and not any(r[5:5 + first * 3]) and not any(r[5 + (first + count) * 3:])
    if r[1] != 0x40:
        return False
    channel, last, at, count = r[2] & 0x7F, r[2] >> 7, r[3], r[4]
    if channel != 4 and channel >= HEADERS or at % 20 or any(r[5 + count * 3:]):
        return False
    if channel == 4:  # always whole
        return at + count == BOARD and count > 0 and last if at + 20 >= BOARD else count == 20 and not last
    return 1 <= count <= 20 and at + count <= RUN if last else count == 20 and at + 20 < RUN  # a shorter chain ends sooner
