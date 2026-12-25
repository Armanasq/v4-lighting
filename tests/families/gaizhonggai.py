"""What the open source GaiZhongGai keyboards, number pads and the dial should get, written from OpenRGB (commit a4d6ce27),
GaiZongGaiKeyboardController: GaiZhongGaiController.cpp lines 149-160 (closing) and 195-257 (colors), RGBController_GaiZhongGai.cpp lines 85-233 (lights),
369-381 (commands) and 694-709 (green, red, blue), and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, soft, spoiled

EXTRA = {"Top18": 18, "Top19": 19, "Top20": 20, "Side2": 2 * 22 + 21, "Side3": 3 * 22 + 21, "Side4": 4 * 22 + 21}  # cells for the lights that are no keys
PAD = "KPEnt KP. KP0 KP3 KP2 KP1 KP6 KP5 KP4 KP+ KP9 KP8 KP7 KP- KP* KP/ KPNum "
FORMS = {
    "": dict(ID="3061:4700", KEYS=r"""LCtrl Win LAlt Space RAlt Menu Fn ← ↓ → LShift Z X C V B N M , . / RShift ↑ Caps A S D F G H J K L ; ' Enter
        Tab Q W E R T Y U I O P [ ] \ Del PgD Esc 1 2 3 4 5 6 7 8 9 0 - = Bksp Prt PgU"""),
    "42": dict(ID="3061:4701", KEYS="→ ↓ ← Fn Space LAlt Win LCtrl RShift ↑ / M N B V C X Z LShift Enter L K J H G F D S A Caps Bksp P O I U Y T R E W Q Esc"),
    "17touch": dict(ID="3061:4770", KEYS=PAD + "Side2 Side3 Side4"),
    "17": dict(ID="3061:4771", KEYS=PAD),
    "20": dict(ID="3061:4772", KEYS=PAD + "Top20 Top18 Top19"),
    "dial": dict(ID="3061:4720", KEYS=None)}  # four lights of its own: 85, 86, 87, 88 of the source
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE = "", 3
DESCRIPTOR = descriptor(0xFF00, 1, ("i", 64, 0), ("o", 64, 0))  # made up, apart from the size: the source asks for no page
RESTORE = ("o", pad(65, [0, 0xFF]))  # "Restore built-in light effect"
GET = ("o", pad(65, [0, 0x20]))  # "Get color only sends command code, and the keyboard returns LED color data" (RGBController_GaiZhongGai.cpp line 381)
ANSWERS, OPENING, CLOSING, VERSION = ["o 0020 20" + "00" * 63], [GET], [RESTORE], 0  # what the answer begins with is not shown
GAP, FPS = 2, 20  # the source waits 2 ms
MARK = 2  # bytes in front of the first color
ONCE = True  # the source repeats nothing


def colors(lights):
    """10, 11, 12, 13: each 21 x green, red, blue."""
    return [("o", pad(65, [0, 0x10 + n]), {2 + i * 3 + at: light * 3 + c for i, light in enumerate(lights[n * 21:][:21]) for at, c in enumerate((1, 0, 2))}) for n in range((len(lights) + 20) // 21)]


def never(lights):
    full = [report[:1] + (bytes([0, number]) + b"\1" * 63,) for report in COLORS[:1] for number in range(256) if not len(COLORS) > number - 0x10 >= 0]
    return [*(("o", pad(65, [0, n])) for n in range(255) if n != 0x20 and not len(COLORS) > n - 0x10 >= 0),  # other commands: 21 to 23 read, 85 to 88 are for the hubs and one measures
            *full, *(("o", pad(65, [0, n, 0, 60])) for n in (0x20, 0x85, 0x86, 0x87, 0x88)), ("o", pad(65, [0, 0xFF, 1])), ("o", RESTORE[1][:-1] + b"\1"),
            *spoiled(RESTORE), *spoiled(GET), *(r for report in COLORS for r in spoiled(report[:2])),
            # every byte that is no color, with another value: the numbers and places without a light
            *(r for way, b, places in COLORS for at in range(65) if at not in places for r in [(way, b[:at] + bytes([b[at] ^ 1]) + b[at + 1:])] if not valid(*r))]


def choose(variant=""):
    """Switch this file to one of the devices."""
    globals().update(FORMS[variant])
    lights = [EXTRA[key] if key in EXTRA else cells([key])[0] for key in KEYS.split()] if KEYS else [*range(4)]
    globals().update(LIGHTS=GRID if KEYS else 4, CHANGED=lights[-1], COLORS=colors(lights))
    globals().update(zip(("frame", "part", "valid"), family(COLORS, also=[RESTORE, GET], whole=True)))
    globals()["NEVER"] = never(lights)
    # 4710 is a light board, 4711 and 4712 are hubs with other messages
    globals()["OTHERS"] = [(ID, "", 0), (ID, "", 1), (ID, "", 2), *((f"3061:{number}", "", 3) for number in (4710, 4711, 4712, 4702, 4773)), ("1532:" + ID[5:], "", 3),
                           (ID, "", 3, {"descriptor": descriptor(0xFF00, 1, ("i", 64, 0), ("o", 32, 0))})]


choose()
