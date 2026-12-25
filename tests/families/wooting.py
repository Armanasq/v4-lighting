"""What a Wooting keyboard should get, written from the maker's own SDK and not from native/wooting.c.

 wooting-rgb-sdk b969abe7  wooting-usb.c: wooting_usb_send_feature_buff (commands), wooting_usb_send_buffer_v2 and _v3 (colors), walk_hid_devices (the usage
                           page 1337 or FF55 and the first 95 or 96 in the descriptor say which form), the set_meta_ functions (rows and columns),
                           wooting_usb_read_response_timeout (answers). wooting-usb.h: 6 x 21 places, commands 11, 32 and 33. wooting-rgb-sdk.c: encodeColor.
 OpenRGB a4d6ce27          WootingKeyboardController: the same colors for v2, always long. Its v3 sends report 4 with 2046 bytes and commands with
                           report 0 and D0. The SDK sends report 5 with 2047 bytes and commands with report 1 and D1: the SDK is right.

Colors are 16 bits (5 red, 6 green, 5 blue), the lower byte first. A row is always 21 places wide, and what the model doesn't have stays 0.
Chosen by this project and in neither source: interface 2, GAP, FPS, whole frames only, the command 33 only with the first frame, and the command 32 at the
opening. The SDK calls it for every model that it knows (wooting_rgb_reset_rgb), and its header says that it restores the keyboard's own colors. After a program that
died the A1 to A3 and Mode keys do nothing until that or a replug (wooting-rgb-sdk issue 14).
Moving pictures only with the usage page FF55: OpenRGB's detector says that firmware from 2.12 on has it, and 2.5.9 hangs under them (wooting-rgb-sdk issue 48).
RELEASE is unknown. The SDK throws the answers away, so what stands in them is made up; their sizes are the SDK's.

fake_hid.c can't yet say something to read() after a FEATURE report, which is what these keyboards do. The lines "r STARTS REPLY" in ANSWERS mean: after a
feature report that starts so, REPLY can be read. All of them that fit count, in their order: a small v2 answer comes in four pieces.
"""
LONG, SMALL, V3 = 256, 64, 2046  # bytes behind the report number
# The last digit of a number is 0, 1 or 2 and says which gamepad the keyboard plays.
FORMS = {
    "": dict(ID="31e3:1220", ROWS=6, COLUMNS=21, SIZE=LONG),       # Two HE
    "small": dict(ID="31e3:1311", ROWS=6, COLUMNS=14, SIZE=SMALL),  # 60HE (ARM)
    "v3": dict(ID="31e3:1402", ROWS=6, COLUMNS=17, SIZE=V3),       # 80HE
    "uwu": dict(ID="31e3:1510", ROWS=5, COLUMNS=7, SIZE=SMALL),    # UwU RGB
}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE, VERSION, GAP, FPS = "", 2, 0, 1, 30
KEEPS = "unknown"  # no source shows that it is not stored


def described(size):
    """Made up: usage page, usage 1, input and output as the SDK sends them, 7 bytes feature. The first 95 or 96 is the one for the output's size."""
    if size == V3:
        reports = "8501 7508 9507 0901 b102 8504 96fd00 0901 8102 8505 96fe07 0901 8102 0901 9102"
        return bytes.fromhex("0655ff0901a101150026ff00" + reports + "c0")
    return bytes.fromhex("0637130901a101150026ff007508" + ("9540" if size == SMALL else "960001") + "09018102 0901 9102 9507 0901 b102c0")


def command(number):
    return "f", bytes([1, 0xD1, 0xDA, number, 0, 0, 0, 0] if SIZE == V3 else [0, 0xD0, 0xDA, number, 0, 0, 0, 0])


def answers():
    found = []
    for number in (33, 32):
        way, asked = command(number)
        said = bytes([0xD1 if SIZE == V3 else 0xD0, 0xDA, number, 0x88])
        pieces = [b"\x04" + said.ljust(253, b"\0")] if SIZE == V3 else [said.ljust(LONG, b"\0")[i:i + SIZE] for i in range(0, LONG, SIZE)]
        found += [f"r {asked.hex()} {piece.hex()}" for piece in pieces]
    return found


def color16(red, green, blue):
    return (red >> 3 << 11 | green >> 2 << 5 | blue >> 3).to_bytes(2, "little")


def split(body):
    """The 256 or 2046 bytes as they go out: whole, or in 4 pieces of 64."""
    if SIZE == V3:
        return [("o", b"\x05" + body.ljust(V3, b"\0"))]
    body = body.ljust(LONG, b"\0")
    return [("o", b"\0" + body[i:i + SIZE]) for i in range(0, LONG, SIZE)]


def colors(rgb):
    rows = [b"".join(color16(*rgb[(row * COLUMNS + column) * 3:][:3]) for column in range(COLUMNS)).ljust(42, b"\0") for row in range(ROWS)]
    return split(bytes([0xD1 if SIZE == V3 else 0xD0, 0xDA, 11]) + b"".join(rows))


def frame(rgb):
    """All reports for the first frame: "color init", then all colors."""
    return [command(33)] + colors(rgb)


def part(light, rgb):
    """The reports when only this light changed: all colors."""
    return colors(rgb)


def choose(variant=""):
    """Switch this file to one of the forms."""
    globals().update(FORMS[variant])
    globals().update(
        LIGHTS=ROWS * COLUMNS, DESCRIPTOR=described(SIZE), ANSWERS=answers(), OPENING=[command(32)], CLOSING=[command(32)], STILL_ONLY=SIZE != V3,  # 32: the colors of the keyboard itself
        # 1500 is the UwU without RGB, 03eb the first firmware with another protocol, and no keyboard ends in 3
        OTHERS=[(ID, RELEASE, i) for i in (0, 1, 3)] + [(number, RELEASE, 2) for number in (
            ID[:-1] + "3", ID[:-1] + "f", "31e3:1500", "31e3:1501", "31e3:1330", "31e3:1520", "03eb:ff01", "03eb:ff02", "1532:" + ID[5:])])
    # Every place that the model has, as the bytes of the whole message: 3 in front, rows of 42.
    globals()["PLACES"] = {3 + row * 42 + i for row in range(ROWS) for i in range(COLUMNS * 2)}
    globals()["NEVER"] = never()
    globals().pop("PICTURES", None)
    if variant == "small":
        globals()["PICTURES"] = pictures()


def pictures():
    """Two colors that would let the second and the fourth small packet begin with d0 da, like a command: the second light gets a 32nd more blue there."""
    rgb, sure = bytearray(LIGHTS * 3), bytearray(LIGHTS * 3)
    for place in (30, 94):  # the color of which the packet before has the first byte
        light = place // 21 * COLUMNS + place % 21
        rgb[light * 3:light * 3 + 6] = 0xD0, 0, 0, 0, 24, 208
        sure[light * 3:light * 3 + 6] = 0xD0, 0, 0, 0, 24, 216
    plain, sent = colors(rgb), colors(sure)
    assert [r[1:3] == b"\xd0\xda" for _, r in plain] == [True, True, False, True] and [r[1:3] == b"\xd0\xda" for _, r in sent] == [True, False, False, False]
    return [(bytes(rgb), sent)]


def never():
    """What must not go out."""
    head = bytes([0xD1 if SIZE == V3 else 0xD0, 0xDA])
    other = bytes([0xD0 if SIZE == V3 else 0xD1, 0xDA])
    good, number = command(33)[1], command(33)[1][:1]
    some = colors(bytes([255]) * (LIGHTS * 3))
    wrong = [("f", number + head + bytes([one, 0, 0, 0, 0])) for one in range(256) if one not in (32, 33)]  # 19 asks for the layout, 30 and 31 are for one key
    wrong += [("f", number + head + bytes([one, *data])) for one in (32, 33) for data in ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))]
    wrong += [("f", number + other + bytes([33, 0, 0, 0, 0])), ("f", bytes([number[0] ^ 1]) + good[1:]), ("f", bytes([number[0] ^ 1]) + other + good[3:]),
              ("f", good[:7]), ("f", good + b"\0"), ("f", good[1:]), ("f", b""), ("f", bytes(8)), ("f", some[0][1]), ("o", good), ("a", good), ("a", bytes(8)), ("a", bytes(257))]
    whole = head + bytes([11]) + bytes([255]) * 252
    wrong += [("o", b"\0" + whole.ljust(128, b"\0")[:128])]  # the first protocol: 128 bytes with a checksum
    wrong += [("o", b"\0" + bytes([0xD0, 0xDA, 11]) + bytes(253))] * (SIZE != LONG) + [("o", b"\0" + bytes([0xD0, 0xDA, 11]) + bytes(61))] * (SIZE != SMALL)
    wrong += [("o", b"\5" + bytes([0xD1, 0xDA, 11]) + bytes(2043))] * (SIZE != V3) + [("o", b"\4" + bytes([0xD1, 0xDA, 11]) + bytes(n)) for n in (2042, 2043, 250)]
    wrong += [("o", b"\5" + bytes([0xD1, 0xDA, 11]) + bytes(507)), ("o", b"\5" + bytes([0xD0, 0xDA, 11]) + bytes(2043)), ("o", b"\0" + bytes([0xD1, 0xDA, 11]) + bytes(2043)),
              ("o", b""), ("o", b"\0")]
    way, first = some[0]
    if SIZE != SMALL:
        wrong += [(way, first[:3] + bytes([one]) + first[4:]) for one in (0, 10, 12, 19, 30, 31, 32, 33, 255)] + [(way, bytes(len(first))), (way, first[:1] + other + first[3:])]
        wrong += [(way, first[:256] + b"\1" + first[257:])]  # behind the last place
    wrong += [(way, first[:-1]), (way, first + b"\0"), (way, first[1:]), (way, b"\1" + first[1:])]
    if SIZE == SMALL:  # what follows in a small packet must not look like the beginning of a command
        wrong += [("o", bytes([0, 0xD0, 0xDA, *data]).ljust(65, b"\0")) for data in ((0x17,), (10,), (12,), (19,), (32,), (33,), (30, 1, 1), ())]
    if len(PLACES) < 252:  # lights that the model doesn't have
        full = split(whole)
        wrong += full[:1] if SIZE != SMALL else full
    return wrong


def valid(way, r):
    """Whether the SDK sends such a report to this keyboard for its lights, apart from the lists above. Which of the four pieces a small one is can only
    be seen in the first; the others must fit into one of the three places."""
    if way == "f":
        return r in (command(32)[1], command(33)[1])
    if way != "o" or len(r) != SIZE + 1 or r[0] != (5 if SIZE == V3 else 0):
        return False
    if SIZE != SMALL:
        return r[1:4] == bytes([0xD1 if SIZE == V3 else 0xD0, 0xDA, 11]) and all(i in PLACES for i, v in enumerate(r[4:], 3) if v)
    lit = [i for i, v in enumerate(r[1:]) if v]
    if r[1:3] == b"\xd0\xda":
        return r[3] == 11 and all(i in PLACES for i in lit if i > 2)
    return any(all(at + i in PLACES for i in lit) for at in (64, 128, 192))


choose()
