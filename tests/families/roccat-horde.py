"""What a Roccat Horde Aimo should get, written from OpenRGB (commit a4d6ce27) and recordings of the maker's program, not from the driver.

 OpenRGB       RoccatController/RoccatHordeAimoController/RoccatHordeAimoController.cpp: InitialPacket lines 31-42, once at the opening; SetColors 67-102: 18, the length 18 (24), FF FF,
               R G B of 6 lights, then the sum of the 22 bytes before, low byte first; feature reports. RGBController_RoccatHordeAimo.cpp only numbers the lights.
               RoccatControllerDetect.cpp 412: interface 1, page 0B usage 0.
 Issue 2028    horde-desc.pcapng: release 0101 and the four real descriptors; interface 1 declares report 18 with 23 bytes and report 13 with 7 behind the number, both as features.
               horde-red.pcapng: the maker's program sends the same 24 bytes 320 times, 0.11 s apart, 302 black and 18 red, and once 13 08 01, before the first red one.
 This project  13 08 01 only before the first picture, and when it is taken anew; the question for report 04, which both sources ask after each picture, is left out; a picture that
               stands still is sent once; 10 frames a second as the maker's program; a soft white at the end, since OpenRGB has no way back.

By hand. The head 18 18 FF FF is 18 + 18 + FF + FF = 30 + 1FE = 22E. Recorded, black: .. 2E 02. Recorded, all six FF 00 00: 22E + 6 x FF = 22E + 5FA = 828: .. 28 08.
 First light 11 22 33: 22E + 11 + 22 + 33 = 22E + 66 = 294: 18 18 FF FF 11 22 33, 15 times 00, 94 02.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS, VERSION, ANSWERS, OPENING = "1e7d:303e", "0101", 1, 6, 0, [], []
GAP, FPS, MARK, ONCE = 2, 10, 4, True  # GAP chosen by this project
KEEPS = "unknown"  # no source says whether it is stored
REAL = {interface: bytes.fromhex(found) for interface, found in {
    0: "05010906a101050719e029e71500250195087501810295087501810195057501050819012905910295017503910195067508150026a4000507190029a48100c0",
    1: "05010902a10185010901a1000509190129051500250195057501810295017503810105010930093116008026ff7f95027510810609381581257f950175088106050c0a38028106c0c0050c0901a101850219002a3c02"
       "1500263c02950175108100c005010980a10185201981298315002501950375018102950575018101c0050a0900a10185031900290015002500950475088101c0050b0900a10185041900290015002500950275"
       "08b10185059503b10185069594b1018507955eb10185089522b1018509950ab101850a9507b101850b9540b101850c9505b101850d9539b101850e96d107b101850f9507b1018510950fb10185119502b1018512950db1"
       "0185139507b10185149513b10185159502b1018516950fb101851795fcb10185189517b101851b960104b101851c9502b101c0",
    2: "05010907a101050719002991150026ff00750895188100c0",
    3: "0501090ea1018501050d0921a1000509090195017501150025018102050109379501750f550f651436f0f146100e16f0f126100e810609307510550d6513350046c05d150026ff7f8102093146b0368102050d094836b80b"
       "46b80b16b80b26b80b8103c0c0050e0901a1028502092016001026041095017510b1020921910209221737000100273700010095017520b10309231500257f750891020923b102092491020924b102092591020925b102"
       "092826ff7f7510b102c0"}.items()}
DESCRIPTOR = REAL[1]
assert bytes.fromhex("85189517b101") in DESCRIPTOR and bytes.fromhex("85139507b101") in DESCRIPTOR


def sealed(report):
    way, r = report
    return way, r[:22] + sum(r[:22]).to_bytes(2, "little") + r[24:]


def out(*start):
    """A color report with these bytes in front, zeros and the sum."""
    return sealed(("f", pad(24, start)))


FIRST = [("f", bytes([0x13, 8, 1, 0, 0, 0, 0, 0]))]
raw_frame, _, raw_valid = family([("f", pad(24, b"\x18\x18\xff\xff"), rgb_at(4, 3, range(6)))])


def frame(rgb):
    return [*FIRST, *map(sealed, raw_frame(rgb))]


def part(light, rgb):
    return frame(rgb)[1:]


def valid(way, r):
    r = bytes(r)
    return (way, r) in FIRST or len(r) == 24 and (way, r) == sealed((way, r)) and raw_valid(way, r[:22] + bytes(2))


HAND = "f", bytes.fromhex("1818ffff" "112233" "000000000000000000000000000000" "9402")
RED, BLACK = (("f", bytes.fromhex(recorded)) for recorded in ("1818ffff" + "ff0000" * 6 + "2808", "1818ffff" + "000000" * 6 + "2e02"))  # both as recorded
LIT = pad(18, b"\x11\x22\x33")
assert frame(LIT) == [("f", bytes.fromhex("1308010000000000")), HAND] and frame(b"\xff\0\0" * 6)[1] == RED and frame(bytes(18))[1] == BLACK
PICTURES = [(LIT, [HAND]), (b"\xff\0\0" * 6, [RED]), (bytes(18), [BLACK])]
CLOSING = frame(soft(LIGHTS))
OTHERS = [*((ID, RELEASE, n, {"descriptor": REAL[n]}) for n in (0, 2, 3)), *((ID, RELEASE, n) for n in (0, 2, 3)),
          *((number, RELEASE, 1) for number in ("1e7d:303d", "1e7d:303f", "1e7d:3098", "1e7d:307a", "1e7d:2cf1", "10f5:303e")),
          *((ID, RELEASE, 1, {"descriptor": wrong}) for wrong in (
              REAL[2], REAL[3], DESCRIPTOR.replace(bytes.fromhex("85189517"), bytes.fromhex("85189518")), DESCRIPTOR.replace(bytes.fromhex("85139507"), bytes.fromhex("85139506")),
              descriptor(0x0B, 0, ("o", 23, 0x18), ("o", 7, 0x13)), descriptor(0x0B, 0, ("f", 23, 0x18)), descriptor(0x0C, 1, ("f", 23, 0x18), ("f", 7, 0x13))))]
GOOD = out(0x18, 0x18, 0xFF, 0xFF, *[9] * 18)
NEVER = [*(one for some in (*FIRST, GOOD, HAND) for one in spoiled(some)), ("a", bytes(3)), ("a", bytes([4, 0, 0])), ("f", bytes([4, 0, 0])), ("f", bytes([4, 1, 0])),
         *(("f", GOOD[1][:22] + bytes(wrong)) for wrong in ((0, 0), (0xD0, 3), (2, 0xD0), (0xD1, 2), (0xD0, 0), (0x2F, 0xFD))),  # 22E + 12 x 9 = 2D0
         *(out(*head, *[9] * 18) for head in ((0x18, 0x17, 0xFF, 0xFF), (0x18, 0x18, 0, 0xFF), (0x18, 0x18, 0xFF, 0), (0x18, 0x18, 1, 0xFF), (0x18, 0, 0xFF, 0xFF), (0x18, 0x18, 0xFF, 0xFE))),
         *(("f", bytes([0x13, *rest])) for rest in ((8, 0, 0, 0, 0, 0, 0), (8, 2, 0, 0, 0, 0, 0), (7, 1, 0, 0, 0, 0, 0), (8, 1, 1, 0, 0, 0, 0), (8, 1, 0, 0, 0, 0, 1))),
         *(("f", pad(size + 1, [number, size + 1 & 255, 1])) for number, size in (  # the other feature reports of this interface: nobody says what they set
             (5, 3), (6, 148), (7, 94), (8, 34), (9, 10), (0x0A, 7), (0x0B, 64), (0x0C, 5), (0x0D, 57), (0x0E, 2001), (0x0F, 7), (0x10, 15), (0x11, 2), (0x12, 13), (0x14, 19), (0x15, 2),
             (0x16, 15), (0x17, 252), (0x1B, 1025), (0x1C, 2)))]
