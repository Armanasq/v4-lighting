"""What a Roccat Kone XP should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  RoccatController/RoccatKoneXPController/RoccatKoneXPController.cpp EnableDirect lines 153-170, SendDirect 259-290;
                   RGBController_RoccatKoneXP.cpp SetupZones: 9 left, 9 right, the wheel, the DPI button; RoccatControllerDetect.cpp 57, 443: interface 3, page
                   FF01 usage 1.
 Eruption          roccat_kone_xp.rs send_init_sequence 425-472, send_ctrl_report 203-277: the same 0E 06 01 01 00 FF and then the same 122 bytes of 0D, without the
                   174 bytes of report 6 (settings that stay) that OpenRGB sends before them (DeviceUpdateMode 256-276).

Left out by this project: both sources ask after 0E whether the mouse is ready (report 4 or 1).
By hand, first light 11 22 33: 0E 06 01 01 00 FF, then 0D 7A 11 22 33 FF FF FF, and 19 times 00 00 00 FF FF FF.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:2c8b", "0100", 3, 20
SIZES = ("f", 3, 4), ("f", 173, 6), ("f", 121, 0x0D), ("f", 5, 0x0E)
DESCRIPTOR = descriptor(0xFF01, 1, *SIZES)
OTHERS = [*((ID, RELEASE, n) for n in (0, 1, 2)), *((number, RELEASE, 3) for number in ("1e7d:2c8a", "1e7d:2c8c", "1e7d:2c8d", "10f5:2c8b", "1532:2c8b")),
          *((ID, RELEASE, 3, {"descriptor": wrong}) for wrong in (
              descriptor(0xFF02, 1, *SIZES), descriptor(0xFF01, 2, *SIZES), descriptor(0xFF01, 1, ("f", 10, 0x0D), SIZES[3]), descriptor(0xFF01, 1, SIZES[2], ("f", 6, 0x0E)),
              descriptor(0xFF01, 1, SIZES[2]), descriptor(0xFF01, 1, SIZES[3]), descriptor(0xFF01, 1, ("o", 121, 0x0D), ("o", 5, 0x0E))))]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project, as for the Kone Pro; Eruption sends to all its mice 24 times a second
MARK = 2
FIRST = [("f", bytes([0x0E, 6, 1, 1, 0, 255]))]  # direct lighting on
CLOSING = [("f", bytes([0x0E, 6, 1, 0, 0, 255]))]  # and off
BASE = bytes([0x0D, 0x7A]) + b"\0\0\0\xff\xff\xff" * 20
COLORS = [("f", BASE, rgb_at(2, 6, range(20)))]
frame, part, valid = family(COLORS, FIRST, also=CLOSING)
HAND = [("f", bytes.fromhex("0e06010100ff")), ("f", bytes.fromhex("0d7a112233ffffff" + "000000ffffff" * 19))]
LIT = pad(60, [0x11, 0x22, 0x33])
assert frame(LIT) == HAND and len(HAND[1][1]) == 122
PICTURES = [(LIT, HAND[1:])]
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(FIRST[0]), *spoiled(CLOSING[0]), ("f", pad(0xAE, [6, 0xAE, 0, 6, 6, 0x1F, 1])), ("f", pad(0xAE, [6, 0xAE])),
         *(("f", bytes(start)) for start in ([4, 0, 0x80, 0xFF], [4, 0, 0x90, 0], [0x0E, 6, 1, 2, 0, 255], [0x0E, 6, 2, 1, 0, 255], [0x0E, 6, 1, 1, 1, 255], [0x0E, 6, 1, 1, 0, 0], [0x0E, 5, 1, 1, 0, 255])),
         ("f", BASE[:1] + b"\x79" + BASE[2:]), *(("f", BASE[:at] + b"\xfe" + BASE[at + 1:]) for at in (5, 6, 7, 119, 121)), ("f", pad(122, [0x0D, 0x7A])),
         ("f", pad(11, [0x0D, 0x0B, 9, 9, 9])), ("a", bytes(4)), ("a", bytes([4, 0, 0, 0])), ("a", bytes([1, 0, 0, 0])), ("a", pad(0xAE, [6])), ("a", bytes([9]) + bytes(8))]
# stored settings, the choice of a profile, other switches, less brightness, no brightness, the Kone Pro's color, and questions
