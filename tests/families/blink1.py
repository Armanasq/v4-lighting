"""What a ThingM blink(1) mk2 and mk3 should get, written from the maker's document docs/blink1-hid-commands.md ("Fade to RGB"), the maker's own
USB descriptors of both, Linux drivers/hid/hid-led.c lines 229-251 and OpenRGB (commit a4d6ce27) ThingMController: BlinkController.cpp lines 64-85
and RGBController_BlinkController.cpp lines 67-119, and not from the driver."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "27b8:01ed", "0002", 0, 2  # number 1 is the top, 2 the bottom
OTHERS = [("27b8:01ed", "0002", 1), ("27b8:01ee", "0002", 0), ("27b8:01ec", "0002", 0), ("04d8:01ed", "0002", 0), ("1532:01ed", "0101", 0)]
# The real ones: hid_rpt01 in the mk2's usb_descriptors.c (release 0002) and MyHIDReportDescriptor in the mk3's descriptors.h (release 0101).
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff007508850195080900b20201c0")
MK3 = bytes.fromhex("06abff0a0020a101150026ff007508850195080900b2020175088502953c0900b20201c0")
WRONG_SIZES = [d.replace(bytes.fromhex("95080900b2"), bytes.fromhex(wrong)) for d in (DESCRIPTOR, MK3) for wrong in ("95090900b2", "95070900b2", "9508090092")]
# No source names a way back to "its own" light: on a computer it is dark until told. A soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
MARK, SAME = 2, 2  # the number of the light comes after its color
COLORS = [("f", pad(9, [1, ord("c"), 0, 0, 0, 0, 0, led]), rgb_at(2, 3, [led - 1])) for led in (1, 2)]
frame, part, valid = family(COLORS)
CLOSING = frame(soft(LIGHTS))
MORE = [SimpleNamespace(ID=ID, RELEASE="0101", INTERFACE=0, LIGHTS=2, DESCRIPTOR=MK3, VERSION=0, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)]


def command(letter, *data, size=9):
    return "f", pad(size, [1 if size == 9 else 2, ord(letter), *data])


NEVER = [
    *spoiled(COLORS[0][:2]), command("W", 0xBE, 0xEF, 0xCA, 0xFE), command("P", 255, 0, 0, 0, 50, 1), command("B", 1, 0, 15), command("B", 2),  # to its flash
    command("E", 1, 255), command("e", 1), command("l", 1), command("D", 1, 0, 200, 1, 0, 15), command("p", 1), command("p", 0), command("!"),
    command("c", 9, 9, 9, 0, 50, 1), command("c", 9, 9, 9, 0, 0, 0), command("c", 9, 9, 9, 0, 0, 3), command("c", 9, 9, 9, 0, 0, 1, 1),  # fades, no such light
    command("G", *b"oBoot", size=61), command("L", *b"ockBootload", size=61), command("F", 0, 65, size=61), command("U", size=61),  # bootloader, notes
    command("c", 9, 9, 9, 0, 0, 1, size=61)]
