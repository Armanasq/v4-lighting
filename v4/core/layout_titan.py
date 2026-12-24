"""The keyboard of the MSI Titan GT77HX 13V: name and place of each of its 99 keys.

Measured in notebookcheck's photo from above of the US keyboard of the Titan GT77 12UHS, which their review of the
GT77 HX 13VI (691460) shows too. Its scale was taken from the 19.05 mm between letters. That gives a body 398 mm wide,
and Tom's Hardware lists 397.
"""

UNIT = 19.05


def _keys():
    """{USB HID usage code: (label, x, y)}, the middle of each key in mm from the back left corner of the laptop."""
    keys = {}

    def row(y, x, step, *names):
        for i, (label, usage) in enumerate(names):
            keys[usage] = (label, round(x + i * step, 1), y)

    def letters(text):
        return [(c, ord(c) - ord("A") + 4) for c in text]

    row(136.6, 45.7, 17.25, ("Esc", 0x29), *((f"F{i + 1}", 0x3A + i) for i in range(12)),
        ("PrtSc", 0x46), ("Ins", 0x49), ("Del", 0x4C))
    row(151.9, 60.6, UNIT, *((str((i + 1) % 10), 0x1E + i) for i in range(10)), ("-", 0x2D), ("=", 0x2E))
    row(170.9, 70.4, UNIT, *letters("QWERTYUIOP"), ("[", 0x2F), ("]", 0x30))
    row(189.9, 75.3, UNIT, *letters("ASDFGHJKL"), (";", 0x33), ("'", 0x34))
    row(209.1, 84.8, UNIT, *letters("ZXCVBNM"), (",", 0x36), (".", 0x37), ("/", 0x38))
    for label, usage, x, y in (
            ("`", 0x35, 44.3, 151.9), ("Bksp", 0x2A, 296.4, 151.9), ("Tab", 0x2B, 49., 170.9), ("\\", 0x31, 301.2, 170.9),
            ("Caps", 0x39, 51.5, 189.9), ("Enter", 0x28, 294.2, 189.9), ("Shift", 0xE1, 56.2, 209.1), ("Shift", 0xE5, 279.8, 209.1),
            ("Ctrl", 0xE0, 56.5, 228.1), ("Win", 0xE3, 84.8, 228.1), ("Alt", 0xE2, 103.9, 228.1), ("Space", 0x2C, 160.8, 228.1),
            ("AltGr", 0xE6, 217.7, 228.1), ("\\", 0x64, 236.8, 228.1), ("Ctrl", 0xE4, 254.4, 228.1), ("Fn", 0xF0, 270.8, 228.1),
            ("↑", 0x52, 303.9, 214.), ("0", 0x62, 328.8, 214.), (".", 0x63, 351.9, 214.), ("Enter", 0x58, 344.4, 229.9)):
        keys[usage] = (label, x, y)
    row(229.9, 287.4, 16.45, ("←", 0x50), ("↓", 0x51), ("→", 0x4F))
    for y, *names in ((136.6, ("*", 0x55), ("/", 0x54), ("Power", 0x66)), (150.1, ("+", 0x57), ("-", 0x56), ("Num", 0x53)),
                      (166.2, ("7", 0x5F), ("8", 0x60), ("9", 0x61)), (182.2, ("4", 0x5C), ("5", 0x5D), ("6", 0x5E)),
                      (198.1, ("1", 0x59), ("2", 0x5A), ("3", 0x5B))):
        row(y, 321., 15.45, *names)
    return keys


KEYS = _keys()
