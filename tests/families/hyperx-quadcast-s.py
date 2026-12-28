"""What a HyperX QuadCast S or DuoCast should get, written from OpenRGB (commit a4d6ce27), HyperXMicrophoneController.cpp lines 136 to 212, and not from the
driver. 04 53, 04 02, 04 23 and 08 with aa 55 at the end store colors in it and are never sent (lines 62 to 134)."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ALONE = True  # Linux makes no device file for this interface, see native/hid_keys.h
ID, RELEASE, INTERFACE, LIGHTS = "0951:171f", "0100", 0, 2
OTHERS = [(ID, RELEASE, n) for n in (1, 2, 3)] + [(some, RELEASE, 0) for some in ("0951:171e", "0951:16e5", "03f0:0d84", "03f0:09af", "1532:171f")]
DESCRIPTOR = descriptor(0xFF90, 0xFF00, ("f", 64, 0))
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0  # the source repeats the picture all the time, as it goes back by itself without
GAP, FPS, AGAIN = 15, 25, 30  # 15 ms after each report: the source
COLORS, APPLY = [("f", pad(65, [0, 0x81, 0, 0, 0, 0x81]), rgb_at(2, 4, [0, 1]))], ("f", pad(65, [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 1]))
MARK = 2
BLIND = True  # the source asks for nothing but number and interface, so another device with both can't be told from it
frame, part, valid = family(COLORS, commit=[APPLY], whole=True)
PICTURES = [(bytes.fromhex("112233445566"), [("f", bytes.fromhex("00 81112233 81445566") + bytes(56)), ("f", bytes.fromhex("00 04f2 000000000000 01") + bytes(55))])]  # by hand
NEVER = [*spoiled(APPLY), *spoiled(COLORS[0][:2]), ("f", pad(65, b"\0" + b"\x81\0\0\0" * 3)), ("f", pad(65, b"\0" + b"\x81\0\0\0" * 16)), ("f", pad(65, b"\0\x81")),
         *(("f", pad(65, start)) for start in ([0, 4, 0x53, 0, 0, 0, 0, 0, 1], [0, 4, 0x53], [0, 4, 2], [0, 4, 0x23, 0, 0, 0, 0, 0, 1], [0, 4, 0xF2], [0, 4, 0xF2, 0, 0, 0, 0, 0, 1, 1],
                                               [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 2], [0, 4, 0xF3, 0, 0, 0, 0, 0, 0, 1])), ("f", pad(60, [0, 8]) + bytes([0x28, 1, 0, 0xAA, 0x55]))]
