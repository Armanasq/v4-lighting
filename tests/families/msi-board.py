"""What an MSI mainboard of the 185 byte format should get, written from the sources and not from native/msi_board.c.

 OpenRGB a4d6ce27  Controllers/MSIMotherboardController (facts only). "h" is MSIMotherboardCommon.h, "c" is
                   MSIMotherboard185Controller/MSIMotherboard185Controller.cpp; the numbers behind them are lines.
 issue 4693        OpenRGB's log on an MS-7D76: 1462:7d76 has two collections, 0001:0000 and FF00:0001, both on interface 0. Issue 4216: 7c81 only
                   the first. OpenRGB's detector wants 0001:0000 for all 1462 numbers. So the usage says nothing about the format.
 docs/research/msi-boards.json   only for MORE, the other boards. It was compared with the source by a script of its own.

Chosen by this project and in no source: at most 75 lights for a header, the synchronized form only up to 40 lights on JRAINBOW3 too (OpenRGB: 120), JCORSAIR
stays dark, a later frame has only the reports in which a color changed, giving back what was read, the order of the lights, FPS, DESCRIPTOR.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import limited

ROOT = Path(__file__).resolve().parents[2]
RELEASE, INTERFACE, TOLD, VERSION = "0001", 0, True, 0  # bcdDevice 0.01 in all samples. The one question that is asked tells no version
MA = 2400, None  # 80% of the 3 A that MSI's manuals name for a JRAINBOW header. The board's own lights and JRGB hang on none of them
GAP, FPS = 13, 20  # c813, c818, c823: 13 ms between two color reports. The 20 are this project's
SYNC, MOST = 40, 75  # c29: that many slots for each of JRAINBOW1 and 2 in the synchronized form

# (onboard, pipe 1, pipe 2, JRGB) as counted, then the zones, both from the board's row.
FULL = ("onboard", "pipe1", "jrgb1", "jrainbow1", "jrainbow2", "jcorsair")  # zones_set3 (c88). JCORSAIR gets no lights, but it is one of the headers of the other form
CARBON = dict(ID="1462:7c90", BOARD="MPG B550 GAMING CARBON WIFI (MS-7C90)", COUNTS=(6, 4, 0, 1), ZONES=FULL, SIZE=154)  # c284
ACE = dict(ID="1462:7d69", BOARD="MEG X670E ACE (MS-7D69)", COUNTS=(9, 2, 4, 1), SIZE=254, TOP="both",  # c325, zones_set15 (c185)
           ZONES=("onboard", "pipe1", "pipe2", "jrgb1", "jrainbow1", "jrainbow2", "jrainbow3"))
EDGE_MAX = dict(ID="1462:7d53", BOARD="MPG X570S EDGE MAX WIFI (MS-7D53)", COUNTS=(6, 0, 0, 2), SIZE=154, TOP="old",  # c321, zones_set0 (c63)
                ZONES=("onboard", "jrgb1", "jrgb2", "jrainbow1", "jrainbow2"))
EDGE = dict(ID="1462:7d73", BOARD="MPG B650I EDGE WIFI (MS-7D73)", COUNTS=(1, 0, 0, 0), ZONES=("jrainbow1",), SIZE=254, TOP="both")  # c327, zones_set6 (c112)
# WHITE by hand. n lights of a header take n mA dark, so (2400 - n) x 255 / 20, rounded down, is the most that their colors may be in all, and white asks 765 n:
#   40 lights: 30090 of 30600, 255 x 0.98333 = 250.75.   75 lights: 29643 of 57375, 255 x 0.51665 = 131.7.   39: 30102 of 29835, so nothing is dimmed.
#   41 lights: 30077 of 31365, 255 x 0.95893 = 244.5.
FORMS = {
    "": dict(CARBON, OUTPUTS=[40, 21], WHITE=250),
    "long": dict(CARBON, OUTPUTS=[12, 75], WHITE=131),
    "7d69": dict(ACE, OUTPUTS=[40, 17, 3], WHITE=250),
    # The changed light is one of the pipe, so only 06 00 goes out again
    "7d69-long": dict(ACE, OUTPUTS=[41, 1, 75], WHITE=131, CHANGED=10),
    "7d69-empty": dict(ACE, OUTPUTS=[0, 41, 0], WHITE=244),
    "7d53": dict(EDGE_MAX, OUTPUTS=[1, 40], WHITE=250),
    "7d53-long": dict(EDGE_MAX, OUTPUTS=[12, 75], WHITE=131),
    "7d73": dict(EDGE, OUTPUTS=[22], WHITE=255),  # slot 0 is counted but no light, and there are no lights without a header
    "7c82-long": dict(ID="1462:7c82", BOARD="MAG B460M MORTAR WIFI (MS-7C82)", COUNTS=(6, 0, 0, 1), ZONES=("jrgb1", "jrainbow1"), SIZE=154, TOP="old",  # c279
                      OUTPUTS=[75], WHITE=131),  # zones_set5 (c106)
    # c323, zones_set11 (c154): JRGB2 is counted but not listed, so slot 1 is dark. JRAINBOW1 has no lights, and its 40 slots stay
    "7d59": dict(ID="1462:7d59", BOARD="PRO B660-A DDR4 (MS-7D59)", COUNTS=(0, 0, 0, 2), ZONES=("jrgb1", "jrainbow1", "jrainbow2"), SIZE=154, TOP="old",
                 OUTPUTS=[0, 39], WHITE=255),
}
VARIANTS = tuple(FORMS)[1:]
# Only "build" and "never": a header without lights gets its black report once, and "power" compares just the last reports of a frame, so it can't tell that from a fault.
# The whole frames of such boards are in CASES, and in MORE of 7d53-long.
BRIEF = "long", "7d69-empty"

# The message that switches to per LED, synchronized form, byte by byte. The layout is FeaturePacket_185 (h213 to h235, its comments have the offsets), a zone
# is ZoneData (h159): effect, R G B, speed and brightness, R G B, color flags, padding; what no line sets keeps the default there: effect 1, the rest 0.
STEADY = bytes.fromhex(
    "52"                              # 0    h215
    "01 000000 08 000000 80 00"       # 1    JRGB1: 5 = 08 (c521), 9 = 80 (c522)
    "01 000000 2a 000000 80 00"       # 11   pipe 1: 15 = 2A (c523), 19 = 80 (c524)
    "01 000000 2a 000000 80 00"       # 21   pipe 2: 25 = 2A (c525), 29 = 80 (c526)
    "01 000000 29 000000 80 00 28"    # 31   JRAINBOW1: 31 = 01 (c1401), 35 = 29 (c527), 39 = 80 (c528), 41 = 40 lights (c529, c1402; h171)
    "01 000000 29 000000 80 00 28"    # 42   JRAINBOW2: 42 = 01 (c1403), 46 = 29 (c530), 50 = 80 (c531), 52 = 40 lights (c532, c1404)
    "01 000000 29 00 00 00 82 00 78"  # 53   JCORSAIR and JRAINBOW3 (h149): 53 = 01 (c1405), 57 = 29 (c533), 58 = 00 (c534), 61 = 82 (c535), 63 = 120 (c536, c1406)
    "01 000000 28 000000 80 00"       # 64   LL120 outside: 68 = 28 (c537), 72 = 80 (c538)
    "25 000000 a9 000000 bf 00"       # 74   onboard: 74 = 25 (c35, c539), 78 = 29 | 80 (c540, h133), 82 = 80|01|10|20|02|04|08 (c36, c37, c541, c1407; h134 to h140)
    + "01 000000 28 000000 80 00" * 9 +  # 84 to 173   onboard 1 to 9: 28 and 80 (c542 to c559)
    "01 000000 2a 000000 80 00"       # 174  JRGB2: 178 = 2A (c560), 182 = 80 (c561)
    "00")                             # 184  save: 0 (h234). 1 would store all this in the flash
# The other form: what changes for each header that the zones name, with lights or without (c1411 to c1425; JCORSAIR and JRAINBOW3 share a flag, c507 to c509), and the
# onboard zone no longer leads the headers (c1426, c36). In this order their colors go out too (c811 to c824).
OWN_REPORT = {"jrainbow1": ({31: 0x25, 41: 200}, 4, 0), "jrainbow2": ({42: 0x25, 52: 240}, 4, 1), "jrainbow3": ({53: 0x25, 63: 240}, 5, 0),
              "jcorsair": ({53: 0x25, 63: 240}, 5, 0)}  # then hdr1 and hdr2: c471 to c476
SINGLE = {82: 0xB1}


def but(message, changes):
    return bytes(changes.get(i, v) for i, v in enumerate(message))


def shows(effect, save):
    """An answer to 52, made up in the same layout: each zone has another color, so that a zone in a wrong place shows."""
    def zone(i, more=""):
        return bytes([effect, 3 * i, 5 * i, 7 * i, 0x29, 11 * i, 13 * i, 9 * i, 0x81, 0]) + bytes.fromhex(more)
    return b"\x52" + b"".join(zone(i, "64" if i in (4, 5, 6) else "") for i in range(1, 19)) + bytes([save])


def descriptor(size, asked=184, colors=724, kind=0xB1, top="new"):
    """Made up, in the form of a real one of the sister format (0db0:0076, OpenRGB issue 5502), because no raw one of a 185 byte board was found: 01 with 63
    bytes both ways, features 52 and 53, and others until the size is that of the board. Only the size, and the usages of "old" and "both", are recorded."""
    old, new = bytes.fromhex("05010900a101"), bytes.fromhex("0600ff0901a101")

    def report(number, count, kind):
        return bytes([0x85, number, 9, 1, 0x15, 0, 0x26, 255, 0, 0x75, 8]) + (bytes([0x95, count]) if count < 256 else b"\x96" + count.to_bytes(2, "little")) + bytes([kind, 2])
    found = (new if top == "new" else old) + report(1, 63, 0x81) + bytes.fromhex("09019102")
    found += (report(0x52, asked, 0xB1) if asked else b"") + (report(0x53, colors, kind) if colors else b"")
    found += b"\xc0" + new if top == "both" else b""
    left = size - len(found) - 1
    whole = left // 16 - (left % 16 == 1)  # so many of 16 bytes, and before them the sizes once more: 2 bytes, and 3 once if it is odd
    found += left % 2 * bytes.fromhex("26ff00") + (left - 16 * whole - left % 2 * 3) // 2 * bytes.fromhex("7508")
    found += b"".join(report(0xA0 + i, 300, 0xB1) for i in range(whole))
    assert len(found) == size - 1
    return found + b"\xc0"


def headers(zones):
    return [zone for zone in zones if zone.startswith("jrainbow")]


def own_slots(counts, zones):
    """The slot of each of the board's own lights, in the order of the frame: c478 to c481, and JRGB2 is one behind JRGB1 (c1120)."""
    onboard, pipe1, pipe2, _ = counts
    places = {"onboard": range(onboard), "pipe1": range(onboard, onboard + pipe1), "pipe2": range(onboard + pipe1, onboard + pipe1 + pipe2),
              "jrgb1": [onboard + pipe1 + pipe2], "jrgb2": [onboard + pipe1 + pipe2 + 1]}
    return [slot for zone, some in places.items() if zone in zones for slot in some]


def build(counts, zones, lengths, info):
    """What follows from the board's row, the lights on its headers and what it said about itself."""
    own, names = own_slots(counts, zones), headers(zones)
    lengths = [*lengths, *[0] * (len(names) - len(lengths))]
    begins = [len(own) + sum(lengths[:i]) for i in range(len(names))]
    together = max(lengths) <= SYNC
    enable, where = STEADY, {}  # {(hdr1, hdr2): {slot: light}}
    if together:  # c482 to c484: 40 slots each, also for a header without lights
        first = sum(counts)
        slots = {slot: light for light, slot in enumerate(own)}
        for name, begin, count in zip(names, begins, lengths):
            slots.update({first + SYNC * (int(name[-1]) - 1) + i: begin + i for i in range(count)})
        where[6, 0] = slots
    else:
        enable = but(enable, SINGLE)
        used = {name: {i: begin + i for i in range(count)} for name, begin, count in zip(names, begins, lengths)}
        for name, (changes, *head) in OWN_REPORT.items():
            if name in zones:
                enable = but(enable, changes)
                where[tuple(head)] = used.get(name, {})  # without lights: black
        where[6, 0] = {slot: light for light, slot in enumerate(own)}  # the last: c825

    def parts(rgb):
        """One color report for each entry: 53 25 hdr1 hdr2 00 (h239 to h243), then R G B (h142) of 240 slots."""
        rgb, sent = limited(rgb, [(begin, n, MA[0]) for begin, n in zip(begins, lengths)]), {}
        for head, slots in where.items():
            colors = bytearray(720)
            for slot, light in slots.items():
                colors[slot * 3:slot * 3 + 3] = rgb[light * 3:light * 3 + 3]
            sent[head] = ("f", bytes([0x53, 0x25, *head, 0]) + colors)
        return sent

    def frame(rgb):
        return [("f", enable), *parts(rgb).values()]

    return {"enable": enable, "where": where, "parts": parts, "frame": frame, "closing": [("f", but(info, {184: 0}))], "opening": OPENING,
            "lights": len(own) + sum(lengths), "own": len(own)}


OPENING = [("a", b"\x52" + bytes(184))]
INFO, OTHER = shows(26, 1), shows(1, 0)  # a rainbow wave and a steady light. The first says 1 at "save", and still gets 0 back


def answers(info):
    return ["a 52 " + info.hex()]


def case(name, lengths, info=INFO):
    return {"name": name, "answers": answers(info), "outputs": lengths, **build(COUNTS, ZONES, lengths, info)}


def more():
    """All other boards of the table with as many headers: the same lights on them, and everything else from their own row."""
    found = []
    for row in json.loads((ROOT / "docs/research/msi-boards.json").read_text())["boards"]:
        if row["verdict"] != "own" or row["id"] == ID:
            continue
        has = [zone.lower().replace(" ", "") for zone in row["zones"]]
        if len(headers(has)) != len(OUTPUTS):
            continue
        its = build((row["onboard"], row["pipe1"], row["pipe2"], row["jrgb"]), has, OUTPUTS, INFO)
        found.append(SimpleNamespace(ID=row["id"], RELEASE=RELEASE, INTERFACE=INTERFACE, DESCRIPTOR=descriptor(row["descriptor"]), ANSWERS=answers(INFO), OPENING=OPENING,
                                     BOARD=f"{row['name'].partition(' (MS-')[0]} ({row['board']})", LIGHTS=its["lights"], CLOSING=its["closing"], frame=its["frame"]))
    return found


# By hand, for 1462:7c90 with 40 and 21 lights: 6 onboard + 4 pipe + 1 JRGB = 11 of its own. Lights 0, 6, 10, 11, 51 and 71 have a color; no other.
#   light 0   onboard 1     slot 0    at 5       (53 25 06 00 00 are the bytes 0 to 4)
#   light 6   pipe 1        slot 6    at 5 + 18 = 23
#   light 10  JRGB1         slot 10   at 5 + 30 = 35
#   light 11  JRAINBOW1, 1  slot 11   at 5 + 33 = 38
#   light 51  JRAINBOW2, 1  slot 51   at 5 + 153 = 158, behind the 40 slots of JRAINBOW1
#   light 71  JRAINBOW2, 21 slot 71   at 5 + 213 = 218, the last three of its colors end at 220; then 504 bytes of 0 make 725
PICTURE = bytes.fromhex("010203" + "000000" * 5 + "040506" + "000000" * 3 + "070809" "0a0b0c" + "000000" * 39 + "0d0e0f" + "000000" * 19 + "101112")
BY_HAND = [("f", bytes.fromhex("5325060000" "010203" + "00" * 15 + "040506" + "00" * 9 + "070809" "0a0b0c" + "00" * 117 + "0d0e0f" + "00" * 57 + "101112" + "00" * 504))]


def choose(variant=""):
    """Switch this file to one of the boards, or to other lights on its headers."""
    for name in ("CASES", "PICTURES", "CHANGED", "MORE"):
        globals().pop(name, None)
    globals().update({"TOP": "new"}, **FORMS[variant])
    its, other = build(COUNTS, ZONES, OUTPUTS, INFO), build(COUNTS, ZONES, OUTPUTS, OTHER)
    globals().update(
        ENABLE=its["enable"], WHERE=its["where"], PARTS=its["parts"], frame=its["frame"], CLOSING=its["closing"], LIGHTS=its["lights"],
        OWN=its["own"],  # without a word about the headers it has these; a board that has none asks for the headers before it is asked anything itself
        DESCRIPTOR=descriptor(SIZE, top=TOP), ANSWERS=answers(INFO), OTHERWISE={"answers": answers(OTHER), **other},
        # Our own message after a crash. "7d53-long": the lights on the headers were others before the crash, so it is that of the other form
        CRASHED=answers(STEADY if variant == "7d53-long" else its["enable"]),
        TOO_MANY=[[MOST + 1 if i == j else 0 for i in range(len(OUTPUTS))] for j in range(len(OUTPUTS))] + [[MOST] * (len(OUTPUTS) - 1) + [255], [256 + 5], [4096]],
        # Other boards (zone based, a minimum firmware, the shared number, and an own one whose name is not this board's) and another maker, then this one with
        # other reports. Not more than 19: then families_check.py runs out of names for them
        OTHERS=[(number, RELEASE, INTERFACE) for number in ("1462:7c84", "1462:7c56", "0db0:0076", "1532:" + ID[5:], "1462:7c91")] + [(ID, RELEASE, 1)] + [
            (ID, RELEASE, INTERFACE, {"descriptor": wrong}) for wrong in (
                *[descriptor(SIZE, asked=count) for count in (183, 182, 185, 161, 0)],  # 184, 183 (issue 6082), 186 and 162 bytes with the number, and none
                *[descriptor(SIZE, colors=count) for count in (723, 725, 184, 0)], descriptor(SIZE, kind=0x91),
                *[descriptor(size) for size in (SIZE - 16, SIZE + 16, 408 - SIZE)])],  # 408 - 154 = 254, and back
        # families_check.py doesn't know this one yet: what /sys/class/dmi/id/board_name must not say; None: the file is missing. Nothing may be sent then
        OTHER_BOARDS=[None, "", "MPG B550 GAMING PLUS (MS-7C56)", BOARD.partition(" (")[0], BOARD.replace("(MS-", "(MS-1"), BOARD[:-2] + ")", BOARD + " (MS-7C56)",
                      BOARD.replace("(", "").replace(")", "")],
        STRANGERS=[(answers(wrong), OPENING) for wrong in (INFO[:183], INFO[:184], INFO[:162], INFO[:112], INFO[:1], b"\x53" + INFO[1:], b"\0" + INFO[1:], INFO[1:] + b"\0")])
    globals().update(NEVER=never())
    if variant in ("", "7d53-long", "7d69", "7d69-long", "7d73", "7c82-long"):  # both forms for each number of headers
        globals()["MORE"] = more()
    if not variant:  # families_check.py knows cases only for the family itself
        globals().update(PICTURES=[(PICTURE, BY_HAND)], CASES=[
            case("one more than fits the synchronized form, and nothing on the other", [41, 0]), case("only the second, as long as may be", [0, 75]),
            case("both just fit", [40, 40]), case("both long, and a strange save byte", [75, 41], but(INFO, {184: 0xFF})), case("only the board's own", [0, 0])])


def part(light, rgb):
    """The color reports when only this light changed: that with its slot. OUTPUTS are such that the test's colors are not dimmed, or all would change."""
    return [report for (_, slots), report in zip(WHERE.items(), PARTS(rgb).values()) if light in slots.values()]


def color(head, *lit, first=0x25, last=0):
    """A color report with one color in each of these slots."""
    colors = bytearray(720)
    for slot in lit:
        colors[slot * 3 + slot % 3] = 9
    return "f", bytes([0x53, first, *head, last]) + colors


def never():
    """What must not go out."""
    enable, given = ENABLE, CLOSING[0][1]
    wrong = [but(message, {184: save}) for message in (enable, given) for save in (1, 2, 0x80, 0xFF)]
    wrong += [bad for message in (enable, given) for bad in (message[:-1], message + b"\0", message[:-2], message[:162], message[:112], message[1:], b"\0" + message, message[:1])]
    wrong += [but(enable, changes) for changes in ({74: 1}, {82: 0xBF ^ 0xB1 ^ enable[82]}, {53: 0x25, 63: 0xFF}, {41: 255}, {1: 0x25}, {183: 1})]
    wrong += [OTHER, b"\x52" + bytes(184), but(given, {1: given[1] ^ 1})]
    if max(OUTPUTS) <= SYNC:  # the other form, though no header is long
        wrong.append(but(STEADY, {**SINGLE, **OWN_REPORT["jrainbow1"][0]}))
    else:
        wrong += [STEADY, but(enable, {82: 0xBF})]
        wrong += [but(enable, changes) for changes, *head in OWN_REPORT.values() if tuple(head) not in WHERE]  # per LED for a header that the board doesn't have
        wrong += [but(enable, {at: STEADY[at] for at in changes}) for changes, *head in OWN_REPORT.values() if tuple(head) in WHERE]  # and not for one that it has
    good = [report[1] for report in PARTS(bytes([9]) * LIGHTS * 3).values()]
    wrong += [bad for r in good for bad in (r[:-1], r + b"\0", r[:-3], r + bytes(3), r[:185], r[:5], r[1:], b"\0" + r, r + bytes(36), b"\x51" + r[1:], b"\x54" + r[1:])]
    wrong += [number + bytes(size) for number, sizes in ((b"\x50", (289, 184, 760)), (b"\x51", (726, 724, 760, 184))) for size in sizes]  # the 761 byte format
    wrong += [b"", b"\x52", b"\x53", bytes(185), bytes(725), bytes(64), b"\x53\x25\x06\0\0"]
    # firmware, loader, sizes and power of the headers, checksums, reset
    short = [bytes([1, command]).ljust(size, fill) for command in (0x84, 0xBA, 0xBB, 0x82, 0xFA, 0xD0, 0xB0, 0xB6, 0xB4, 0xB8, 0x80, 0) for size, fill in ((64, b"\0"), (64, b"\xcc"))]
    heads = [head for head in [(7, 0), (4, 2), (4, 3), (4, 0), (4, 1), (5, 0), (5, 1), (6, 1), (6, 6), (8, 0), (0, 0), (0x25, 6)] if head not in WHERE]
    found = [("f", r) for r in wrong + short] + [("o", r) for r in short + [enable, given, *good]] + [color(head) for head in heads] + [color(head, 0) for head in heads]
    for head, slots in WHERE.items():
        found += [color(head, slot) for slot in range(240) if slot not in slots]
        found += [color(head, first=first) for first in (0, 0x24, 0x26, 6)] + [color(head, last=1)]
    return found + [("a", b"\x52" + bytes(size)) for size in (0, 111, 161, 182, 183, 185, 199)] + [
        ("a", number + bytes(size)) for number, size in ((b"\x53", 724), (b"\x53", 184), (b"\x50", 289), (b"\x51", 726), (b"\x01", 63), (b"\0", 184))] + [("a", b"")]


def valid(way, r):
    """Whether the sources know such a report for this board and these lights. 52 only as one of two whole messages."""
    if way == "a":
        return len(r) == 185 and r[0] == 0x52
    if way != "f" or len(r) not in (185, 725):
        return False
    if len(r) == 185:
        return r == ENABLE or r == CLOSING[0][1]
    slots = WHERE.get((r[2], r[3]))
    return r[:2] == b"\x53\x25" and slots is not None and not r[4] and not any(any(r[5 + 3 * slot:][:3]) for slot in range(240) if slot not in slots)


choose()
