"""What a DRGB hub (DeepRGB, Airgoo, YICO and others) should get, written from the sources and not from native/drgb.c.

OpenRGB a4d6ce27, DRGBController: DRGBDevices.cpp (line 17 on: outputs, lights and version of each product), RGBController_DRGB.cpp DeviceUpdateLEDs (134: the four
versions), DRGBController.cpp SendPacket (185: version 4), SendPacketFS (218: the others), ...Detect.cpp (35 on: the vendors).
airgoo-led-driver, airgoo.py: update (204) and _send_packets (248), tested by its author on a 2486:3216.
FanControl.DRGB, Protocol.cs and docs/protocol.md, runtime-hold.md, zero-percent.md: what the same makers' hubs with fans take. All of it is in NEVER.

 version 4  1025 bytes: 100 + number of the report from 0, 99 + how many there are, the lights in this one as two bytes, 1020 bytes of data. The data of all reports
            in a row: 36 times two bytes for the lights of each output, then red, green, blue. So the first report has 316 lights and each further one 340.
 version 3  65 bytes: 60 BB and two bytes for the lights of each output; then the colors, 21 lights to a report: 100 + its number from 0, but 200 + its number for the last one.
 version 1  like version 3 with 46 BB, 71 + number, and 163 + number for the last one.
 version 2  65 bytes, each output by itself: number of the report from 1, how many, output from 0, BB, 20 lights.

Differences, and what stands here:
 OpenRGB counts the lights of an output in 8 bits (RGBController_DRGB.cpp 144, 180, 209, 243), so 256 are 0 and 300 are 44. The format has two bytes, and here they count.
 OpenRGB's last report of version 3 has 200 + number, which runs over 255 from the 57th on (1177 lights), though it allows 1800. Here no more than 56 are sent.
 airgoo.py puts 340 lights into a further report but counts 339 (50, 281). Its last report then says too many, and with 656 lights the second says 1 54, right by chance.
 airgoo.py: an output without lights must have a black one, or the hub ignores all (199). Its own text at 73 and its README say 0. OpenRGB sends 0. Tested only on version 4.
 OpenRGB sends 65 (hex) to every version so that the hub doesn't go back to its own light. In version 3 that is 100 + 1, a report of colors: lights 22 to 42 dark.
 The messages for fans are as long as the hub's descriptor says (protocol.md 30); here they are refused with 65 and with 1025 bytes.
Chosen by this project and in no source: the black light also for versions 3 and 1, no 65 but the frame again after 400 ms, only whole frames, nothing on opening and closing,
interface 0, the limits for all outputs together and the power limit (a black one for an empty output takes no part in it), GAP, FPS, RELEASE, DESCRIPTOR but for its output size.
"""
from fractions import Fraction
from types import SimpleNamespace

RELEASE, INTERFACE, TOLD, VERSION = "0100", 0, True, 0
OPENING, CLOSING, ANSWERS = [], [], []
GAP, FPS, AGAIN = 0, 20, 400
MA = 2400, 3600  # the most mA for one output and for the whole hub: 1 for a light and 20 more for each color at 255
# KIND: the version of the protocol, MOST: lights of an output, ALIKE: other products with as many outputs, and their versions.
FORMS = {
    # One report, not dimmed. CASES has more.
    "": dict(ID="2486:3216", KIND=4, MOST=256, OUTPUTS=[24, 0, 1, 40, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 24], TOO_MANY=[[257], [0] * 15 + [257], [257] * 16],
             ALIKE={"2486:3215": 4, "2023:1221": 3, "2023:1220": 2, "2023:1416": 1}),
    # Three reports. The hub's limit dims.
    "v4": dict(ID="2486:3608", KIND=4, MOST=512, OUTPUTS=[300, 0, 200, 1, 0, 0, 130, 60], TOO_MANY=[[513], [0] * 7 + [513], [513] * 8], ALIKE={"2486:3208": 4}),
    # The limit of output 1 dims. Too many in all: 1024 + 150 and three black ones are 1177, one more than 56 reports take.
    "v3": dict(ID="2023:1209", KIND=3, MOST=256, OUTPUTS=[150, 0, 8, 0, 1, 2, 3, 4], TOO_MANY=[[257], [0] * 7 + [257], [256] * 4 + [150], [256] * 8], ALIKE={"1368:6077": 3}),
    # Not dimmed.
    "v2": dict(ID="2023:1211", KIND=2, MOST=256, OUTPUTS=[41, 0, 20, 0, 1, 0], TOO_MANY=[[257], [0] * 5 + [257], [257] * 6], ALIKE={"2023:1215": 2}),
    # The hub's limit dims.
    "v1": dict(ID="2023:1412", KIND=1, MOST=60, OUTPUTS=[60, 60, 60, 0, 22, 0, 1, 0, 0, 0, 0, 33], TOO_MANY=[[61], [0] * 11 + [61], [61] * 12], ALIKE={}),
}
VARIANTS = tuple(FORMS)[1:]
STREAM = {3: (0x60, 100, 200), 1: (0x46, 71, 163)}  # what begins the numbers of lights, a report of colors, and the last one of these


def size(kind):
    return 1024 if kind == 4 else 64


def report(*data, kind=None):
    return "o", bytes([0, *data]).ljust(size(kind or KIND) + 1, b"\0")


def descriptor(out):
    """Made up but for the size of the output: a vendor page (FF00), input of 64 bytes, no report number."""
    return bytes.fromhex("0600ff0901a101150026ff00750895400901810296") + out.to_bytes(2, "little") + bytes.fromhex("09019102c0")


def dimmed(outputs, rgb):
    """The tightest limit dims the whole frame, as in nollie.py."""
    starts = [sum(outputs[:i]) for i in range(len(outputs))]
    limits = [(MA[0], count, sum(rgb[at * 3:(at + count) * 3])) for at, count in zip(starts, outputs)] + [(MA[1], sum(outputs), sum(rgb))]
    may, total = min((((ma - lights) * 255 // 20, total) for ma, lights, total in limits if total), key=lambda one: Fraction(*one), default=(0, 0))
    return bytes(v * may // total for v in rgb) if total > may else rgb


def counts(outputs):
    """Two bytes for each output, the higher one first; 1 for an output without lights."""
    return b"".join((count or 1).to_bytes(2, "big") for count in outputs)


def framed(kind, outputs):
    """All reports for a frame; it is always whole."""
    def frame(rgb):
        rgb, each = dimmed(outputs, rgb), []
        for count in outputs:
            each.append(rgb[:count * 3])
            rgb = rgb[count * 3:]
        if kind == 2:
            return [report(at // 60 + 1, (len(mine) + 59) // 60, output, 0xBB, *mine[at:at + 60], kind=2) for output, mine in enumerate(each) for at in range(0, len(mine), 60)]
        colors = b"".join(mine or bytes(3) for mine in each)  # black for an output without lights
        if kind == 4:
            data = counts(outputs).ljust(72, b"\0") + colors
            pieces = [data[at:at + 1020] for at in range(0, len(data), 1020)]
            lights = [(len(piece) - (0 if i else 72)) // 3 for i, piece in enumerate(pieces)]
            return [report(100 + i, 99 + len(pieces), *lights[i].to_bytes(2, "big"), *piece, kind=4) for i, piece in enumerate(pieces)]
        head, begin, last = STREAM[kind]
        pieces = [colors[at:at + 63] for at in range(0, len(colors), 63)]
        return [report(head, 0xBB, *counts(outputs), kind=kind)] + [report((last if i == len(pieces) - 1 else begin) + i, *piece, kind=kind) for i, piece in enumerate(pieces)]
    return frame


def part(light, rgb):
    """The reports when only this light changed: all of them."""
    return frame(rgb)


# By hand from the lines above. The first light is 010203, the last FEDCBA, all others are dark.
def shown(kind, outputs, light=0, color=bytes([1, 2, 3])):
    """With one more light in the middle, if asked for."""
    rgb = bytearray(sum(outputs) * 3)
    rgb[:3], rgb[-3:] = bytes([1, 2, 3]), bytes([0xFE, 0xDC, 0xBA])
    rgb[light * 3:light * 3 + 3] = color
    return [r.hex() for _, r in framed(kind, outputs)(bytes(rgb))]


# Two lights on B8 of the 3216: with 15 black ones 17 (11) in one report.
assert shown(4, [0] * 15 + [2]) == ["0064640011" + "0001" * 15 + "0002" + "00" * 40 + "000000" * 15 + "010203fedcba" + "00" * 897]
# 300 (012C) and 352 (0160) lights with 6 black ones between them: 658 are 316 (013C), 340 (0154) and 2. Light 310 is the first one of the second report.
assert shown(4, [300, 0, 0, 0, 0, 0, 0, 352], 310, bytes([0xAA, 0xBB, 0xCC])) == ["006466013c" + "012c" + "0001" * 6 + "0160" + "00" * 56 + "010203" + "00" * 945,
                                                               "0065660154aabbcc" + "00" * 1017, "0066660002000000fedcba" + "00" * 1014]
# 22 (16) lights on output 2, one black before and after them for each other one: 29 on 8 outputs, 33 on 12. The last report: 200 + 1 = C9, 163 + 1 = A4.
assert shown(3, [0, 22, 0, 0, 0, 0, 0, 0]) == ["0060bb00010016" + "0001" * 6 + "00" * 46, "0064000000010203" + "00" * 57, "00c9000000fedcba" + "00" * 57]
assert shown(1, [0, 22] + [0] * 10) == ["0046bb00010016" + "0001" * 10 + "00" * 38, "0047000000010203" + "00" * 57, "00a4000000fedcba" + "00" * 57]
assert shown(3, [1])[1][:4] == "00c8" and len(shown(3, [256] * 4 + [149, 0, 0, 0])) == 57 and shown(3, [256] * 4 + [149, 0, 0, 0])[-1][:4] == "00ff"  # 56 reports of colors
# 21 lights on output 2, and nothing for output 1.
assert shown(2, [0, 21]) == ["00010201bb010203" + "00" * 57, "00020201bbfedcba" + "00" * 57]
# And the limit: 100 white lights on an output may have (2400 - 100) * 255 / 20 = 29325 together, 200 on two (3600 - 200) * 255 / 20 = 43350: 97 and 72 for each color.
assert dimmed([100, 0], b"\xff" * 300) == bytes([97]) * 300 and dimmed([100, 100], b"\xff" * 600) == bytes([72]) * 600


def choose(variant=""):
    for name in ("CASES", "MORE", "BLIND"):
        globals().pop(name, None)
    globals().update(FORMS[variant])
    out = size(KIND)
    if out == 64:  # no source asks these hubs anything or names a page, and 64 bytes are the stranger's too
        globals()["BLIND"] = True
    globals().update(DESCRIPTOR=descriptor(out), LIGHTS=sum(OUTPUTS), frame=framed(KIND, OUTPUTS))
    globals().update(
        NEVER=never(),
        OTHERS=[(ID, RELEASE, i) for i in (1, 2)] + [(ID, RELEASE, 0, {"descriptor": descriptor(other)}) for other in (0, 63, 64, 65, 512, 1023, 1024, 1025) if other != out]
        # these rule fans: 3217, 3229 and 3232 by Protocol.cs line 16, the others by an F in their name in DRGBControllerDetect.cpp
        + [(number, RELEASE, 0) for number in ("2486:3217", "2486:3f16", "2023:1408", "2486:3229", "2486:3232")]
        # numbers close by, and the known ones of the other vendor
        + [(number, RELEASE, 0) for number in ("2486:3218", "2486:3609", "2486:1209", "2023:3216", "2023:3608", "2023:1213", "2023:1411", "1532" + ID[4:])])
    if ALIKE:
        globals()["MORE"] = [SimpleNamespace(ID=number, RELEASE=RELEASE, INTERFACE=0, DESCRIPTOR=descriptor(size(kind)), ANSWERS=ANSWERS, OPENING=OPENING, LIGHTS=LIGHTS,
                                             frame=framed(kind, OUTPUTS), CLOSING=CLOSING) for number, kind in ALIKE.items()]
    if variant:  # families_check.py can do cases only without a variant
        return
    # With the black ones 316, 317, 656 and 657 lights: where a further report begins. Then a limit of one output, of all, and ten reports.
    cases = [256, 46], [256, 47], [256, 256, 131], [256, 256, 132], [1] * 16, [0, 0, 120], [0] * 15 + [256], [256] * 12
    globals()["CASES"] = [dict(name=str(few), answers=ANSWERS, outputs=few + [0] * (16 - len(few)), lights=sum(few), opening=[], frame=framed(4, few + [0] * (16 - len(few))), closing=[])
                          for few in cases]


def never():
    ruled = [(mode, value) for mode, value in ((0, 0), (1, 0), (1, 100), (2, 40), (5, 80))]
    fans = [  # (after the report number) hello, reading, runtime (99), settings (F0), settings of the fans alone (CC), and FC, which the firmware treats like F0
        (2,), (2, 0, 1), (0x30, 0x33), (0x30, 0x33, 0xEE), (0x30, 0x33, 0xEE, 0, 10), (0x30,), (0x30, 0x33, 0), (0x30, 0x33, 0xFF), (0x33, 0x30, 0x99), (0x30, 0xBB), (0x33, 0xBB),
        *((0x30, 0x33, 0x99, 0, 0, *(0, 0, value) * count) for value in (0, 1, 40, 100) for count in (1, 8, 10, 16)),
        *((0x30, 0x33, command, 0, 0, *(0, mode, value) * count) for command in (0xF0, 0xCC, 0xFC) for mode, value in ruled for count in (1, 10, 16)),
        # 0 to 3 the hub's own light, 8 factory settings, 9 to 12 all fans
        *((0x30, 0x33, command, action, 0) for command in (0xF0, 0xCC, 0x99, 0xEE, 0xFC) for action in (0, 1, 2, 3, 8, 9, 10, 11, 12, 255))]
    others = [
        *([(0x65,), (0x65, 1), (0x64,)] if KIND != 3 else ()),  # for version 3 these are colors
        (), (0xFF,), (0xFF, 0xFF), (1,), (0xBB,), (0x60,), (0x46,), (0x60, 0xBB), (0x46, 0xBB), (0x60, 0xBB, 1), (0x46, 0xBB, 0, 0, 0, 1),
        (0x60, 0x33, 0x99), (0x46, 0x33, 0x99)]
    good = [r for _, r in frame(bytes([9]) * (LIGHTS * 3))]
    first, colored = good[0], good[-1]
    wrong = [r for data in fans + others for r in (report(*data), report(*data, kind=3 if KIND == 4 else 4))]
    # the languages of the other versions, and this one's reports for other numbers of lights
    wrong += [r for kind in (4, 3, 2, 1) if kind != KIND for r in framed(kind, OUTPUTS)(bytes([9]) * (LIGHTS * 3))[:4]]
    but = lambda r, **bytes_: ("o", bytes(bytes_.get(f"_{i}", v) for i, v in enumerate(r)))
    if KIND == 4:
        n = len(good)
        wrong += [but(first, _1=v) for v in (0, 99, 100 + n, 101 + n, 255)] + [but(first, _2=v) for v in (0, 98, 98 + n, 100 + n, 255)] + [but(first, _3=first[3] ^ 1), but(first, _4=first[4] - 1),
                  but(first, _4=first[4] + 1), but(first, _5=2), but(first, _6=first[6] + 1), but(first, _8=0), but(first, _76=1), but(first, _75=1), but(first, **{f"_{5 + 2 * len(OUTPUTS)}": 1})]
        wrong += [but(colored, _4=colored[4] + 1), but(colored, _3=2), but(colored, _1024=1), but(colored, **{f"_{5 + (0 if n > 1 else 72) + 3 * int.from_bytes(colored[3:5], 'big')}": 1})]
        wrong += [but(good[1], _4=83), but(good[1], _4=85), but(good[1], _4=0), but(good[1], _3=0)] if n > 1 else []
    elif KIND == 2:
        wrong += [but(first, _1=v) for v in (0, 4, 255)] + [but(first, _2=v) for v in (0, 1, 2, 4, 255)] + [but(first, _3=v) for v in (1, 2, 3, 5, 6, 255)] + [but(first, _4=v) for v in (0, 0x33, 0xBA, 0xFF)]
        wrong += [but(colored, _8=1), but(colored, _64=1), report(1, 0, 1, 0xBB), report(0, 0, 1, 0xBB), report(1, 1, 1, 0xBB, 0, 0, 0), report(1, 1, 5, 0xBB)]
    else:
        head, begin, last = STREAM[KIND]
        n = len(good) - 1
        wrong += [but(first, _1=v) for v in (0x45, 0x5F, 0x61, 0x33)] + [but(first, _2=v) for v in (0, 0x33, 0xBA)] + [
            but(first, _3=1), but(first, _4=first[4] + 1), but(first, _4=0), but(first, _64=1), but(first, **{f"_{3 + 2 * len(OUTPUTS)}": 1})]
        wrong += [but(colored, _1=v % 256) for v in (begin - 2, begin + n - 1, begin + n, last - 1, last, last + n - 2, last + n, 0, 255)] + [but(colored, _64=1), but(good[1], _1=last)]
    return wrong + [("o", first[:-1]), ("o", first + b"\0"), ("o", first[1:]), ("o", b"\1" + first[1:]), ("o", colored[:-1]), ("o", colored + b"\0"), ("o", b"\1" + colored[1:]),
                    ("o", first[:5]), ("o", b""), ("o", b"\0"), ("f", first), ("a", first), ("f", colored), ("a", colored), ("a", bytes(65)), ("a", bytes(1025))]


def valid(way, r):
    """Whether the sources know such a report for a hub with these lights, apart from the lists above."""
    if way != "o" or len(r) != size(KIND) + 1 or r[0]:
        return False
    if KIND == 2:
        count = OUTPUTS[r[3]] if r[3] < len(OUTPUTS) else 0
        left = count - (r[1] - 1) * 20
        return r[1] >= 1 and left > 0 and r[2] == (count + 19) // 20 and r[4] == 0xBB and not any(r[5 + 3 * min(left, 20):])
    lights, said = sum(count or 1 for count in OUTPUTS), counts(OUTPUTS)
    if KIND == 4:
        before = [0, *range(316, lights, 340)]  # the lights in the reports before each one
        number = r[1] - 100
        if not 0 <= number < len(before) or r[2] != 99 + len(before):
            return False
        here, start = min(lights - before[number], 340 if number else 316), 5 if number else 77
        return r[3:5] == here.to_bytes(2, "big") and (number > 0 or r[5:77] == said.ljust(72, b"\0")) and not any(r[start + 3 * here:])
    head, begin, last = STREAM[KIND]
    if r[1] == head:
        return r[2:] == (b"\xbb" + said).ljust(63, b"\0")
    final = (lights + 20) // 21 - 1
    return begin <= r[1] < begin + final or r[1] == last + final and not any(r[2 + 3 * (lights - final * 21):])


choose()
