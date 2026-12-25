"""What a laptop keyboard with an ITE 8291 should get, written from the two programs named in native/ite8291.c and not from it."""
ID, RELEASE, INTERFACE, LIGHTS = "048d:6006", "0003", 1, 126
OTHERS = [("048d:6006", "0002", 1), ("048d:6006", "", 1), ("048d:6006", "0003", 0), ("048d:6005", "0003", 1), ("1532:6006", "0003", 1)]
# Made up: neither source gives the real one. A vendor page, 8 bytes feature and 64 bytes output.
DESCRIPTOR = bytes.fromhex("0603ff0901a101150026ff00750895080902b102954009039102c0")
# Version 1.2, and the effect wave (3) at speed 5, brightness 25, direction 1.
ANSWERS = ["f 0080 008001020000000000", "f 0088 008802030519000100"]
OPENING = [("f", bytes([0, 0x80]) + bytes(7)), ("a", bytes(9)), ("f", bytes([0, 0x88]) + bytes(7)), ("a", bytes(9))]
CLOSING = [("f", bytes([0, 8, 2, 3, 5, 25, 0, 1, 0]))]
VERSION = 0x0102
GAP, FPS = 1, 25  # ms between reports, frames in a second: chosen by this project, as neither source gives a limit


def frame(rgb):
    """All reports for a whole frame of 6 x 21 x RGB."""
    sent = [("f", bytes([0, 8, 2, 0x33, 0, 50, 0, 0, 0]))]  # enable_user_mode: control 2, effect 51, speed 0, brightness, 0, 0, save 0
    for row in range(6):
        colors = rgb[row * 63:][:63]
        sent += [("f", bytes([0, 0x16, 0, row, 0, 0, 0, 0, 0])), ("o", bytes(2) + colors[2::3] + colors[1::3] + colors[0::3])]
    return sent


def part(light, rgb):
    """The reports when only this light changed."""
    whole = frame(rgb)
    return whole[1 + light // 21 * 2:][:2]


def most(rgb, level):
    """The picture as it goes out when all keys together ask for more than the maker's program gives white (green 126 and blue 120 of 255)."""
    return frame(bytes(value * level // 255 for value in rgb))


# Written before the limit was built. 126 keys x (255 + 126 + 120) = 63126. White on all would be 126 x 765, so each color gets 63126 * 255 // 96390 = 167.
# With one key less the level is 168, and rows that did not change go out again, as the level did. All red, and white on 82 keys (62730), stay as they are.
WHITE, ONE_OFF, RED, SOME = bytes([255]) * 378, bytes([255]) * 375 + bytes(3), bytes([255, 0, 0]) * 126, bytes([255]) * 246 + bytes(132)
PICTURES = [(WHITE, most(WHITE, 167)[1:]), (ONE_OFF, most(ONE_OFF, 168)[1:]), (SOME, frame(SOME)[1:]), (RED, frame(RED)[1:])]
NEVER = [
    ("f", bytes([0, 8, 2, 0x33, 0, 50, 0, 0, 1])),  # save
    ("f", bytes([0, 8, 1, 0, 0, 0, 0, 0, 0])),      # off
    ("f", bytes([0, 9, 2, 50, 0, 0, 0, 0, 0])), ("f", bytes([0, 0x14, 0, 1, 255, 0, 0, 0, 0])), ("f", bytes([0, 0x12, 0, 0, 8, 0, 0, 0, 0])),
    ("f", bytes([0, 8, 2, 0x33, 0, 51, 0, 0, 0])), ("f", bytes([0, 0x16, 0, 6, 0, 0, 0, 0, 0])), ("o", bytes(64)), ("o", bytes(66)),
    ("o", bytes([1]) + bytes(64)), ("o", bytes([0, 1]) + bytes(63)), ("a", bytes(10)), ("f", bytes(9))]


def valid(way, r):
    """Whether the sources know such a report, apart from the driver's own list."""
    if way == "o":
        return len(r) == 65 and r[:2] == bytes(2)
    if len(r) != 9 or r[0]:
        return False
    return way == "a" or r[1] in (0x80, 0x88) and not any(r[2:]) or r[1] == 0x16 and r[2] == 0 and r[3] < 6 and not any(r[4:]) or (
        r[1] == 8 and r[2] == 2 and r[3] in (2, 3, 4, 5, 6, 9, 10, 14, 17, 51) and r[4] <= 10 and r[5] <= 50 and r[6] <= 8 and r[7] <= 4 and r[8] == 0)
