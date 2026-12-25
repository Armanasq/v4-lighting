"""What a Corsair Hydro Platinum, PRO XT or iCUE Elite cooler should get, written from the sources and not from native/corsair_hydro.c.

 OpenRGB a4d6ce27    CorsairHydroPlatinumController.cpp: the tables (lines 51 to 134), the three at the start (145 to 147), the four of the destructor
                     (155 to 158), SetupColors (179 to 194), SendMagic (201), SendColors (262: blue, green, red), GetSequenceNumber (315: 1 to 31 and again 1),
                     ComputePEC (329: CRC-8 over the 62 bytes behind 3F); ...Detect.cpp: the products
 liquidctl 292dc561  driver/hydro_platinum.py: the same three tables (set_color), _MATCHES with the lights: 16 on the pump and 4 or 16 on each of
                     two fans; _send_command: every report is answered; _generate_cooling_payload and _send_set_cooling: NEVER
 OpenLinkHub         src/devices/elite/elite.go: the same seven tables, 3117 (0c2d) has 16 lights; deviceSpeedPacket: NEVER

Each report: 3F, number * 8 + command, 61 bytes, checksum. Command 3 is the third set-up message and also liquidctl's "cooling 2" for the third fan
(3F .. 14): only the table tells them apart.
Differences: the H60i PRO XT is 0c29 in OpenRGB and liquidctl and 0c30 in OpenLinkHub. OpenRGB's user says how many lights the fans have.
OpenRGB waits 5 ms after each report, OpenLinkHub 5 ms and 20 ms after a frame.
Chosen by this project and in no source: GAP, FPS, RELEASE, DESCRIPTOR (the 64 bytes without a report number are of the sources).
"""
from types import SimpleNamespace

RELEASE, INTERFACE, VERSION = "0100", 0, 0x01010F  # as STATE tells it
# A vendor page (FF00), input and output of 64 bytes, no report number.
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff00750895400901810209019102c0")
PRODUCTS = {24: ("0c18", "0c17"), 48: ("0c19",), 16: ("0c22", "0c20", "0c21", "0c29", "0c2d", "0c35", "0c36", "0c37", "0c40", "0c41")}
VARIANTS = "16", "48"
GAP, FPS = 10, 20
MARK = 2  # then comes the running number. So all reports of a frame begin alike, and there are SAME of them


def crc8(data):
    value = 0
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value << 1 ^ (7 if value & 0x80 else 0)) & 255
    return value


assert crc8(b"123456789") == 0xF4  # the published check value of CRC-8


def report(command, *data, number=1):
    body = bytes([number << 3 | command, *data]).ljust(62, b"\0")
    return "o", b"\0\x3f" + body + bytes([crc8(body)])


OPENING = [report(0, 0xFF)]  # liquidctl, get_status: it only asks. The answer's checksum is over all but its first byte (_send_command)
SETUP = {1: "0101ffffffffffffffffffffffffff7f7f7f7fff00ffffffff00ffffffff00ffffffff00ffffffff00ffffffff00" + "ff" * 15,
         2: bytes(range(0x28)).hex() + "ff" * 21,
         3: bytes(range(0x28, 0x50)).hex() + "ff" * 21}
RESTORED = {2: "0a01040705060708090a0b0001020304010a07040b0a09080706050403020100010a0704010a0908" + "ff" * 21,
        3: "0706050403020100" + "0c" * 32 + "ff" * 21,
        4: "0000ff004aff0094ff00dfff00ffaa00ff157f7f00fa0006db0032d70058f600769400b4" + "00" * 25,  # colors
        1: "0001ffffffffffffffffffffffffff7f7f7f7f7f092007000b00ffffffff00ffffffff00ffffffff00ffffffff00" + "ff" * 15}
assert all(len(table) == 122 for table in (*SETUP.values(), *RESTORED.values()))
READY = [report(command, *bytes.fromhex(table)) for command, table in SETUP.items()]
CLOSING = [report(command, *bytes.fromhex(table)) for command, table in RESTORED.items()]

# By hand, with the checksums from the table CRC_TABLE in OpenRGB's file: the first and the third to last message, and two lights 010203 and 040506.
assert READY[0][1].hex() == ("003f09" "0101ffffffffffffffffffffffffff7f7f7f7fff00ffffffff00ffffffff00ffffffff00ffffffff00ffffffff00ffffffffffffffffffffffffffffff" "65")
assert CLOSING[2][1].hex() == ("003f0c" "0000ff004aff0094ff00dfff00ffaa00ff157f7f00fa0006db0032d70058f600769400b400000000000000000000000000000000000000000000000000" "ff")
assert report(5, 3, 2, 1, 6, 5, 4)[1].hex() == "003f0d" "030201060504" + "00" * 55 + "c5"


def colors(rgb):
    """20 lights in a report as blue, green, red: command 4, 5, 6."""
    bgr = bytes(rgb[at + i] for at in range(0, len(rgb), 3) for i in (2, 1, 0))
    return [report(4 + at // 60, *bgr[at:at + 60]) for at in range(0, len(bgr), 60)]


def frame(rgb):
    """All reports for a whole frame."""
    return READY + colors(rgb)


def part(light, rgb):
    """The reports when only this light changed: all colors."""
    return colors(rgb)


def bare(way, r):
    """The same report as the first of all, if its checksum is right and its number is one."""
    right = way == "o" and len(r) == 65 and r[:2] == b"\0\x3f" and r[2] >> 3 and crc8(r[2:64]) == r[64]
    return report(r[2] & 7, *r[3:64])[1] if right else r


def numbered(reports):
    """1, 2, ... 31, 1, ..."""
    numbers = [r[2] >> 3 for r in reports]
    return all(0 < a and b == a % 31 + 1 for a, b in zip(numbers, numbers[1:]))


def cooling(command, pump, *fans):
    """liquidctl's message for two fans or one: (its mode, its duty in 255ths). _FAN_MODE_OFFSETS and so on count from the 14 as 0."""
    data = bytearray(b"\0\xff\5\xff\xff\xff\xff\xff".ljust(60, b"\0"))
    data[0x1D - 3], data[0x17 - 3] = 7, pump
    for at, (mode, duty) in zip((0x0B - 3, 0x11 - 3), fans):
        data[at], data[at + 5] = mode, duty
        if not mode:  # by temperature: seven pairs, here the last one seven times
            data[0x1B + (at > 8) * 14:0x29 + (at > 8) * 14] = [60, 255] * 7
    return report(command, 0x14, *data)


def cooled(command, speeds):
    """OpenLinkHub's message, deviceSpeedPacket: the fans, and the pump at 12."""
    data = bytearray(50)
    for i, speed in enumerate(speeds):
        data[i * 6], data[i * 6 + 5] = 2, speed
    data[12:15], data[17:19] = b"\1\xff\xff", b"\xff\7"
    return report(command, 0x14, 0, 0xFF, 5, *[0xFF] * 5, *data)


def changed(command, table, at, value):
    data = bytearray.fromhex(table)
    data[at] = value
    return report(command, *data)


def choose(variant=""):
    count = int(variant or 24)
    number, *same = PRODUCTS[count]
    globals().update(ID="1b1c:" + number, LIGHTS=count, SAME=-(-count // 20))
    globals().update(NEVER=never(), OTHERS=[(ID, RELEASE, 1), (ID, RELEASE, 2), (ID, RELEASE, 0, {"descriptor": DESCRIPTOR.replace(b"\x95\x40", b"\x95\x20")})] + [(other, RELEASE, 0) for other in (
        "1b1c:0c16", "1b1c:0c1a", "1b1c:0c23", "1b1c:0c28", "1b1c:0c2a", "1b1c:0c30", "1b1c:0c32", "1b1c:0c38", "1b1c:0c39", "1b1c:0c3f", "1b1c:0c42", "1e71:" + number)])
    globals().update(MORE=[SimpleNamespace(ID="1b1c:" + other, RELEASE=RELEASE, INTERFACE=0, DESCRIPTOR=DESCRIPTOR, ANSWERS=ANSWERS, OPENING=OPENING, VERSION=VERSION, LIGHTS=lights,
                                           frame=frame, CLOSING=CLOSING) for lights, others in PRODUCTS.items() for other in others if other != number])


# Every report is answered with the state, in the form of liquidctl's test_hydro_platinum.py: version 1.1.15 at 2 and 3, checksum over all but the first byte.
STATE = bytes(2) + bytes([0x11, 15, 0, 0, 0, 0xE5, 30]) + bytes(54)
ANSWERS = ["o 003f " + (STATE + bytes([crc8(STATE[1:])])).hex()]


# a wrong checksum, and a device that says back what it hears
STRANGERS = [(["o 003f " + (STATE + bytes([crc8(STATE[1:]) ^ 1])).hex()], OPENING), (["o 003f " + OPENING[0][1][1:].hex()], OPENING)]


def never():
    good = colors(bytes([9]) * (LIGHTS * 3))
    tables = [*SETUP.items(), *((command, table) for command, table in RESTORED.items() if command != 4)]
    last = good[-1][1]
    wrong = [
        # fans and pump, with all their checksums: quiet, balanced, extreme; fixed duty, by temperature
        *(cooling(0, pump, (2, duty), (2, duty)) for pump in (0, 1, 2) for duty in (0, 0x80, 0xFF)), cooling(0, 1, (0, 0), (0, 0)), cooling(0, 1, (4, 0), (4, 0)),
        *(cooling(3, 0xFF, (2, duty)) for duty in (0, 0x80, 0xFF)), cooling(3, 0xFF, (0, 0)), cooled(0, (0x80, 0x80)), cooled(3, (0x80,)), cooled(3, (0,)),
        report(0, 0x14), report(3, 0x14), report(3, 0x14, 0, 0xFF, 5), report(0, 0xFE), report(0, 0xFF, 1), report(0, 0xFF, *bytes(59), 1), report(0), report(3), report(1), report(2), report(7), report(7, 1),
        # tables that are not of the source, or stand under another command
        *(changed(command, table, at, value) for command, table in tables for at in (0, 1, 2, 19, 25, 39, 40, 60) for value in (0x14, 0x55, 0xFE)),
        *(report(other, *bytes.fromhex(table)) for command, table in tables for other in range(8) if other not in (command, 4)),
        *(report(command, *bytes.fromhex(table)[:60]) for command, table in tables), *(report(0, *r[3:64]) for _, r in READY),
        # lights that are not there
        *(report(command, 9) for command in range(4 + len(good), 8)), *(report(command) for command in range(4 + len(good), 8)),
        report(3 + len(good), *[9] * ((LIGHTS - 1) % 20 * 3 + 3), 1), report(4, *bytes(60), 1), report(3 + len(good), *bytes(60), 1),
        # number 0
        *(report(r[2] & 7, *r[3:64], number=0) for _, r in READY + good + CLOSING)]
    for _, r in (READY[0], good[0], CLOSING[0]):
        wrong += [("o", r[:64] + bytes([r[64] ^ 1])), ("o", r[:64] + b"\0"), ("o", r[:64]), ("o", r[1:]), ("o", r + b"\0"), ("o", b"\1" + r[1:]), ("o", b"\0\x3e" + r[2:]),
                  ("o", b"\0\0" + r[2:]), ("o", r[:2] + bytes([r[2] ^ 8]) + r[3:]), ("f", r), ("a", r)]
    return wrong + [("o", last[:20]), ("o", b""), ("o", b"\0"), ("o", bytes(65)), ("o", b"\0\x3f"), ("a", bytes(65)), ("f", bytes(65))]


def valid(way, r):
    """Whether the sources know such a report for a product with these lights, apart from the lists above."""
    if way != "o" or len(r) != 65 or r[:2] != b"\0\x3f" or not r[2] >> 3 or crc8(r[2:64]) != r[64]:
        return False
    command, data = r[2] & 7, r[3:64]
    if not command:
        return data == b"\xff" + bytes(60)
    if command in (1, 2, 3):
        return data.hex() in (SETUP[command], RESTORED[command])
    lights = min(20, LIGHTS - (command - 4) * 20) if command >= 4 else 0
    # the colors that OpenRGB sends at the end reach to light 12 and fit into all of these
    return lights > 0 and not any(data[lights * 3:])


choose()
