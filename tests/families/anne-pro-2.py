"""What an Anne Pro 2 should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  AnnePro2Controller.cpp lines 46-123; RGBController_AnnePro2.cpp lines 47-111 (keys) and 188-217 (places without a light).
 annepro-web       preview-light-native-roundtrip.json, traced on a real 04d9:a293: 5 packets, 51 51 51 51 6 bytes of color, marks 80 to 84, "ff 02".
                   protocol.md "Lighting": 20 03 to the lights (41) is a preview, 20 02 to the keyboard (31) stays. device-registry.ts: the empty places.
 Annemone          annepro2.rs: 04d9:8008 and 8009 are the keyboard in its firmware update mode, with 02 01, 02 31, 02 32 and 02 43.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from types import SimpleNamespace

from families_common import GRID, cells, descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "04d9:a293", "", 1, GRID
DESCRIPTOR = descriptor(1, 0, ("i", 64, 0), ("o", 64, 0))  # page, usage and sizes of a real one, the bytes made up
OTHERS = [("04d9:8008", "", 1), ("04d9:8009", "", 1), ("04d9:8008", "", 0), ("04d9:8009", "", 0), ("04d9:a293", "", 0), ("04d9:a293", "", 2), ("04d9:a293", "", 3), ("04d9:a294", "", 1),
          ("3311:a293", "", 1), ("3311:a296", "", 1), ("04d9:a297", "", 1), ("1532:a293", "", 1),
          (ID, "", 1, {"descriptor": descriptor(1, 0, ("i", 64, 0), ("o", 32, 0))}), (ID, "", 1, {"descriptor": descriptor(1, 6, ("i", 64, 0), ("o", 64, 0))})]
VERSIONS = ("o", pad(65, [0, 0x7B, 0x12, 0x31, 0, 2, 0, 0, 0x7D, 1, 3]))  # annepro-web protocol.md, readFirmwareVersion: question and answer traced on a real a293
ANSWERS, OPENING, VERSION = ["o 007b12 7b121300080000" "7d0103240221020502"], [VERSIONS], 0  # it answers each packet, which OpenRGB does not wait for
GAP, FPS = 50, 4  # "ignoring commands when they're sent faster than 50ms apart"
MARK = 5  # the fifth byte counts the packets
ONCE = True  # the source repeats nothing
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
KEYS = r"""Esc 1 2 3 4 5 6 7 8 9 0 - = Bksp Tab Q W E R T Y U I O P [ ] \ Caps A S D F G H J K L ; ' Enter -- LShift -- Z X C V B N M , . / RShift --
LCtrl -- Win LAlt -- -- Space -- -- RAlt Fn Menu RCtrl --""".split()  # 70 places


def packet(number, packets=5, size=51, start=(0x20, 3, 0xFF, 2), to=0x41):
    """64 bytes with the report number, as OpenRGB writes them: 7B 10, to whom, how many packets and which, the length from `start` on."""
    return pad(64, [0, 0x7B, 0x10, to, packets << 4 | number, len(start) + size, 0, 0, 0x7D, *start])


COLORS = []
for number in range(5):
    size = min(51, 210 - number * 51)
    COLORS.append(("o", packet(number, size=size), rgb_at(13, 3, cells(KEYS)[number * 17:][:17])))
frame, part, valid = family(COLORS, also=[VERSIONS], whole=True)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
MORE = [SimpleNamespace(ID=number, **{name: globals()[name] for name in ("RELEASE", "INTERFACE", "LIGHTS", "DESCRIPTOR", "ANSWERS", "OPENING", "CLOSING", "frame")}) for number in ("04d9:a292", "3311:a297")]
NEVER = [
    *spoiled(VERSIONS),
    *(r for report in COLORS for r in spoiled(report[:2])), ("o", packet(5, size=51)), ("o", packet(5, 6)), ("o", packet(0, 6)), ("o", packet(4, size=51)), ("o", packet(3, size=6)),  # a sixth packet
    *(("o", packet(n, size=size, start=(0x20, 2, slot, 2), to=to)) for to in (0x31, 0x41) for slot in (0, 31, 255) for n, size in enumerate((51, 51, 51, 51, 6))),  # the lasting one
    *(("o", packet(0, 1, 0, (0x20, 4, count), 0x31)) for count in (0, 1, 14)), ("o", packet(0, 1, 0, (0x20, 3, 0xFF, 1, 0, 255, 0))), ("o", packet(0, 1, 0, (0x20, 2, 0, 1, 0, 255, 0), 0x31)),
    *(("o", packet(n, size=size, start=(0x20, 3, slot, 2))) for slot in (0, 1, 31, 254) for n, size in enumerate((51, 51, 51, 51, 6))),
    *(("o", packet(n, size=size, to=0x31)) for n, size in enumerate((51, 51, 51, 51, 6))), *(("o", packet(n, 4, size, (0x20, 0x11, 0xFF, 2))) for n, size in enumerate((51, 51, 51, 39))),  # the music mode
    # firmware: mode, write, flag, erase. Then questions, settings, key maps, macros, Bluetooth. With both kinds of heads, and also to the lights and Bluetooth.
    *(("o", bytes([*packet(0, 1, 0, start, to)[:2], kind, *packet(0, 1, 0, start, to)[3:]])) for kind in (0x10, 0x12) for to in (0x31, 0x41, 0x51) for start in (
        (2, 1, 2), (2, 1, 1), (2, 2), (2, 3), (2, 0x31, 0, 0x40, 0, 0), (2, 0x32, 2), (2, 0x43, 0, 0x40, 0, 0), (1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (1, 9), (1, 0x0D), (1, 0x0F, 0, 0), (1, 0x11),
        (0x10, 1, 0), (0x10, 2, 0), (0x10, 3, 1), (0x10, 5, 1), (0x10, 6, 1), (0x10, 7, 1), (0x20, 0x0D, 7), (0x20, 0x14, 7), (0x20, 0x15, 1), (0x20, 0x1A), (0x20, 0x1B, 255, 0x98, 0), (0x20, 0x1E),
        (0x20, 0x1F, 2), (0x21, 1, 0), (0x30, 3, 1), (0x30, 5, 0, 0, 0, 0), (0x30, 6), (0x30, 7), (0x30, 8), (0x30, 9), (0x30, 0x0A), (0x40, 5), (0x40, 0x30))),
    ("o", bytes.fromhex("007b1031100300007d020102")), ("o", bytes(64)), ("o", b""),  # starts the keyboard after an update
    # every byte that is no color, with another value: headers, places without a light, the end
    *(r for way, b, places in COLORS for at in range(64) if at not in places for r in [(way, b[:at] + bytes([b[at] ^ 1]) + b[at + 1:])] if not valid(*r))]
