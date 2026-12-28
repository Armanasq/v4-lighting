"""What a HyperX mouse mat should get: Fury Ultra ("" here), Pulsefire Mat ("pulsefire") and the Pulsefire Mat RGB XL with two lights ("xl"). Written from
OpenRGB (commit a4d6ce27), HyperXMousematController.cpp lines 62 to 144, its detector (interfaces, pages, lights) and its RGBController, and not from the
driver. OpenRGB takes 32 colors from a list of 20 or 2, so what it sends for the others is whatever stands behind that list. Here they are dark."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ALONE = True  # Linux makes no device file for this interface, see native/hid_keys.h
RELEASE, DESCRIPTOR = "0100", descriptor(0xFF90, 0xFF00, ("f", 64, 0))
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0  # the source repeats the picture all the time, as it goes back by itself without
GAP, FPS, AGAIN = 1, 25, 30
MARK = 10
# BLIND: OpenRGB asks for nothing but number and interface of the Fury Ultra, so another device with both can't be told from it
FORMS = {"": ("0951:1705", 0, 20), "pulsefire": ("03f0:0f8d", 1, 20), "xl": ("0951:1741", 1, 2)}
VARIANTS = tuple(FORMS)[1:]
FIRST = ("f", pad(65, [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 2]))


def choose(variant=""):
    number, interface, count = FORMS[variant]
    lights = [i if i < count else None for i in range(32)]
    colors = [("f", pad(65, b"\0" + b"\x81\0\0\0" * 16), rgb_at(2, 4, lights[first:][:16])) for first in (0, 16)]
    frame, part, valid = family(colors, [FIRST], whole=True)
    globals().update(BLIND=not interface, ID=number, INTERFACE=interface, LIGHTS=count, frame=frame, part=part, valid=valid,
                     OTHERS=[(number, RELEASE, 1 - interface), (number, RELEASE, 2), *((some, RELEASE, interface) for some in ("0951:1706", "03f0:0f8c", "0951:1742", "1532" + number[4:]))],
                     NEVER=[*spoiled(FIRST), *spoiled(colors[0][:2]), ("f", pad(65, b"\0" + b"\x81\0\0\0" * 15)), ("f", bytes(62) + b"\x09\0\0"), *[("f", colors[1][1][:62] + b"\x09\0\0")] * (count < 16),
                            *(("f", pad(65, start)) for start in ([0, 4, 0xF2], [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 1], [0, 4, 0x53], [0, 4, 2], [0, 4, 0x23]))])
    # 15 colors, a light behind the last one, if the first report has not all 16; the keyboards' and the microphones' numbers; what stores colors in the microphones


choose()
