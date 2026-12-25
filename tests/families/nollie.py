"""What a Nollie or PrismRGB hub should get, written from the sources and not from native/nollie.c:

 default, "1", "8", "28", "L1"  the maker's plug-ins for SignalRGB: prism_Prism208.js, Nollie1.js, "Nollie8 v2.js", Nollie_28_12_1.2.js,
                "Nollie L1_1.2.js"
 "16", "32"     OpenRGB: NollieController.cpp (SendPacket), RGBController_Nollie.cpp (DeviceUpdateLEDs), NollieDevices.cpp
 "16os"         OpenNollie, for firmware 2.x: docs/PROTOCOL.md and opennollie/protocol.py
 compared with  Hypercolor: docs/specs/45-nollie-protocol-driver.md

Chosen by this project and in no source: the power limits (MA), black as the last frame, whole frames only, FPS, RELEASE, DESCRIPTOR.
"""
from fractions import Fraction

GRB, RGB = (1, 0, 2), (0, 1, 2)
FLAGS = {15: 1, 31: 2}  # these two channels end the lower and the upper half, so they are sent without lights too

# Output 1, output 2, ... as the maker numbers them -> channel in the report. NollieDevices.cpp: ch16, ch32; protocol.py: PORT_TO_CH.
CH16 = [19, 18, 17, 16, 24, 25, 26, 27, 20, 21, 22, 23, 31, 30, 29, 28]
CH32 = [5, 4, 3, 2, 1, 0, 15, 14, 26, 27, 28, 29, 30, 31, 8, 9, 19, 18, 17, 16, 7, 6, 25, 24, 23, 22, 21, 20, 13, 12, 11, 10]
CH16OS = [3, 2, 1, 0, 8, 9, 10, 11, 4, 5, 6, 7, 15, 14, 13, 12]

# MA: the most mA for one output and for the whole hub. A light takes 1 mA, and 20 more for each color at 255. The fuses are on
# nolliergb.com: 2 x 4 A in the Nollie 8, 15 A in the 16 and 32, and unknown for the rest. 2400: 80% of the 3 A of a usual plug.
# TOO_MANY: over the most lights of an output or of the hub in the plug-ins, or over the 4096 of the app. The dark lights alone reach
# no limit but that of the Nollie 1. MOST: the most lights of an output, where the hub is asked.
FORMS = {
    # The hub's limit dims.
    "": dict(ID="16d5:1f01", INTERFACE=0, OUTPUTS=[30, 0, 21, 1, 126, 22, 0, 60], ASK=(0xFC, 3), MOST=126, PARTS=6, ORDER=GRB, MA=(2000, 2000),
             NEIGHBOURS=["16d5:1f00", "16d5:1f02", "1532:1f01"]),
    # Its limit dims. FF after each frame as in OpenRGB, the one that drives 16d5:1f11.
    # Its plug-in (for 16d2:1f11) sends none, and Hypercolor only one at the end.
    "1": dict(ID="16d5:1f11", INTERFACE=0, OUTPUTS=[130], ASK=None, PARTS=30, ORDER=GRB, MA=(500, 500), TOO_MANY=[[500], [630], [631]],
              NEIGHBOURS=["16d5:1f10", "16d5:1f12", "1532:1f11"]),
    # The limit of output 3 dims, and the hub is below its own.
    "8": dict(ID="16d2:1f01", INTERFACE=0, OUTPUTS=[3, 0, 100, 0, 0, 22, 0, 8], ASK=(0xFC, 3), MOST=126, PARTS=6, ORDER=GRB, MA=(2000, 4000),
              NEIGHBOURS=["16d2:1f00", "16d2:1f02", "1532:1f01"]),
    # Nothing is dimmed.
    "28": dict(ID="16d2:1616", INTERFACE=2, OUTPUTS=[42, 0, 1, 0, 0, 21, 0, 0, 0, 0, 0, 5], ASK=None, PARTS=2, ORDER=RGB, MA=(2000, 2000),
               TOO_MANY=[[0] * 11 + [43]], NEIGHBOURS=["16d2:1614", "16d2:1619", "16d1:1616"]),  # 16d1 speaks another language, with a head of 5 bytes
    # The hub's limit dims. 80 to 88 and 40 are not commands here but lights of outputs 6 and 3, so these have few.
    "L1": dict(ID="16d2:1617", INTERFACE=2, OUTPUTS=[0, 13, 0, 525, 0, 1, 0, 22], ASK=None, PARTS=25, ORDER=RGB, MA=(2000, 2000),
               TOO_MANY=[[0] * 7 + [526], [525, 0, 0, 0, 0, 0, 0, 76]], NEIGHBOURS=["16d2:1614", "16d2:1619", "16d1:1617"]),
    # The limit of output 1 dims.
    "16": dict(ID="3061:4716", INTERFACE=0, OUTPUTS=[256, 0, 60, 0, 1, 120, 0, 0, 21, 0, 30, 0, 0, 17, 0, 99], ASK=None, PLACES=CH16, MA=(2400, 7500),
               TOO_MANY=[[0] * 15 + [257]], NEIGHBOURS=["3061:4715", "3061:4717", "1532:4716"]),
    # The limit of output 5 dims. Interface 1 of this one is a keyboard. 3a59 is firmware 3, which speaks over a serial port.
    "16os": dict(ID="16d5:2a16", INTERFACE=0, OUTPUTS=[40, 0, 1, 0, 256, 0, 0, 90, 0, 21, 0, 0, 77, 0, 0, 8], ASK=(0xF9, 8), MOST=256, PLACES=CH16OS,
                 MA=(2400, 7500), NEIGHBOURS=["16d5:2a15", "16d5:2a17", "3a59:2a16"]),
    # The hub's limit dims.
    "32": dict(ID="3061:4714", INTERFACE=0, OUTPUTS=[30, 0, 1, 60, 0, 24, 0, 16, 0, 12, 0, 0, 90, 45, 8, 0, 20, 20, 20, 20, 20, 20, 27, 27, 27, 27, 0, 0, 7, 0, 0, 33],
               ASK=None, PLACES=CH32, MA=(2400, 7500), TOO_MANY=[[257] + [0] * 31, [256] * 16 + [1] + [0] * 15],
               NEIGHBOURS=["3061:4713", "3061:4715", "1532:4714"]),
}
VARIANTS = tuple(FORMS)[1:]
VERSION, GAP, FPS, MARK = 0, 0, 30, 2


def choose(variant=""):
    """Switch this file to one of the forms."""
    for name in ("TOO_MANY", "STRANGERS", "BLIND"):  # the first only where the user says how many lights there are, the second only where the hub does
        globals().pop(name, None)
    globals().update({"PARTS": 0, "PLACES": None, "ORDER": GRB}, **FORMS[variant])
    size = 1024 if PLACES else 64
    if not ASK and not PLACES:  # no source asks these small hubs anything, and 64 bytes are what a boot loader has too
        globals()["BLIND"] = True
    globals().update(
        SIZE=size + 1,  # with the 0 in front that stands for "no report number"
        SHOW=not PLACES or ASK is not None,  # FF shows the frame. The big ones with the old firmware go by FLAGS instead
        RELEASE="0200",  # made up: no source looks at it
        LIGHTS=sum(OUTPUTS), TOLD=ASK is None,
        # Made up: a vendor page (FF00), input and output of 64 or 1024 bytes, no report number.
        DESCRIPTOR=bytes.fromhex("0600ff0901a101150026ff00750896") + size.to_bytes(2, "little") + bytes.fromhex("0901810209019102c0"))
    globals().update(OPENING=[] if TOLD else [report(*ASK)], ANSWERS=[] if TOLD else [f"o 00{bytes(ASK).hex()} {counts(OUTPUTS).hex()}"],
                     CLOSING=frame(bytes(LIGHTS * 3)), NEVER=never(),
                     OTHERS=[(ID, RELEASE, i) for i in range(4) if i != INTERFACE] + [(number, RELEASE, INTERFACE) for number in NEIGHBOURS])
    if not TOLD:  # one light too many, none at all, the most everywhere as from a hub that nobody told (PROTOCOL.md line 47), and cut in the last number
        said = [counts([*OUTPUTS[:-1], MOST + 1]), counts([0] * len(OUTPUTS)), counts([MOST] * len(OUTPUTS)), counts(OUTPUTS)[:len(OUTPUTS) * 2 - 1]]
        globals()["STRANGERS"] = [([f"o 00{bytes(ASK).hex()} {answer.hex()}"], OPENING) for answer in said]


def counts(outputs):
    """What the hub says about its lights: two bytes for each channel, the lower one first, and nothing in front.

    F9 08: PROTOCOL.md says so, and that it goes by channel and not by output. FC 03: the plug-ins read
    config[2i] * 256 + config[2i + 1], but config[0] is the report number: their version is config[2] and OpenNollie's is byte 1,
    their voltage starts at config[1] and OpenNollie's at byte 0. So they take byte 2i of the answer as the lower one, as in FE 03."""
    by_channel = [outputs[PLACES.index(channel)] for channel in range(len(PLACES))] if PLACES else outputs
    return b"".join(count.to_bytes(2, "little") for count in by_channel).ljust(SIZE - 1, b"\0")


def report(*data):
    return "o", bytes([0, *data]).ljust(SIZE, b"\0")


def frame(rgb):
    """All reports for a whole frame: RGB for each light of output 1, then of output 2, ..."""
    starts = [sum(OUTPUTS[:i]) for i in range(len(OUTPUTS))]
    limits = [(MA[0], count, sum(rgb[at * 3:(at + count) * 3])) for at, count in zip(starts, OUTPUTS)] + [(MA[1], LIGHTS, sum(rgb))]
    may, total = min((((ma - lights) * 255 // 20, total) for ma, lights, total in limits if total), key=lambda one: Fraction(*one), default=(0, 0))
    if total > may:  # the tightest limit dims the whole frame
        rgb = bytes(v * may // total for v in rgb)
    sent, at = [], 0
    for output, count in enumerate(OUTPUTS):
        colors = [rgb[i + c] for i in range(at, at + count * 3, 3) for c in ORDER]
        at += count * 3
        if not PLACES:
            sent += [report(output * PARTS + i // 63, *colors[i:i + 63]) for i in range(0, len(colors), 63)]
        elif SHOW:
            sent += [report(PLACES[output], 0, 0, 0, *colors)] * bool(count)
        elif count or PLACES[output] in FLAGS:
            sent.append(report(PLACES[output], FLAGS.get(PLACES[output], 0), count >> 8, count & 255, *colors))
    if PLACES:
        sent.sort(key=lambda one: one[1][1])  # by channel, as OpenRGB does. OpenNollie names no order
    return sent + [report(0xFF)] * SHOW


def part(light, rgb):
    """The reports when only this light changed: all of them."""
    return frame(rgb)


def after(way, r):
    """How many ms must pass after this report: OpenRGB waits after the two channels with a flag (NollieController.cpp lines 191 to 202)."""
    return 8 if not SHOW and r[1] in FLAGS else 0


def never():
    """What must not go out. Most of it would be stored in the hub."""
    good = next(r for _, r in frame(bytes([9]) * (LIGHTS * 3)) if any(r[5:]))
    wrong = [
        # effects of the hub itself, numbers of lights, MOS switch, settings
        (0xFE, 1), (0xFE, 1, 0), (0xFE, 1, 255, 0, 0), (0xFE, 2), (0xFE, 2, 0, 0, 0, 0, 0x64, 0x0A, 0, 1), (0xFE, 3), (0xFE, 3, 30, 0, 21, 0),
        (0x80,), (0x80, 1), (0x80, 0, 3, 255, 0, 0), (0x86, 0, 0, 30), (0x88,), (0x88, 0, 30, 0, 21),
        (0xFA, 1, 0), (0xFA, 1, 1), (0xFA, 8, 30, 0), (0xFA, 0x21), (0xFA, 0x22), (0xFA, 0x23), (0xF6, 2, 1), (0xF6, 4, 1), (0xF6, 0x16, 0xFF, 0xFF),
        (0xF8, 0, 0, 1, 0), (0xF3, 2), (0xF3, 3), (0xF2,),
        # flash and bootloader
        (0xF4, 1), (0xF4, 5, 0, 0, 1, 1, 0), (0xF4, 6), (0xFD,), (0x81,), (0x83,), (0x84,),
        # questions that nobody needs. FC 03 01 deletes a mark in firmware 2.x
        (0xFC,), (0xFC, 1), (0xFC, 2), (0xFC, 3, 1), (0xFC, 0x1A), (0xF9, 1), (0xF9, 8, 1), (0xF9, 9), (0xF5, 3), (0xF7, 0, 0, 1),
        # several channels in one report, which only Hypercolor describes
        (0x40, 0, 0, 2), (0x40, 16, 31, 2),
        (0xFF, 1), (0xFF, *bytes(SIZE - 3), 1)]
    wrong += [ask for ask in ((0xFC, 3), (0xF9, 8)) if ask != ASK] + [(0xFF,)] * (not SHOW)
    if PLACES:
        wrong += [(channel, 0, 0, 0) for channel in range(65) if channel not in PLACES]
        for channel, count in zip(PLACES, OUTPUTS):
            flag, high, low = (0, 0, 0) if SHOW else (FLAGS.get(channel, 0), count >> 8, count & 255)
            wrong += [(channel, flag ^ 1, high, low), (channel, flag ^ 2, high, low), (channel, 3, high, low), (channel, flag, high, low ^ 1), (channel, flag, high ^ 1, low),
                      (channel, flag, high, low, *bytes(count * 3), 1), (channel, flag, high, low, *bytes(SIZE - 6), 1)]
            wrong += [(channel, flag, high, low)] * (not count and (SHOW or not flag))
    else:
        wrong += [(number,) for number in range(len(OUTPUTS) * PARTS, 0xFF)]
        for output, count in enumerate(OUTPUTS):
            wrong += [(output * PARTS + i,) for i in range(PARTS) if i * 21 >= count]
            if count % 21:
                wrong += [(output * PARTS + count // 21, *bytes(count % 21 * 3), 1), (output * PARTS + count // 21, *bytes(62), 1)]
    return [report(*data) for data in wrong] + [
        ("o", b""), ("o", b"\0"), ("o", good[1:]), ("o", good[:-1]), ("o", good + b"\0"), ("o", good + good[1:]), ("o", good[:2]),
        ("o", good[:65] if PLACES else good.ljust(1025, b"\0")), ("o", good[:513].ljust(513, b"\0")), ("o", b"\1" + good[1:]), ("o", b"\xff" + good[1:]),
        ("f", good), ("f", bytes(SIZE)), ("a", bytes(SIZE)), ("f", bytes(9)), ("a", bytes(9))]


def valid(way, r):
    """Whether the sources know such a report for a hub with these lights, apart from the lists above."""
    if way != "o" or len(r) != (1025 if PLACES else 65) or r[0]:
        return False
    first = r[1]
    if first == 0xFF:
        return not any(r[2:]) and ID not in ("3061:4714", "3061:4716")
    if first in (0xF9, 0xFC):
        return (ID, first, r[2]) in (("16d5:1f01", 0xFC, 3), ("16d2:1f01", 0xFC, 3), ("16d5:2a16", 0xF9, 8)) and not any(r[3:])
    if not PLACES:
        output, piece = divmod(first, PARTS)
        left = OUTPUTS[output] - piece * 21 if output < len(OUTPUTS) else 0
        return left > 0 and not any(r[2 + left * 3:])
    if first not in PLACES:
        return False
    count = OUTPUTS[PLACES.index(first)]
    if any(r[5 + count * 3:]):
        return False
    if ID == "16d5:2a16":
        return count > 0 and not any(r[2:5])
    return (count > 0 or first in (15, 31)) and r[2] == (first == 15) + 2 * (first == 31) and r[3] * 256 + r[4] == count


choose()
