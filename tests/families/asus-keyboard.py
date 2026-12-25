"""What ASUS ROG and TUF keyboards should get, written from OpenRGB's AsusAuraKeyboardController and from g-helper, and not from the driver."""
from types import SimpleNamespace

# For each kind of keyboard: columns, the LED numbers of the grid with US keys, row by row ("--" is no key, short rows end empty), and the
# "row.column=number" that differ with ISO keys. From OpenRGB's AsusAuraKeyboardLayouts.h. Not in it, but by the numbers of g-helper's
# AuraKeyboardLayouts.cs: scope2-96rx with US keys, k3-2 with ISO keys (their places as in the kinds beside them), and I, K, left Win and
# left Alt of tkl, which has the places of scope and its underglow as a seventh row.
GRIDS = {
    "flare": (26, "--00--18202830--4048505860687078--808890--b8 --0111192129313941495159616979----818991--99a1a9b1 --02--121a222a323a424a525a626a7a--828a92--9aa2aab2 "
        "b903--131b232b333b434b535b63--7b----------9ba3ab--ba --04--141c242c343c444c545c--7c------8c----9ca4acb4 --050d15------35------4d5d65--7d--858d95--9d--ad",
        "2.15=-- 3.14=6b 4.2=0c"),
    "k7": (24, "00--18202830--4048505860687078--808890 0111192129313941495159616979----818991--99a1a9b1 02--121a222a323a424a525a626a7a--828a92--9aa2aab2 "
        "03--131b232b333b434b535b63--7b----------9ba3ab 04--141c242c343c444c545c--7c------8c----9ca4acb4 050d15------35------4d5d65--7d--858d95--9d--ad",
        "2.14=-- 3.13=6b 4.1=0c"),
    "scope": (24, "00--18202830--4048505860687078--808890------a8b0 0111192129313941495159616979----818991--99a1a9b1 02--121a222a323a424a525a626a7a--828a92--9aa2aab2 "
        "03--131b232b333b434b535b63--7b----------9ba3ab 04--141c242c343c444c545c--7c------8c----9ca4acb4 05151d------35------4d5d65--7d--858d95--9d--ad",
        "2.14=-- 3.13=6b 4.1=0c"),
    "scope2": (24, "00--18202830--4048505860687078--808890----a0 0111192129313941495159616979----818991--99a1a9b1 02--121a222a323a424a525a626a7a--828a92--9aa2aab2 "
        "03--131b232b333b434b535b63--7b----------9ba3ab 04--141c242c343c444c545c--7c------8c----9ca4acb4 050d15----2d353d----4d5d65--7d--858d95--9d--ad",
        "2.14=-- 3.13=6b 4.1=0c"),
    "scope2-96": (19, "0008101820283038404850586068707880--88 0109111921293139414951596169--79818991 020a121a222a323a424a525a626a--7a828a92 "
        "030b131b232b333b434b535b--6b--7b838b 04--141c242c343c444c545c64--747c848c94 050d15----2d353d----555d656d757d858d",
        "2.13=-- 3.12=63 4.1=0c"),
    "scope2-96rx": (19, "000810182028303840485058606870788088 0109111921293139414951596169--79818991 020a121a222a323a424a525a626a--7a828a92 "
        "030b131b232b333b434b535b--6b--7b838b 04--141c242c343c444c545c64--747c848c94 050d15--252d353d45--555d656d757d858d",
        "2.13=-- 3.12=63 4.1=0c"),
    "flare2": (30, "----------------------------------------------------b0a8 00--18202830--4048505860687078--------808890 "
        "0111192129313941495159616979----------818991--------99a1a9b1 02--121a222a323a424a525a626a7a--------828a92--------9aa2aab2 "
        "03--131b232b333b434b535b63--7b----------------------9ba3ab 04--141c242c343c444c545c--7c------------8c----------9ca4acb4 "
        "05151d------35------4d5d65--7d--------858d95--------9d--ad",
        "3.14=-- 4.13=6b 5.1=0c"),
    "animate": (30, "00--18202830--4048505860687078--------808890 0111192129313941495159616979----------818991--------99a1a9b1 "
        "02--121a222a323a424a525a626a7a--------828a92--------9aa2aab2 03--131b232b333b434b535b63--7b----------------------9ba3ab "
        "04--141c242c343c444c545c--7c------------8c----------9ca4acb4 05151d------35------4d5d65--7d--------858d95--------9d--ad "
        "060e161e262e363e464e565e666e767e868e969ea6aeb6bec6ced6dee6ee",
        "2.14=-- 3.13=6b 4.1=0c"),
    "azoth": (16, "00081018202830384048505860 0109111921293139414951596169--79 02--0a121a222a323a424a525a626a7a 03--0b131b232b333b434b535b--6b7b "
        "04--141c242c343c444c545c64--747c 050d15------35------555d656d757d",
        "2.14=-- 3.13=6b 3.14=6a 4.1=0c"),
    "falchion": (16, "0008101820283038404850586068--70 01--0911192129313941495159616971 02--0a121a222a323a424a525a--6a72 03--131b232b333b434b535b63--6b73 "
        "040c14------34------4c545c646c74",
        "1.14=-- 2.13=62 3.1=0b"),
    "k3-2": (19, "00--10182028--303840485860687080788890 0109111921293139414951596171--79818991 02--0a121a222a323a424a525a62727a828a92 "
        "03--0b131b232b333b434b535b73--7b838b 04--141c242c343c444c545c6c--747c848c94 050d15------35------555d--6d757d858d",
        "2.14=-- 3.13=6b 3.14=73 4.1=0c"),
    "tkl": (26, "00--18202830--404850586068707880--90 0111192129313941495159616979--818991 02--121a222a323a424a525a626a7a828a92 03--131b232b333b434b535b636b7b "
        "040c141c242c343c444c545c--7c----8c 05151d------35------4d5d65--7d858d95 060e161e262e363e464e565e666e767e868e969ea6aeb6bec6ce",
        ""),
    "k1": (5, "0000000000", ""),  # five parts, and OpenRGB sends the number 0 for each
}
ONE = "tkl", "k1"  # the same grid with any keys, so there is nothing to ask


def grid(kind, iso=False):
    """The LED number of each light, None for an empty cell."""
    columns, rows, changes = GRIDS[kind]
    cells = [c for row in rows.split() for c in (row[i:i + 2] or "--" for i in range(0, columns * 2, 2))]
    for change in changes.split() if iso else ():
        place, cells[int(place.split(".")[0]) * columns + int(place.split(".")[1])] = change.split("=")
    return [None if c == "--" else int(c, 16) for c in cells]


def out(*data):
    return "o", bytes([0, *data]).ljust(65, b"\0")


def colored(cells, rgb):
    keys = [(number, *rgb[i * 3:i * 3 + 3]) for i, number in enumerate(cells) if number is not None]
    return [out(0xC0, 0x81, len(some), 0, *(b for key in some for b in key)) for some in (keys[i:i + 15] for i in range(0, len(keys), 15))]


# Made up: the vendor page that OpenRGB asks for, 64 bytes in and out without a report number.
DESCRIPTOR = bytes.fromhex("0600ff0901a101150026ff00750895400902810209039102c0")
ASK = out(0x12, 0x12)
KEYS = {"us": "0111", "uk": "0204", "de": "0203", "no": "020b"}  # region and language, OpenRGB: 117, 204, 203, 211


def keyboard(line):
    # The answer to colors is a guess: OpenRGB waits for one and doesn't look at it.
    number, interface, kind, keys = line.split()
    cells = grid(kind, keys != "us")
    return SimpleNamespace(
        ID="0b05:" + number, RELEASE="0100", INTERFACE=int(interface), LIGHTS=len(cells), DESCRIPTOR=DESCRIPTOR, VERSION=0,
        ANSWERS=["o 001212 " + ("12120000" + KEYS[keys]).ljust(128, "0"), "o 00c081 " + "c081".ljust(128, "0")],
        OPENING=[] if kind in ONE else [ASK],
        CLOSING=colored(cells, bytes([32]) * len(cells) * 3), frame=lambda rgb: colored(cells, rgb))


main = keyboard("18f8 1 scope us")
ID, RELEASE, INTERFACE, LIGHTS, ANSWERS, OPENING, CLOSING, VERSION, frame = (
    getattr(main, name) for name in "ID RELEASE INTERFACE LIGHTS ANSWERS OPENING CLOSING VERSION frame".split())
OTHERS = [("0b05:18f8", "0100", 0), ("0b05:18f8", "0100", 2), ("1532:18f8", "0100", 1), ("0b05:18f9", "0100", 1), ("0b05:1ace", "0100", 1),
          ("0b05:1ace", "0100", 2), ("0b05:19b6", "0100", 1), ("0b05:1945", "0100", 1), ("0b05:197b", "0100", 1), ("0b05:184d", "1103", 1)]
STRANGERS = [(["o 001212 1212"], [ASK])]  # it stops before the region
ANSWERS_ALL = True
GAP, FPS = 1, 25  # ms between reports, frames in a second: chosen by this project
MARK = 6  # a frame begins with Esc, number 0


def part(light, rgb):
    """Always the whole frame."""
    return frame(rgb)


MORE = [keyboard(line) for line in """
1875 1 flare us\n18af 1 flare de\n18cf 1 flare us\n194b 1 k7 us\n18aa 1 k7 uk
18f8 1 scope uk\n1951 1 scope us\n1b12 1 scope de\n19f6 1 scope us\n19f8 1 scope uk
190c 1 tkl us\n1954 1 tkl uk\n1a05 1 tkl us\n19d0 1 tkl us
1ab3 1 scope2 us\n1ab5 1 scope2 uk\n1aae 1 scope2-96 us\n1aae 1 scope2-96 no\n1b78 1 scope2-96rx us\n1b78 1 scope2-96rx uk
19fe 1 flare2 us\n19fe 1 flare2 uk\n19fc 1 animate us\n19fc 1 animate uk\n1a83 1 azoth us\n1a85 1 azoth uk\n193c 1 falchion us\n193e 1 falchion uk
1945 2 k1 us\n1899 2 k1 uk\n1b30 1 k3-2 uk\n1c5e 1 k3-2 us""".split("\n") if line]

KNOWN = {n for iso in (False, True) for n in grid("scope", iso)} - {None}
one = 0xC0, 0x81, 1, 0
NEVER = [
    out(0x50, 0x55),                                                      # save
    out(0x51, 0x2C, 0, 0, 0, 100, 0, 0, 2, 255), out(0x51, 0x2C, 4, 2, 30, 100, 1, 0, 2), out(0x51, 0x28, 0, 0, 1), out(0x51, 0x91),  # effects
    out(0x51, 0, 0, 0, 1), out(0x51, 0x20, 0x1F, 0, 0x32), out(0x51, 0x18, 2, 0, 0x1F), out(0x53, 0x1F, 1, 0, 0xFF),  # profile, keys, macro
    out(0x51, 0x37, 0, 0, 20), out(0x51, 0x38, 0, 0, 3), out(0x12), out(0x12, 1), out(0x21), out(0x12, 0x12, 1),  # battery, questions
    out(0x40, 0x60), out(0x41, 1), out(0x41, 3), out(0x41), out(0x10, 1),  # only for the Claymore
    out(0x61, 0, 0, 0, 1), out(0x63), out(0x68, 0, 0, 0, 50), out(0x69, 0, 0, 0, 1), out(0x6A, 1),  # little screen of the Azoth
    out(0xC0, 0x81), out(0xC0, 0x81, 16, 0), out(0xC0, 0x81, 1, 1), out(0xC0, 0x80, 1, 0), out(0xC0, 0x81, 255, 0),
    out(*one, 0x0D, 1, 2, 3), out(*one, 0xFF, 1, 2, 3), out(*one, 0xB8, 1, 2, 3), out(0xC0, 0x81, 2, 0, 0, 1, 2, 3, 0x06), out(*one, 0, 1, 2, 3, 1),
    ("o", bytes(65)), ("o", out(*one)[1][:64]), ("o", out(*one)[1] + b"\0"), ("o", b"\1" + out(*one)[1][1:]), ("f", out(*one)[1]), ("a", out(*one)[1]),
    ("f", ASK[1]), ("o", b"")]


def valid(way, r):
    """Whether the sources know such a report for this keyboard with US or ISO keys."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if (way, bytes(r)) == ASK:
        return True
    end = 5 + r[3] * 4
    return r[1:3] == b"\xC0\x81" and 1 <= r[3] <= 15 and r[4] == 0 and set(r[5:end:4]) <= KNOWN and not any(r[end:])
