"""What a Fnatic Streak or miniStreak should get, written from OpenRGB (commit a4d6ce27), FnaticStreakController:
FnaticStreakController.cpp lines 128-170 (a message cut into reports) and 186-267 (direct colors), the lights from RGBController_FnaticStreak.cpp
lines 69-195 and 201-309, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, spoiled

FORMS = {"": dict(ID="2f0e:0101", COUNT=124), "mini": dict(ID="2f0e:0102", COUNT=106)}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE, LIGHTS = "", 1, GRID
DESCRIPTOR = descriptor(0xFF00, 1, ("i", 64, 0), ("o", 64, 0))  # made up, apart from the size: the source asks for no page
# After closing it goes back to the effect of its profile by itself: the source has to send something at least every half second.
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0
BLIND = True  # OpenRGB, leddy (XanClic, fd259425) and SignalRGB's plugins read nothing from it and name the interface only
GAP, FPS = 1, 20  # chosen by this project: the source has no pause
MARK = 10  # bytes in front of the first color
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
EXTRA = {"FnLock": 2, "MuteMic": 18, "Gaming": 19, "MuteSpk": 20, "Volume": 21}  # cells of the first row. The signature plate shows F8.
BOTH = r"""FnLock Esc ` Tab Caps LShift LCtrl F1 1 Q A LShift Win F2 2 W S Z LAlt F3 3 E D X -- F4 4 R F C -- F5 5 T G V Space F6 6 Y H B -- F7 7 U J N --
F8 8 I K M -- F9 9 O L , RAlt 0 - P ; . / F10 = [ ' -- Fn F11 -- ] Enter RShift Menu F12 Bksp \ Enter RCtrl ← ↓ → ↑ Del Ins Prt""".split()  # 0 to 90
KEYS = {"": BOTH + """MuteMic MuteSpk Scr Hm End PgD Gaming Pau PgU KPNum KP7 KP4 KP1 KP0 KP2 KP5 KP8 KP/ KP* KP9 KP6 KP3 KP. KPEnt KP+ KP-
-- Volume -- F8 -- -- --""".split(), "mini": BOTH + "-- -- Scr Hm End PgD -- Pau PgU -- -- -- F8 -- --".split()}


def message(data, places={}):
    """Command, length and offset in three bytes each, then 57 bytes of the message; the command is also its first byte."""
    return [("o", pad(65, [0, data[0], *len(data).to_bytes(3, "little"), *at.to_bytes(3, "little"), *data[at:at + 57]]),
             {8 + i - at: index for i, index in places.items() if at <= i < at + 57}) for at in range(0, len(data), 57)]


def direct(count, variant):
    lights = [EXTRA[key] if key in EXTRA else cells([key])[0] for key in KEYS[variant]]
    assert len(lights) == count
    return message(bytes([0x0F, 3]) + bytes(count * 3), {2 + i * 3 + c: light * 3 + c for i, light in enumerate(lights) if light is not None for c in range(3)})


ALIVE = message(b"\x07")[0][:2]  # the source keeps the colors with this instead of a frame. It may, this project repeats the frame.


def never(count):
    effects = [bytes([5, profile, 2, *effect]) for profile in range(1, 5) for effect in (
        [6, 0, 255, 0, 0, 50], [7, 1, 0, 0, 0, 50, 1], [9, 0, 1, 2, 3, 50, 1], [10, 0, 1, 2, 3, 50, 1], [11, 2, 1, 2, 3, 50, 3], [12, 6, *bytes(40)], [13, 1, 6, *bytes(41)])]
    wrong = [*effects, b"\x13", *(bytes([4, profile]) for profile in range(5)), *(bytes([n]) for n in range(256) if n != 7),
             *(bytes([0x0F, 3]) + bytes(more * 3) for more in (0, 1, 18, 105, 106, 107, 123, 124, 125, 140) if more != count)]  # save, profile, effects, other counts
    beyond = pad(65, [0, 0x0F, *(2 + count * 3).to_bytes(3, "little"), *(57 * len(COLORS)).to_bytes(3, "little")])
    streak65 = pad(64, [0x0F, 0x15, 0, 0, 0, 0, 0, 0x0F, 3, *[0xFF] * 16, 1, 2, 3])
    return [*(report[:2] for data in wrong for report in message(data)), *(message(bytes([0x0F, n]) + bytes(count * 3))[0][:2] for n in range(256) if n != 3),
            ("o", beyond), ("o", streak65), ("o", b"\0" + streak65), ("o", pad(65, [0])), ("o", pad(65, [0, 7])),
            ("o", ALIVE[1][:-1] + b"\1"), *spoiled(ALIVE), *(r for report in COLORS for r in spoiled(report[:2])),
            # every byte that is no color, with another value: headers, lights without a key, the end
            *(r for way, b, places in COLORS for at in range(65) if at not in places for r in [(way, b[:at] + bytes([b[at] ^ 1]) + b[at + 1:])] if not valid(*r))]


def choose(variant=""):
    """Switch this file to one of the keyboards."""
    globals().update(FORMS[variant])
    globals()["COLORS"] = direct(COUNT, variant)
    globals().update(zip(("frame", "part", "valid"), family(COLORS, also=[ALIVE], whole=True)))
    globals()["NEVER"] = never(COUNT)
    globals()["OTHERS"] = [(ID, "", 0), (ID, "", 2), ("2f0e:0105", "", 1), ("2f0e:0103", "", 1), ("1532:" + ID[5:], "", 1),  # 0105 is the Streak65, with other messages
                           (ID, "", 1, {"descriptor": descriptor(0xFF00, 1, ("i", 64, 0), ("o", 32, 0))})]


choose()
