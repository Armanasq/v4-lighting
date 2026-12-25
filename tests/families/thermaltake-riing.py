"""What a Thermaltake hub for Riing Plus fans (264a:1fa5 ... 1fb5) should get, written from the sources and not from native/thermaltake_riing.c.

 OpenRGB a4d6ce27  ThermaltakeRiingController.cpp: SendInit (lines 101 to 122), GetFirmwareVersion (47 to 72), SendRGB (124 to 163), SetChannelLEDs
                   (74 to 89: green, red, blue; output 1 is port 1); RGBController_ThermaltakeRiing.cpp: at most 20 lights (leds_max), Direct is
                   mode 18 with speed 0
 riing-rs          design 0002 and 0003, tested on a hub with firmware 2.0.3: the answers 33 50 02 00 03, 32 52 FC, FE 33 FC, and 33 FE to anything
                   while the hub is not initialized
 TTController      RiingPlusControllerProxy.cs: an answer without FC is a failure
 linux_thermaltake_riing  protocol.txt: the recorded report that HAND is made of, drivers.py: 32 53 saves

Differences: OpenRGB sends FE 33 at every start, riing-rs only after 33 FE, and that is what this project does.
TTController's products end at 1fb4, OpenRGB's at 1fb5.
Chosen by this project and in no source: one attempt to wake it, RELEASE, DESCRIPTOR (its 64 bytes without a report number are OpenRGB's), FPS,
nothing for an output without lights (OpenRGB sends it a report without colors), nothing at the end.
"""
from types import SimpleNamespace

ID, RELEASE, INTERFACE = "264a:1fa5", "0100", 0
OUTPUTS, TOLD = [12, 0, 20, 1, 9], True
LIGHTS = sum(OUTPUTS)
TOO_MANY = [[21, 0, 0, 0, 0], [0, 0, 0, 0, 21], [21] * 5]
OTHERS = [(ID, RELEASE, 1), ("264a:1fa4", RELEASE, 0), ("264a:1fb6", RELEASE, 0), ("1e71:1fa5", RELEASE, 0),
          ("264a:2260", RELEASE, 0), ("264a:232b", RELEASE, 0), ("264a:2135", RELEASE, 0), ("264a:2145", RELEASE, 0)]  # Riing Quad and Riing Trio
# A vendor page (FF00), input and output of 64 bytes, no report number.
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff007508954009018102090 19102c0".replace(" ", ""))
GAP, FPS = 0, 20
MA, WHITE = (2400, None), 255  # 80% of 3 A, as no source has a figure. 20 lights, the most on one port, take 20 * 61 = 1220 mA in white


def report(*data):
    return "o", bytes([0, *data]).ljust(65, b"\0")


def answer(starts, *data):
    return f"o 00{starts} {bytes(data).ljust(64, bytes(1)).hex()}"


ASK, WAKE = report(0x33, 0x50), report(0xFE, 0x33)
SAID = answer("3350", 0x33, 0x50, 2, 0, 3)
AWAKE = answer("fe33", 0xFE, 0x33, 0xFC)
ANSWERS = [SAID, answer("3252", 0x32, 0x52, 0xFC), AWAKE]
OPENING, CLOSING = [ASK], []
VERSION = 0x020003
ASLEEP = answer("3350", 0x33, 0xFE)
STRANGERS = [([ASLEEP, AWAKE], [ASK, WAKE, ASK]),                               # it stays asleep
             ([ASLEEP, answer("fe33", 0xFE, 0x33, 0xFE)], [ASK, WAKE])]         # it refuses to wake up
REFUSED = [([SAID, answer("3252", *said)], 1) for said in ((0x32, 0x52, 0xFE), (0x32, 0x52))]


def ports(outputs, rgb):
    """The report of each output, green first; None if it has no lights."""
    found, first = [], 0
    for port, count in enumerate(outputs, 1):
        grb = [rgb[first * 3 + i * 3 + c] for i in range(count) for c in (1, 0, 2)]
        found.append(report(0x32, 0x52, port, 0x18, *grb) if count else None)
        first += count
    return found


def framed(outputs):
    return lambda rgb: [r for r in ports(outputs, rgb) if r]


frame = framed(OUTPUTS)


def part(light, rgb):
    """The report of the output with this light."""
    return [ports(OUTPUTS, rgb)[next(i for i in range(5) if light < sum(OUTPUTS[:i + 1]))]]


# protocol.txt of linux_thermaltake_riing, recorded from a real program: twelve lights on port 3. Its 65th byte (73) is not of the report.
HAND = "32520318 00ff7f 00ffff 007fff 0000ff 7f00ff ff00ff ff007f ff0000 ff7f00 ffff00 7fff00 00ff00"
assert ports([0, 0, 12, 0, 0], bytes.fromhex("ff007f ff00ff 7f00ff 0000ff 007fff 00ffff 00ff7f 00ff00 7fff00 ffff00 ff7f00 ff0000"))[2] == (
    "o", bytes.fromhex("00" + HAND + "00" * 24))

# It lost its power: riing-rs (0002, "Not initialized, retries") wakes it and sends the colors again. Here it stays asleep, once with a right answer to that.
REFUSED += [([SAID, answer("3252", 0x33, 0xFE), *woken], [ports(OUTPUTS, colors)[0], WAKE, *again]) for colors in [bytes(v for i in range(LIGHTS) for v in (1 + i % 251, 1 + i * 7 % 241, 1 + (i // 251 * 50 + i * 13) % 239))]
            for woken, again in (([AWAKE], [ports(OUTPUTS, colors)[0]]), ([answer("fe33", 0xFE, 0x33, 0xFE)], []))]

CASES = [{"name": "the most", "answers": ANSWERS, "outputs": [20] * 5, "lights": 100, "opening": OPENING, "frame": framed([20] * 5), "closing": []},
         {"name": "only the last", "answers": ANSWERS, "outputs": [0, 0, 0, 0, 3], "lights": 3, "opening": OPENING, "frame": framed([0, 0, 0, 0, 3]), "closing": []}]
MORE = [SimpleNamespace(ID=number, RELEASE=RELEASE, INTERFACE=0, DESCRIPTOR=DESCRIPTOR, ANSWERS=ANSWERS, OPENING=OPENING, LIGHTS=LIGHTS, frame=frame, CLOSING=CLOSING)
        for number in ("264a:1fa6", "264a:1fb0", "264a:1fb5")]

NEVER = [
    *(report(0x32, 0x51, port, 1, speed) for port in range(1, 6) for speed in (0, 50, 100)), report(0x32, 0x51, 1, 2, 50), report(0x32, 0x51),  # fans
    *(report(0x33, 0x51, port) for port in range(6)),  # asks for their speed
    report(0x32, 0x53), report(0x32, 0x53, 1), report(0x32, 0x54), report(0x32, 0x50), report(0x32),  # 32 53 saves
    *(report(0x32, 0x52, 1, mode, 9, 9, 9) for mode in range(0x20) if mode != 0x18), report(0x32, 0x52, 1, 0x98), report(0x32, 0x52, 1, 0xFF),  # effects
    report(0x32, 0x52, 1, 0x24, 3, 1), report(0x32, 0x52, 1, 0x24), report(0x33, 0x50, 1), report(0x33, 0x52), report(0xFE, 0x33, 1), report(0xFE), report(0xFE, 0x34),
    report(0x32, 0x52, 0, 0x18, 1), report(0x32, 0x52, 6, 0x18, 1), report(0x32, 0x52, 255, 0x18, 1), report(0x32, 0x52, 0, 0x18), report(0x32, 0x52, 6, 0x18),
    report(0x32, 0x52, 2, 0x18), report(0x32, 0x52, 2, 0x18, 1), report(0x32, 0x52, 1, 0x18, *bytes(36), 1), report(0x32, 0x52, 4, 0x18, 1, 1, 1, 1),
    report(0x32, 0x52, 5, 0x18, *bytes(59), 1), report(0), report(0xFF),
    ("o", ASK[1][:64]), ("o", ASK[1] + b"\0"), ("o", ASK[1][1:]), ("o", b"\x01" + ASK[1][1:]), ("o", b""), ("o", b"\0"), ("o", ASK[1].ljust(193, b"\0")),
    ("f", ASK[1]), ("a", ASK[1]), ("a", bytes(65)), ("f", report(0x32, 0x52, 1, 0x18, 9)[1])]


def valid(way, r):
    """Whether the sources know such a report for a hub with these lights, apart from the lists above."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1:3] in (b"\x33\x50", b"\xfe\x33"):
        return not any(r[3:])
    return r[1:3] == b"\x32\x52" and 1 <= r[3] <= 5 and r[4] == 0x18 and OUTPUTS[r[3] - 1] > 0 and not any(r[5 + OUTPUTS[r[3] - 1] * 3:])
