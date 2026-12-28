"""What the HyperX keyboards with their lights on interface 3 should get: Alloy Origins ("" here), Alloy Elite 2 ("elite"), Alloy Origins 60 ("60") and 65
("65"). Written from OpenRGB (commit a4d6ce27), HyperXKeyboardController, and not from the driver: HyperXAlloyOriginsController.cpp lines 16 and 57 to 158,
HyperXAlloyElite2Controller.cpp lines 19 and 53 to 183, HyperXAlloyOrigins60and65Controller.cpp lines 51 to 148, and the names of the lights in each RGBController."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, rgb_at, spoiled

ALONE = True  # Linux makes no device file for this interface, see native/hid_keys.h
RELEASE, INTERFACE, LIGHTS = "0100", 3, GRID
DESCRIPTOR = descriptor(0xFF90, 0xFF00, ("f", 64, 0))  # made up
# The source repeats the colors all the time, as the device goes back by itself without them: nothing to close.
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0
GAP, FPS, AGAIN = 1, 25, 30  # chosen by this project, but that they are repeated is the source's
MARK = 10
BLIND = True  # the source asks for nothing but number and interface, so another device with both can't be told from it
FORMS = {  # number, byte 9 of the first report, how many reports follow, and the keys in their order. "--": no light
    "": ("0951:16e5", 9, 9, r"""Esc ` Tab Caps LShift LCtrl LShift 1 Q A Z Win F1 2 W S X LAlt F2 3 E D C -- F3 4 R F V -- F4 5 T G B Space F5 6 Y H N -- F6 7 U J M
        -- F7 8 I K , RAlt F8 9 O L . -- F9 0 P ; / Fn F10 - [ ' -- -- F11 = ] Enter RShift Menu F12 Bksp \ Enter RShift RCtrl Prt Ins Del -- -- ← Scr Hm End -- ↑ ↓
        Pau PgU PgD -- -- → -- KPNum KP7 KP4 KP1 KP0 -- KP/ KP8 KP5 KP2 -- -- KP* KP9 KP6 KP3 KP. -- KP- KP+ -- -- KPEnt"""),
    "elite": ("0951:1711", 0, 9, r"""Esc ` Tab Caps LShift LCtrl LShift 1 Q A Z Win F1 2 W S X LAlt F2 3 E D C -- F3 4 R F V -- F4 5 T G B Space F5 6 Y H N -- F6 7 U J M
        -- F7 8 I K , RAlt F8 9 O L . Menu F9 0 P ; / Fn F10 - [ ' -- -- F11 = ] Enter -- -- F12 Bksp \ Enter RShift RCtrl Prt Ins Del -- -- ← Scr Hm End -- ↑ ↓
        Pau PgU PgD -- -- → -- KPNum KP7 KP4 KP1 KP0 -- KP/ KP8 KP5 KP2 -- Mute KP* KP9 KP6 KP3 KP. Prev KP- KP+ Play Next KPEnt
        Strip1 Strip2 Strip3 Strip4 Strip5 Strip6 Strip7 Strip8 Strip9 Strip10 Strip11 Strip12 Strip13 Strip14 Strip15 Strip16 Strip17 Strip18"""),
    "60": ("0951:1734", 5, 5, r"""-- Esc 1 2 3 4 5 6 7 8 9 0 - = -- Bksp Tab Q W E R T Y U I O P [ ] \ Caps A S D F G H J K L ; ' -- Enter LShift -- Z X C V B N M , . /
        -- RShift LCtrl Win LAlt Space Space Space RAlt Menu RCtrl -- -- -- Fn"""),
    "65": ("03f0:038f", 5, 5, r"""-- Esc 1 2 3 4 5 6 7 8 9 0 - = -- Bksp Tab Q W E R T Y U I O P [ ] \ Caps A S D F G H J K L ; ' -- Enter LShift -- Z X C V B N M , . /
        -- RShift LCtrl Win LAlt Space Space Space RAlt -- -- -- Fn Hm Del PgU PgD ↑ ← ↓ →""")}
VARIANTS = tuple(FORMS)[1:]


def choose(variant=""):
    number, ninth, count, keys = FORMS[variant]
    first = ("f", pad(65, [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, ninth]))
    lights = cells(keys.split())
    colors = [("f", pad(65, b"\0" + b"\x81\0\0\0" * max(1, len(some))), rgb_at(2, 4, some)) for i in range(count) for some in [lights[i * 16:][:16]]]
    frame, part, valid = family(colors, [first], whole=True)
    others = ("0951:16e6", "0951:1735", "0951:1727", "03f0:0590", "1532" + number[4:])
    globals().update(ID=number, DEVICE=lights, frame=frame, part=part, valid=valid,
                     OTHERS=[*((number, RELEASE, n) for n in (0, 1, 2)), *((some, RELEASE, 3) for some in others)], NEVER=[
        *spoiled(first), *spoiled(colors[0][:2]), ("f", pad(65, b"\0" + b"\x82\0\0\0" * 16)), ("f", b"\0" + b"\x81\0\0\0" * 17),
        *(("f", pad(65, start)) for start in ([0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 2], [0, 4, 0xF2, 0, 0, 0, 0, 0, 1, ninth], [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, ninth, 1],
                                              [0, 4, 0x53], [0, 4, 2], [0, 4, 0x23], [0, 4, 0xF3], [0, 5, 0xF2], [0, 8], [0, 0xA2], [0, 7, 0x16, 1, 0xA0])),
        ("f", pad(60, [0, 8]) + bytes([0x28, 1, 0, 0xAA, 0x55]))])
    # other marks, a color too many; the mats' number, other bytes set; what stores colors in the microphones; other registers; the reports of other HyperX keyboards


choose()
