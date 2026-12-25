"""What a Corsair Void Pro should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  CorsairVoidController/CorsairVoidController.cpp: SetLightingControl lines 61-71, SetColors 73-113, back to the firmware 24-33.
                   CorsairVoidController.h: numbers and sizes 137-164, once a second 142-147. CorsairVoidControllerDetect.cpp: page FFC5 usage 1
                   (34-35), the four numbers (25-28); no interface.
 HeadsetControl    corsair_void_rich.hpp: interface 3 for page FFC5 (63-64); C8 with 3 bytes 0 or 1 (230, 263); C9, CA and CB 01 05 as in NEVER.

By hand, left 11 22 33, right black: C8 01 00, then CB 06 1C 11 16 22 17 33 1D 00 18 00 19 00 and six zeros.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1b1c:0a14", "0100", 3, 2
SIZES = ("o", 2, 0xC8), ("o", 19, 0xCB), ("o", 1, 0xC9), ("i", 4, 0x64)  # C8 and CB as long as the source sends them; the others made up
DESCRIPTOR = descriptor(0xFFC5, 1, *SIZES)
OTHERS = [*((ID, RELEASE, n) for n in (0, 1, 2, 4)), *((number, RELEASE, 3) for number in ("1b1c:0a13", "1b1c:0a15", "1b1c:0a16", "1b1c:0a38", "1b1c:0a55", "1532:0a14")),
          *((ID, RELEASE, 3, {"descriptor": wrong}) for wrong in (
              descriptor(0xFF00, 1, *SIZES), descriptor(0xFFC5, 2, *SIZES), descriptor(0xFFC5, 1, ("o", 63, 0xC8), SIZES[1]),
              descriptor(0xFFC5, 1, SIZES[0], ("o", 18, 0xCB)), descriptor(0xFFC5, 1, SIZES[0]), descriptor(0xFFC5, 1, ("f", 2, 0xC8), ("f", 19, 0xCB))))]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
AGAIN = 1000  # ms, the source's
MARK = 2
HOST, CLOSING = [("o", bytes([0xC8, 1, 0]))], [("o", bytes([0xC8, 0, 0]))]
BASE = pad(20, [0xCB, 6, 0x1C, 0, 0x16, 0, 0x17, 0, 0x1D, 0, 0x18, 0, 0x19, 0])  # the register, then its value
COLORS = [("o", BASE, {3 + 2 * i: i for i in range(6)})]
frame, part, valid = family(COLORS, HOST, also=CLOSING)
HAND = [("o", bytes.fromhex("c80100")), ("o", bytes.fromhex("cb061c11162217331d001800190000000000 0000"))]
assert frame(bytes([0x11, 0x22, 0x33, 0, 0, 0])) == HAND
PICTURES = [(bytes([0x11, 0x22, 0x33, 0, 0, 0]), HAND[1:])]
MORE = [SimpleNamespace(ID=number, RELEASE=RELEASE, INTERFACE=3, LIGHTS=2, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)
        for number in ("1b1c:0a1a", "1b1c:0a17", "1b1c:0a1d")]
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(HOST[0]), *spoiled(CLOSING[0]), *(("o", bytes(start)) for start in ([0xC8, 2, 0], [0xC8, 1, 1], [0xC8, 0, 1], [0xC9, 0x64], [0xC9, 0x65])),
         *(("o", pad(20, start)) for start in ([0xCB, 1, 5, 0x30], [0xCB, 1, 5, 0xFF], [0xCB, 1, 4, 0xFF], [0xCB, 5, *BASE[2:12]], [0xCB, 7, *BASE[2:14]], [0xCB, 6, *BASE[2:14], 5, 0xFF], [0xCB])),
         ("o", BASE[:2] + b"\x16" + BASE[3:]), ("o", BASE[:8] + b"\x1e" + BASE[9:]), ("o", BASE[:19] + b"\1"), ("o", bytes([0xCA, 2, 1])), ("o", bytes([0xCA, 2, 1, 0, 0])),
         ("f", pad(64, [0xFF, 0x0B, 0, 0xFF, 4, 0x0E, 0xFF, 5, 1, 4, 0, 220]))]
# other control, battery and mode questions, the outputs of the light chip, wrong counts and registers, a sound, the microphone in the ear
