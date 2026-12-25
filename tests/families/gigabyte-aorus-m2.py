"""What a Gigabyte Aorus M2 should get, written from OpenRGB (commit a4d6ce27) and not from the driver: GigabyteAorusMouseController/
GigabyteAorusMouseController.cpp SendDirect lines 73-85; its .h 18-20: CD is direct, CC the mode of the hardware, 8 bytes; its Detect.cpp 20-45: interface 3,
page FF01 usage 1.

Left out by this project: the source sends CC 01 64 with the first color when direct is chosen (RGBController_GigabyteAorusMouse.cpp DeviceUpdateMode).
By hand, light 11 22 33: CD 00 11 22 33 00 00 00.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1044:7a40", "0100", 3, 1
SIZES = ("f", 7, 0xCC), ("f", 7, 0xCD)
DESCRIPTOR = descriptor(0xFF01, 1, *SIZES)
OTHERS = [*((ID, RELEASE, n) for n in (0, 1, 2)), *((number, RELEASE, 3) for number in ("1044:7a3f", "1044:7a41", "1044:7a42", "0414:7a40", "1532:7a40")),
          *((ID, RELEASE, 3, {"descriptor": wrong}) for wrong in (
              descriptor(0xFF02, 1, *SIZES), descriptor(0xFF01, 2, *SIZES), descriptor(0xFF01, 1, SIZES[0], ("f", 8, 0xCD)), descriptor(0xFF01, 1, SIZES[0], ("f", 6, 0xCD)),
              descriptor(0xFF01, 1, SIZES[0], ("o", 7, 0xCD)), descriptor(0xFF01, 1, SIZES[0])))]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 2
ONCE = True  # never repeated
COLORS = [("f", pad(8, [0xCD]), rgb_at(2, 3, [0]))]
frame, part, valid = family(COLORS)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: a soft white stays
HAND = [("f", bytes.fromhex("cd00112233000000"))]
assert frame(bytes([0x11, 0x22, 0x33])) == HAND
PICTURES = [(bytes([0x11, 0x22, 0x33]), HAND)]
NEVER = [*spoiled(COLORS[0][:2]), *(("f", bytes([0xCC, mode, 0x64, 9, 9, 9, 0x0B, 0])) for mode in range(6)), ("f", bytes([0xCC, 1, 0x64, 9, 9, 9, 0, 0])),
         *(("f", bytes(start)) for start in ([0xCD, 1, 9, 9, 9, 0, 0, 0], [0xCD, 0, 9, 9, 9, 1, 0, 0], [0xCD, 0, 9, 9, 9, 0, 1, 0], [0xCD, 0, 9, 9, 9, 0, 0, 1],
                                             [0, 0xCD, 0, 9, 9, 9, 0, 0], [0, 0xCD, 0, 9, 9, 9, 0, 0, 0], [0xCE, 0, 9, 9, 9, 0, 0, 0]))]
# the modes of the hardware, bytes around the color, no report number
KEEPS = "unknown"  # no source shows that it is not stored
