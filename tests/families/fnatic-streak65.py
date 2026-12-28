"""What a Fnatic Streak65 should get, written from OpenRGB (commit a4d6ce27), FnaticStreakController: FnaticStreakController.cpp SendRGBToDevice and
SendRequest, its detector (interface 1), and not from the driver.

The source writes 64 bytes: 0F 15, five zeros, 0F 03, sixteen FF and one color. That is what SendRequest makes for the other two: command 0F, length 15
in three bytes, offset 0 in three, then the message 0F 03 .. of 21 bytes. So these are 64 bytes without a report number, and one color for all keys.

Chosen by this project: 0 in front, as this keyboard's reports have no number, like those of the others. It goes on every half second, as for them."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, spoiled

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "2f0e:0105", "", 1, 1, 0
DESCRIPTOR = descriptor(0xFF00, 1, ("i", 64, 0), ("o", 64, 0))  # made up, apart from the size: the source asks for no page
WRONG_SIZES = [descriptor(0xFF00, 1, ("o", 63, 0)), descriptor(0xFF00, 1, ("o", 63, 0x0F))]
OTHERS = [(ID, "", 0), (ID, "", 2), ("2f0e:0103", "", 1), ("1532:0105", "", 1)]
ANSWERS, OPENING, CLOSING = [], [], []  # the others go back to their own effect by themselves, see fnatic-streak.py
BLIND = True  # the source reads nothing
GAP, FPS, MARK, AGAIN = 2, 20, 26, 500


def frame(rgb):
    message = bytes([0x0F, 3, *[0xFF] * 16, *rgb])
    return [("o", bytes([0, 0x0F, *len(message).to_bytes(3, "little"), 0, 0, 0, *message]).ljust(65, b"\0"))]


def part(_, rgb):
    return frame(rgb)


def valid(way, r):
    return (way, bytes(r)) == frame(r[26:29])[0]


GOOD = frame(b"\1\2\3")[0]
NEVER = [*spoiled(GOOD), *(("o", GOOD[1][:at] + bytes([GOOD[1][at] ^ 1]) + GOOD[1][at + 1:]) for at in range(65) if at not in (26, 27, 28)), ("o", GOOD[1][1:]), ("o", bytes(65)),
         *(("o", bytes([0, command, 1, 0, 0, 0, 0, 0, command]).ljust(65, b"\0")) for command in range(256) if command != 0x0F)]  # profiles, effects, store
