"""The keyboard: LED position, shape and system key codes of every key, in one table.

Rows and columns are those of Razer's Chroma grid on Windows. Sent directly to a BlackWidow V4, every
key sits one column further right; the backends in devices/ take care of that.
"""

KEYS = []  # (label, row, column, x, width, Windows virtual key, X11 keycode), sizes in key units


def _row(row, column, x, keys):
    for label, width, vk, xcode in keys:
        if label is not None:
            KEYS.append((label, row, column, x, width, vk, xcode))
        column += 1
        x += width


def _plain(labels, vks, first_xcode):
    return [(label, 1, vk, first_xcode + i) for i, (label, vk) in enumerate(zip(labels, vks))]


MAIN, NAV, PAD = 1.25, 16.5, 19.75
_SKIP = (None, 0, None, None)

for _r in range(6):
    _row(_r, 0, 0, [(f"M{6 - _r}", 1, None, None)])
_row(0, 1, MAIN, [("Esc", 1, 27, 9)])
_F = [(f"F{i}", 1, 111 + i, 66 + i if i < 11 else 84 + i) for i in range(1, 13)]
for _i in range(3):
    _row(0, 3 + 4 * _i, MAIN + 2 + 4.5 * _i, _F[4 * _i:4 * _i + 4])
_row(0, 15, NAV, [("Prt", 1, 44, 107), ("Scr", 1, 145, 78), ("Pau", 1, 19, 127)])
_row(1, 1, MAIN, [("`", 1, 192, 49), *_plain("1234567890", map(ord, "1234567890"), 10),
                  ("-", 1, 189, 20), ("=", 1, 187, 21), ("Bksp", 2, 8, 22)])
_row(1, 15, NAV, [("Ins", 1, 45, 118), ("Hm", 1, 36, 110), ("PgU", 1, 33, 112)])
_row(1, 18, PAD, [("Num", 1, 144, 77), ("/", 1, 111, 106), ("*", 1, 106, 63), ("-", 1, 109, 82)])
_row(2, 1, MAIN, [("Tab", 1.5, 9, 23), *_plain("QWERTYUIOP", map(ord, "QWERTYUIOP"), 24),
                  ("[", 1, 219, 34), ("]", 1, 221, 35), ("\\", 1.5, 220, 51)])
_row(2, 15, NAV, [("Del", 1, 46, 119), ("End", 1, 35, 115), ("PgD", 1, 34, 117)])
_row(2, 18, PAD, [("7", 1, 103, 79), ("8", 1, 104, 80), ("9", 1, 105, 81), ("+", 1, 107, 86)])
_row(3, 1, MAIN, [("Caps", 1.75, 20, 66), *_plain("ASDFGHJKL", map(ord, "ASDFGHJKL"), 38),
                  (";", 1, 186, 47), ("'", 1, 222, 48), _SKIP, ("Enter", 2.25, 13, 36)])
_row(3, 18, PAD, [("4", 1, 100, 83), ("5", 1, 101, 84), ("6", 1, 102, 85)])
_row(4, 1, MAIN, [("Shift", 2.25, 160, 50), _SKIP, *_plain("ZXCVBNM", map(ord, "ZXCVBNM"), 52),
                  (",", 1, 188, 59), (".", 1, 190, 60), ("/", 1, 191, 61), _SKIP, ("Shift", 2.75, 161, 62)])
_row(4, 16, NAV + 1, [("↑", 1, 38, 111)])
_row(4, 18, PAD, [("1", 1, 97, 87), ("2", 1, 98, 88), ("3", 1, 99, 89), ("Ent", 1, None, 104)])
_row(5, 1, MAIN, [("Ctrl", 1.25, 162, 37), ("Win", 1.25, 91, 133), ("Alt", 1.25, 164, 64), _SKIP, _SKIP, _SKIP,
                  ("", 6.25, 32, 65), _SKIP, _SKIP, _SKIP, ("Alt", 1.25, 165, 108), ("Fn", 1.25, 92, 134),
                  ("Menu", 1.25, 93, 135), ("Ctrl", 1.25, 163, 105)])
_row(5, 15, NAV, [("←", 1, 37, 113), ("↓", 1, 40, 116), ("→", 1, 39, 114)])
_row(5, 19, PAD, [("0", 2, 96, 90), (".", 1, 110, 91)])

WIDTH = PAD + 4
WINDOWS_KEYS = {vk: (row, column) for _, row, column, _, _, vk, _ in KEYS if vk}
X11_KEYS = {code: (row, column) for _, row, column, _, _, _, code in KEYS if code}
WINDOWS_KEYS[226] = X11_KEYS[94] = (4, 2)  # the extra key beside left Shift on ISO keyboards
# The keys that type a character, by the scan code that a keyboard sends for the place, {scan code: (row, column)}. Linux's codes are these, 8
# higher. Which of them is Q, Z or ";" depends on the layout that the user has chosen.
TYPING = {code - 8: place for code, place in X11_KEYS.items() if code - 8 in {*range(2, 14), *range(16, 28), *range(30, 42), *range(43, 54), 86}}


def key_name(label, column):
    """A key's name in a look: its label, or Space, LShift and RShift (also Ctrl and Alt), and KP before
    what is on the number pad."""
    if label in ("Shift", "Ctrl", "Alt"):
        return "LR"[column > 7] + label
    return ("KP" + label if column >= 18 else label) or "Space"


def _group(row, x):
    return "side" if x < 1 else "numpad" if x >= PAD else "navigation" if x >= NAV else "function" if row == 0 else "main"


NAMES = {key_name(label, column): (row, column) for label, row, column, *_ in KEYS}
KEY_AT = {place: name for name, place in NAMES.items()}
# USB HID usage codes of the keys (HID Usage Tables, page 0x07), which every maker's keyboard shares.
_USAGES = {4: "A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 1 2 3 4 5 6 7 8 9 0 Enter Esc Bksp Tab Space - = [ ] \\",
           0x33: "; ' ` , . / Caps F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau Ins Hm PgU Del End PgD → ← ↓ ↑ KPNum",
           0x54: "KP/ KP* KP- KP+ KPEnt KP1 KP2 KP3 KP4 KP5 KP6 KP7 KP8 KP9 KP0 KP.", 0x65: "Menu",
           0xE0: "LCtrl LShift LAlt Win RCtrl RShift RAlt Fn"}  # right Win is where this keyboard has Fn
USAGES = {first + i: NAMES[name] for first, names in _USAGES.items() for i, name in enumerate(names.split())}
USAGES[0x64] = WINDOWS_KEYS[226]
# The blocks of keys a look can aim at. "side" is the column of M keys.
GROUPS = {"main": [], "function": [], "navigation": [], "numpad": [], "side": []}
for _label, _r, _column, _x, *_ in KEYS:
    GROUPS[_group(_r, _x)].append((_r, _column))
