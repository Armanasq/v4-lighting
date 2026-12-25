"""What a ViewSonic XG270QC monitor should get, written from OpenRGB (commit a4d6ce27) ViewSonicController: XG270QC/VS_XG270QC_Controller.cpp lines 70-110,
RGBController_XG270QC.cpp lines 140-167, ViewSonicControllerDetect.cpp line 63, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0543:a002", "0100", 0, 2  # below, behind
OTHERS = [("0543:a002", "0100", 1), ("0543:a004", "0100", 0), ("0416:5020", "0100", 0), ("0543:a003", "0100", 0), ("1532:a002", "0100", 0)]


def described(way="f", size=166):
    return descriptor(1, 0, (way, size, 2))  # made up from page 1, usage 0


DESCRIPTOR = described()
WRONG_SIZES = [described("f", 167), described("f", 165), described("o", 166)]
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
MARK = 2  # bytes in front of the first color
KEEPS = True  # the source marks this mode with "automatic save" (RGBController_XG270QC.cpp line 44)
COLORS = [("f", pad(167, [2, *[1, 0, 0, 0, 0, 0x0A, 0] * 2, 1]), rgb_at(2, 7, range(2)))]
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))


def changed(at, byte):
    base = bytearray(COLORS[0][1])
    base[at] = byte
    return "f", bytes(base)


NEVER = [*spoiled(COLORS[0][:2]), *(changed(at, mode) for at in (1, 8) for mode in (0, 2, 3, 6, 7, 9, 0x12, 0x13, 0x14)),
         *(("f", pad(167, [2, *[mode, 9, 9, 9, 0, 0x0A, 0] * 2, 1])) for mode in (0, 2, 6, 7, 9)), changed(15, 0), changed(15, 2), changed(16, 1), changed(166, 1),
         changed(5, 1), changed(6, 0), changed(7, 1), changed(13, 9), ("f", pad(167, [2])), ("f", COLORS[0][1][:32]), ("f", COLORS[0][1][:64])]
# other modes in one zone and in both, another end, bytes that never change, the lengths of the XG270QG
