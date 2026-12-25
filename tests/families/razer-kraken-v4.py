"""What a Razer Kraken V4 (9 lights) or Kraken Kitty V3 Pro (those 9, then the ears as one) should get, by cable or by its wireless receiver, written from
OpenRGB (commit a4d6ce27) and not from the driver: RazerController/RazerKrakenV4Controller/RazerKrakenV4Controller.cpp: report number and wireless flag
lines 45-70, SetDirect 120-136, SetModeWave 149-158, the head 178-201, send 281-284; its .h: 10 bytes, 52 arguments, checksum, reserved = 64;
RazerDevices.cpp 8651-8812: transaction 60, 9 or 10 lights; RazerControllerDetect.cpp 442-445: interface 5, page FF14 usage 1.

The checksum is calculated only for reports that are read (razer_usb_receive 274-279), so 0 is sent there.
Left out by this project: SetBrightness after the wave (RGBController_RazerKrakenV4.cpp DeviceUpdateMode).
By hand, V4 by cable, first light 11 22 33: 02 00 60 00 00 00 20 0F 03 00, 00 00 00 00 08, 11 22 33, zeros up to 64. Wave: 02 00 60 00 00 00 05 00 00 00, C0 00 01 04, zeros.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

FORMS = {"": ("1532:056b", 9, 0), "wireless": ("1532:056c", 9, 0x80), "kitty": ("1532:0587", 10, 0), "kitty-wireless": ("1532:0588", 10, 0x80)}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE = "0100", 5
SIZES = ("o", 63, 2), ("i", 63, 2)
DESCRIPTOR = descriptor(0xFF14, 1, *SIZES)
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 9
ONCE = True  # never repeated
HANDS = {"": "0200600000002 00f0300 0000000008 112233", "wireless": "0200600000002 00f0380 0000000008 112233",
         "kitty": "0200600000002 30f0300 0000000009 112233", "kitty-wireless": "0200600000002 30f0380 0000000009 112233"}


def choose(variant=""):
    number, lights, flag = FORMS[variant]

    def out(size, group, command, *arguments, flag=flag, transaction=0x60):
        return "o", pad(64, [2, 0, transaction, 0, 0, 0, size, group, command, flag, *arguments])

    size, last = 5 + 3 * lights, lights - 1
    colors, closing = [(*out(size, 0x0F, 3, 0, 0, 0, 0, last), rgb_at(15, 3, range(lights)))], [out(5, 0, 0, 0xC0, 0, 1, 4)]
    frame, part, valid = family(colors, also=closing)
    first, hand = pad(lights * 3, [0x11, 0x22, 0x33]), [("o", pad(64, bytes.fromhex(HANDS[variant].replace(" ", ""))))]
    assert frame(first) == hand and closing == [("o", pad(64, bytes([2, 0, 0x60, 0, 0, 0, 5, 0, 0, flag, 0xC0, 0, 1, 4])))]
    good = frame(bytes([9]) * lights * 3)[0][1]
    checksum = 0
    for byte in good[:61]:
        checksum ^= byte
    globals().update(
        ID=number, LIGHTS=lights, COLORS=colors, CLOSING=closing, frame=frame, part=part, valid=valid, PICTURES=[(first, hand)],
        OTHERS=[*((number, RELEASE, n) for n in (0, 3, 4, 6)), *((some, RELEASE, 5) for some in (
            "1532:056a", "1532:056d", "1532:0586", "1532:0589", "1532:0549", "1532:0554", "1532:0560", "1b1c:056b")),
            *((number, RELEASE, 5, {"descriptor": wrong}) for wrong in (
                descriptor(0xFF00, 1, *SIZES), descriptor(0xFF14, 2, *SIZES), descriptor(0x0C, 1, *SIZES), descriptor(0xFF14, 1, ("o", 62, 2)), descriptor(0xFF14, 1, ("o", 64, 2)),
                descriptor(0xFF14, 1, ("f", 63, 2)), descriptor(0xFF14, 1, ("o", 63, 3))))],
        NEVER=[*spoiled(colors[0][:2]), *spoiled(closing[0]), ("o", good[:62] + bytes([checksum]) + b"\0"), ("o", good[:63] + b"\1"), ("o", good[:61] + b"\1" + bytes(2)),
               out(5, 0, 0, 0xC1, 0, 1, 0xFF), out(5, 0, 0, 0xC1, 0, 1, 0), *(out(5, 0, 0, 0xC0, 0, 1, mode) for mode in (0, 1, 2, 3, 5, 8, 0xFF)), out(5, 0, 0, 0xC0, 0, 0, 4),
               out(5, 0, 0, 0xC0, 1, 1, 4), out(4, 0, 0, 0), out(4, 0, 0, 2), out(5, 0, 0, 0xC0, 0, 1, 4, flag=flag ^ 0x80), out(5, 0, 0, 0xC0, 0, 1, 4, transaction=0x1F),
               out(size, 0x0F, 3, 0, 0, 0, 0, last, 9, flag=flag ^ 0x80), out(size, 0x0F, 3, 0, 0, 0, 0, last, 9, transaction=0x1F), out(size, 0x0F, 3, 0, 0, 0, 0, last ^ 1, 9),
               out(size, 0x0F, 3, 0, 0, 1, 0, last, 9), out(size, 0x0F, 3, 0, 0, 0, 1, last, 9), out(size, 0x0F, 3, 1, 0, 0, 0, last, 9), out(size + 3, 0x0F, 3, 0, 0, 0, 0, last, 9),
               out(size, 0x0F, 2, 0, 0, 0, 0, last, 9), out(size, 0x0F, 3, 0, 0, 0, 0, last, *[9] * (lights * 3 + 1)), out(6, 0x0F, 2, 1, 5, 1, 0, 0, 1), out(3, 0x0F, 4, 1, 0, 0xFF)])
# with a checksum, bytes behind the colors, brightness, other modes, serial number and version, the sister's wireless flag, an older device's transaction and
# number of lights, a second row, from the second light on, a light too many; effect and brightness of other Razer devices


choose()
KEEPS = "unknown"  # no source shows that it is not stored
