"""What an MSI Clutch GM11 mouse should get, written from OpenRGB (commit a4d6ce27) MSIClutchGM11Controller.cpp SetMode and what it calls, .h lines 18 to 59,
MSIClutchControllerDetect.cpp, and not from the driver.

Mode 2 (steady) with brightness FF: six reports, five of them features of 8 bytes, whose last is FF minus the sum of the others. The palette in between has
eight colors: seven that stay as they are, and the eighth is the one to show. The source sends all six for every change, 5 ms after each."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0db0:0d11", "0100", 2, 1
OTHERS = [*(("0db0:0d11", "0100", i) for i in (0, 1, 3)), ("0db0:0d30", "0100", 2), ("0db0:0d12", "0100", 2), ("1532:0d11", "0100", 2)]


def described(feature=8, output=32, page=0xFF00, usage=0xFF00):
    return descriptor(page, usage, ("f", feature, 0), ("o", output, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described(feature=7), described(feature=64), described(output=64), described(output=31), described(page=0xFF01), described(usage=1)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 10  # the source's 5 ms, and a picture is six reports
KEEPS = True  # the source marks this mode with "automatic save"


def feature(*data):
    return "f", bytes([0, *data, *bytes(7 - len(data)), 0xFF - sum(data) & 255])


FIRST = [feature(3, 3, 0x0F, 0xF2, 0x40), feature(0x85, 2), feature(5, 2, 0, 0xFF), feature(0x10, 0, 0x18)]
PALETTE = pad(32, bytes.fromhex("00 ff0000 ffff00 00ff00 00ffff 0000ff ff00ff ffffff")) + b"\xd0"
COLORS = [("o", PALETTE, rgb_at(22, 3, [0]))]
LAST = [feature(5, 2, 8, 7)]
frame, part, valid = family(COLORS, FIRST, LAST, whole=True)
assert FIRST[0][1].hex() == "0003030ff2400000b8" and LAST[0][1].hex() == "0005020807000000e9"  # 3+3+0F+F2+40 = 147, FF-47 = B8; 5+2+8+7 = 16, FF-16 = E9
CLOSING = frame(soft(LIGHTS))  # no way back in the source


def changed(at, byte):
    return "o", PALETTE[:at] + bytes([byte]) + PALETTE[at + 1:]


NEVER = [*(wrong for report in FIRST + LAST + [COLORS[0][:2]] for wrong in spoiled(report)), *(feature(0x85, mode) for mode in range(256) if mode != 2),
         *(feature(5, mode, 0, 0xFF) for mode in range(256) if mode != 2), *(feature(5, 2, 8, value) for value in range(256) if value != 7), *(feature(5, 2, 0, value) for value in range(255)),
         *(feature(command) for command in range(256)), *(("f", r[:-1] + bytes([r[-1] ^ 1])) for _, r in FIRST + LAST), *(changed(at, 0x5A) for at in (*range(22), *range(25, 33)))]
# other effects, slots, brightnesses and commands, a wrong checksum, another palette
