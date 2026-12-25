"""What the Polychrome USB controller of an ASRock mainboard should get, written from the sources and not from native/asrock_polychrome.c.

 OpenRGB a4d6ce27  ASRockPolychromeUSBController.cpp: ReadConfigTables lines 478 to 559, GetZoneConfig 416 to 476, WriteZone 211 to 261, WriteRGSwap and
                   WriteHeader 372 to 414, WriteAllZones 263 to 345. RGBController_ASRockPolychromeUSB.cpp lines 17 and 224: an addressable zone counts
                   as 100 lights for the padding; DeviceUpdateMode 398 to 421. OpenRGB's comment there says that these controllers save with each update.
 ch-poly.cpp       (facts only) the same messages on a B650M Pro RS. ReadHeader and ReadZone: byte 3 of an answer says what it is about.
 poly.c            the same message for one zone.
 OpenRGB issue 1177  an owner of the strip changed only the number of the product and it worked. What the strip answers is recorded nowhere, so here
                   it says the same as the mainboard. That is made up.

An answer is one byte longer in front than a question: data that is sent from byte 3 is read from byte 4 (without the report number).
Chosen by this project and in no source: that the lights of a header come from the user but its room in the stream from the board, that every
zone gets back what was read, GAP, FPS, no commit, and that 15 is never sent. Both sources switch the swap table off for direct, OpenRGB because the
lights flash at each update with it. They send red first for a swapped zone with the table on and off, and OpenRGB streams with it on right after its start. RELEASE is unknown.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
from families_common import limited

FORMS = {"": "26ce:01a2", "01a6": "26ce:01a6"}  # a mainboard, and the strip of a DeskMini: ASRockPolychromeUSBControllerDetect.cpp registers both with the same code
VARIANTS = "01a6",
RELEASE, INTERFACE = "", 0
HEADERS = (2, 3, 7)  # Addressable Header 1, 2 and 3; polychrome_USB_zone_names
OUTPUTS, TOLD = [60, 0, 17], True
# Made up from the plan: page 1 usage 0, 64 bytes in and out, no report number.
DESCRIPTOR = bytes.fromhex("05010900a101150026ff007508954009008102954009009102c0")
VERSION, GAP, FPS, MARK = 0, 1, 20, 5
MA, WHITE = (2400, None), 165  # no figure of ASRock found: 80% of 3 A. 60 lights on the first header, as in asus-aura.py

# All made up in the form that OpenRGB reads: no source has a recorded answer. The numbers of lights go by zone; 1e is "not there", and so is
# a zone whose bit is missing in "there" (5 here). Swapped: 2 and 4. e2, e3 and what is above 0e count as direct (0f).
SAYS = {"counts": [1, 0x1E, 80, 40, 3, 20, 2, 50], "swap": 0b00010100, "there": 0b11011101, "zones": {
    0: (1, 0x10, 0x20, 0x30, 0xE0), 2: (0x0E, 0, 0, 0, 0x40), 3: (0xE2, 1, 2, 3, 4), 4: (4, 0xFF, 0x80, 0, 0xFF), 6: (0x16, 9, 8, 7, 6), 7: (2, 0, 0xFF, 0x7F, 0)}}


def report(*start):
    return "o", bytes([0, *start]).ljust(65, b"\0")


def answers(board, head=None):
    """What the board says. Only byte 3 and what follows is known; what stands before it is made up."""
    def line(command, about, *data):
        return f"o 00{command:02x}00{about:02x} " + bytes([*(head or (0, command, 0)), about, *data]).ljust(64, b"\0").hex()

    return [line(0x14, 2, *board["counts"]), line(0x14, 3, board["swap"]), line(0x14, 1, board["there"]), *[line(0x11, zone, *all) for zone, all in board["zones"].items()],
            line(0x15, 3, 0), line(0x10, 0xFF, 0), *[line(0x10, zone, 0) for zone in board["zones"]]]


def present(board, also=()):
    return [zone for zone, count in enumerate(board["counts"]) if (count != 0x1E or zone in also) and board["there"] >> zone & 1]


def build(board, said, also=()):
    """What follows from what the board and the user said."""
    zones, counts, swap = present(board, also), board["counts"], board["swap"]
    said = dict(zip(HEADERS, list(said) + [0] * 3))
    lengths = {zone: min(said.get(zone, counts[zone]), counts[zone]) for zone in zones}

    def set_zone(zone, mode):
        """The zone, a mode, its color as it was read, its speed, 255."""
        return report(0x10, 0, zone, mode, *board["zones"][zone][1:], 0xFF)

    def stream(rgb):
        """All zones in one row, green before red unless red and green are swapped there. 18 lights in the first report, then 19."""
        rgb = limited(rgb, [(sum(lengths[z] for z in zones if z < zone), lengths[zone], MA[0]) for zone in zones if zone in HEADERS])
        row, at = b"", 0
        for zone in zones:
            colors = [rgb[i + c] for i in range(at, at + lengths[zone] * 3, 3) for c in ((0, 1, 2) if swap >> zone & 1 else (1, 0, 2))]
            row, at = row + bytes(colors).ljust(counts[zone] * 3, b"\0"), at + lengths[zone] * 3
        row = row.ljust((sum(100 if zone in HEADERS else counts[zone] for zone in zones) + 8) * 3, b"\0")
        end = 0x65
        return [report(0x10, 0, 0xFF, 0xE3, 0, 0, 0xFF, 0, *row[:54].ljust(54, b"\0"), 0, end)] + [
            report(0x10, 0, 0xFF, 0xE4, *row[i:i + 57].ljust(57, b"\0"), 0, 0, end) for i in range(54, len(row), 57)]

    def frame(rgb):
        """All reports for the first frame."""
        return [set_zone(zone, 0x0F) for zone in zones] + stream(rgb)

    return {"opening": [report(0x14, 0, header) for header in (2, 3, 1)] + [report(0x11, 0, zone) for zone in zones], "frame": frame, "stream": stream,
            "closing": [set_zone(zone, board["zones"][zone][0] if board["zones"][zone][0] < 0x0F else 0x0F) for zone in zones],
            "lights": sum(lengths.values())}


# After a crash all zones say direct, with the color and speed that go out with it.
CRASHED = answers({**SAYS, "zones": {zone: (0x0F, *all[1:]) for zone, all in SAYS["zones"].items()}})
WHOLE = build(SAYS, OUTPUTS)
ANSWERS, ZONES = answers(SAYS), present(SAYS)
OTHERWISE = {**SAYS, "zones": {zone: (3, 7, 7, 7, 9) for zone in SAYS["zones"]}}
OTHERWISE = {"answers": answers(OTHERWISE), **build(OTHERWISE, OUTPUTS)}
OPENING, frame, CLOSING, LIGHTS = (WHOLE[name] for name in ("opening", "frame", "closing", "lights"))
OWN = build(SAYS, [])["lights"]  # what is on the board itself


def part(light, rgb):
    """The reports when only this light changed: the whole stream."""
    return WHOLE["stream"](rgb)


def without(starts, instead):
    """The answers, but another one to this question."""
    return [f"o {starts} {instead}"] + [line for line in ANSWERS if not line.startswith(f"o {starts} ")]


ABOUT = {number: next(line.split()[2] for line in ANSWERS if line.startswith(f"o 0014000{number} ")) for number in (1, 2, 3)}
STRANGERS = [
    (without("00140002", ABOUT[3]), OPENING[:1]), (without("00140003", ABOUT[1]), OPENING[:2]), (without("00140001", ABOUT[2]), OPENING[:3]),  # about another table
    (without("00110000", next(line.split()[2] for line in ANSWERS if line.startswith("o 00110002 "))), OPENING[:4]),  # about another zone
    (without("00140001", bytes([0, 0x14, 0, 1, 0]).ljust(64, b"\0").hex()), OPENING[:3]),  # a board without zones
    (without("00140002", "001400"), OPENING[:1])]  # too short to say anything

OTHER = {"counts": [1, 1, 60, 0x1E, 0x1E, 7, 0x1E, 100], "swap": 0x80, "there": 0xFF, "zones": {
    0: (0, 0, 0, 0, 0), 1: (0x0C, 1, 1, 1, 0xE0), 2: (0xE3, 0, 0, 0, 0), 5: (0x0F, 5, 6, 7, 8), 7: (7, 0xAA, 0xBB, 0xCC, 0x11)}}
PLAIN = {**SAYS, "swap": 0}
# 1e is both "not there" and 30. Header 2 is there, says the board, and the user has a strip on it: then it is 30, and what follows doesn't shift.
THIRTY = {"counts": [1, 1, 60, 30, 0x1E, 7, 0x1E, 100], "swap": 0x80, "there": 0xAF, "zones": {**OTHER["zones"], 3: (3, 1, 2, 3, 4)}}
CASES = [
    {"name": "nothing said, nothing swapped, and something else before byte 3", "answers": answers(PLAIN, (0x5A, 0, 0xA5)), "outputs": [], **build(PLAIN, [])},
    {"name": "another board, no second header, and two whole ones", "answers": answers(OTHER), "outputs": [60, 0, 100], **build(OTHER, [60, 0, 100])},
    {"name": "more lights said than the board has places", "answers": ANSWERS, "outputs": [100, 100, 100], **build(SAYS, [100, 100, 100])},
    {"name": "a header set for 30", "answers": answers(THIRTY), "outputs": [60, 20, 100], **build(THIRTY, [60, 20, 100], also=(3,))},
    {"name": "a header without a strip that says 30 and is not there", "answers": answers({**THIRTY, "there": 0xA7}), "outputs": [60, 20, 100], **build({**THIRTY, "there": 0xA7}, [60, 20, 100])}]

NEVER = [
    report(0x12), report(0x12, 0, 1), report(0x12, 0, 0xFF),  # commit: kept after power off
    report(0x15, 0, 2, *SAYS["counts"]), report(0x15, 0, 2, *[0x1E] * 8), report(0x15, 0, 2), report(0x15, 0, 1), report(0x15, 0, 1, 0xFF),  # numbers of lights, zones
    report(0x15, 0, 3), report(0x15, 0, 3, SAYS["swap"]),  # the swap table: a crash would leave it changed
    report(0x15, 0, 0), report(0x15, 0, 4), report(0x15, 0, 3, 0xFF), report(0x15, 0, 3, 1), report(0x15, 0, 3, 0, 1), report(0x15, 1, 3, 0),
    report(0x14), report(0x14, 0, 4), report(0x14, 0, 0xFF), report(0x14, 1, 2), report(0x14, 0, 2, 1), report(0x11, 0, 1), report(0x11, 0, 5), report(0x11, 0, 8),
    report(0x11, 0, 0xFF), report(0x11, 0, 0, 1), report(0x11, 1, 0), report(0x13), report(0x16), report(0xA4), report(0), report(0xFF),
    *[report(0x10, 0, zone, 0x0F, 0, 0, 0, 0, 0xFF) for zone in (1, 5, 8, 9, 0x64, 0xFE, 0xFF)],  # not there
    *[report(0x10, 0, 2, mode, 0, 0, 0, 0, 0xFF) for mode in (0x10, 0x64, 0xE2, 0xE3, 0xE4, 0xFF)],
    report(0x10, 0, 2, 0x0F, 0, 0, 0, 0, 0), report(0x10, 0, 2, 0x0F, 0, 0, 0, 0, 0xFE), report(0x10, 1, 2, 0x0F, 0, 0, 0, 0, 0xFF),
    report(0x10, 0, 2, 0x0F, 0, 0, 0, 0, 0xFF, *bytes(6), 1), report(0x10, 0, 2, 0x0F, 0, 0, 0, 0, 0xFF, 1), report(0x10, 0, 2, 0x0F, 0, 0, 0, 0, 0xFF, *bytes(54), 0x65),
    report(0x10, 0, 0xFF, 0xE3, 0, 0, 0xFF), report(0x10, 0, 0xFF, 0xE4), report(0x10, 0, 0xFF, 0xE3, *bytes(59), 0x65), report(0x10, 0, 0xFF, 0xE5, *bytes(59), 0x65),
    report(0x10, 0, 0xFF, 0xE2, *bytes(59), 0x65), report(0x10, 0, 0, 0xE4, *bytes(59), 0x65), report(0x10, 0, 0xFF, 0xE4, *bytes(57), 1, 0, 0x65),
    report(0x10, 0, 0xFF, 0xE4, *bytes(58), 1, 0x65), report(0x10, 0, 0xFF, 0xE3, 0, 0, 0xFF, *bytes(55), 1, 0x65), report(0x10, 0, 0xFF, 0xE3, 1, 0, 0xFF, *bytes(56), 0x65),
    report(0x10, 0, 0xFF, 0xE3, 0, 0, 0xFF, 1, *bytes(55), 0x65),
    ("o", OPENING[2][1][:64]), ("o", OPENING[0][1] + b"\0"), ("o", OPENING[0][1][1:]), ("o", b"\x01" + OPENING[0][1][1:]), ("o", bytes(65)), ("o", b"\0"), ("o", b""),
    ("f", OPENING[0][1]), ("f", bytes(65)), ("a", bytes(65)), ("a", bytes(9))]


def valid(way, r):
    """Whether the sources know such a report for a board that answers like this, apart from the lists above. Which lights a report of the stream is about can't be seen in it."""
    if way != "o" or len(r) != 65 or r[0] or r[2]:
        return False
    if r[1] == 0x14:
        return r[3] in (1, 2, 3) and not any(r[4:])
    if r[1] == 0x11:
        return r[3] in ZONES and not any(r[4:])
    if r[1] != 0x10:
        return False
    if r[3] != 0xFF:
        return r[3] in ZONES and r[4] <= 0x0F and r[9] == 0xFF and not any(r[10:])
    return r[64] == 0x65 and (r[4] == 0xE3 and r[5:9] == b"\0\0\xff\0" and not r[63] or r[4] == 0xE4 and not any(r[62:64]))


def choose(variant=""):
    """Switch this file to one of the products: only the number differs."""
    number = FORMS[variant]
    globals().update(ID=number, OTHERS=[(number, RELEASE, 1), (number, RELEASE, 2), ("26ce:01a3", RELEASE, 0), ("26ce:01a5", RELEASE, 0), ("1532:" + number[5:], RELEASE, 0),
                               *[(number, RELEASE, 0, {"descriptor": DESCRIPTOR.replace(b"\x95\x40", bytes((0x95, size)))}) for size in (0x3F, 0x20, 0x41)]])
    if variant:
        globals().pop("CASES", None)  # families_check.py knows them only for the family itself


choose()
