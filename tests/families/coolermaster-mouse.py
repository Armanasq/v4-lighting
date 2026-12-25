"""What a Cooler Master MM530, MM720 or MM730 mouse should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  CoolerMasterController/CMMMController/CMMMController.cpp: init 297, questions 74 to 116, SetLedsDirect 199 to 215 with the places of
                   the colors from 26 to 61, SendUpdate 217 to 267, SendUsingZonesPacket 305, SendApplyPacket 318. CMMMController.h: the modes.
                   RGBController_CMMMController.cpp: "Direct" 39 to 47, the order of the lights 176 to 209.
                   CoolerMasterControllerDetect.cpp 463 to 468: interface 1, page FF00 usage 1.
 OpenRGB #2305     the report descriptor. Notes of PeriHub on #1782 and #2305: an answer begins with the two bytes of the question, and the mouse also
                   sends reports of its own (43 01); byte 4 of the answer to 52 28 is the mode.

Chosen by this project and in no source: which questions are asked, giving back what was read, GAP, FPS. RELEASE is unknown.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import spoiled

# PLACES: where the red of each light stands in the report with the number in front. The MM7xx have no light for the third place, 11.
FORMS = {"": dict(ID="2516:0141", COMMAND=0x2B, PLACES=(5, 8)),            # wheel, logo
         "mm530": dict(ID="2516:0065", COMMAND=0x2C, PLACES=(11, 5, 8)),   # wheel, buttons, logo
         "mm730": dict(ID="2516:0165", COMMAND=0x2B, PLACES=(5, 8))}
VARIANTS = tuple(FORMS)[1:]
RELEASE, INTERFACE, VERSION, GAP, FPS = "", 1, 0, 2, 20
DESCRIPTOR = bytes.fromhex("0600ff0901a1010902150026ff007508954081020903150026ff00750895409102c0")
STATIC, BREATHING, CYCLE, STARS, INDICATOR, CUSTOM, OFF = MODES = 0, 1, 2, 3, 4, 0xB0, 0xFE  # not E0, multilayer: its way back is more than a mode, so it isn't opened


def report(*start):
    return "o", bytes([0, *start]).ljust(65, b"\0")


INIT, MODE, COLORS = report(0x41, 0x80), report(0x52, 0x28), report(0x52, 0xA8)
OPENING = [INIT, MODE, COLORS]
ZONES = report(0x51, 0x30)
# Made up: the colors, and what stands after them and after the mode, there to be left out of what is sent.
READ, OTHER, REST = bytes([11, 22, 33, 44, 55, 66, 77, 88, 99]), bytes([9, 8, 7, 6, 5, 4, 3, 2, 1]), bytes([0x5A] * 8)


def select(mode):
    return report(0x51, 0x28, 0, 0, mode)


def settings(command, mode, speed=0, flag=0x20, brightness=0xFF, *colors):
    """SendUpdate. With only a mode it is what "Direct" sends for the custom mode: that has no speed, so it is the 0 of a new mode."""
    return report(0x51, command, 0, 0, mode, speed, flag, 0xFF, 0xFF, brightness, *(colors or bytes(6)), *[0xFF] * 48)


def answer(*start):
    return bytes(start).ljust(64, b"\0")


def answers(mode, colors, **other):
    """What it says. An echo for all but the questions (PeriHub). `other` are answers in place of these: mode_is, colors_are."""
    said = {MODE: other.get("mode_is", answer(0x52, 0x28, 0, 0, mode, *REST)), COLORS: other.get("colors_are", answer(0x52, 0xA8, 0, 0, *colors, *REST))}
    return [f"o {r[:3].hex()} {(said.get((way, r)) or r[1:]).hex()}" for way, r in (INIT, MODE, COLORS, ZONES, settings(COMMAND, CUSTOM), select(0), report(0x51, 0xA8))]


def without(question):
    """It is silent when asked this."""
    return [line for line in answers(STARS, READ) if not line.startswith("o " + question)]


def shown(places):
    """The report with the colors, from {place: its three bytes}."""
    r = bytearray(report(0x51, 0xA8)[1])
    for place, color in places.items():
        r[place:place + 3] = color
    return "o", bytes(r)


def closing(mode, colors):
    """The custom colors go back to where they were read: byte 4 of the answer is byte 5 of the report. Then the mode."""
    return [shown({place: colors[place - 5:place - 2] for place in PLACES}), select(mode)]


def part(light, rgb):
    """The reports when only this light changed: all colors."""
    return [shown({place: rgb[i * 3:i * 3 + 3] for i, place in enumerate(PLACES)})]


def frame(rgb):
    """All reports for the first frame: zones, the settings of the custom mode, that mode, then the colors."""
    return [ZONES, settings(COMMAND, CUSTOM), select(CUSTOM)] + part(0, rgb)


def valid(way, r):
    """Whether the sources know such a report for the lights of this mouse, apart from the lists above."""
    r = bytes(r)
    if (way, r) in (INIT, MODE, COLORS, ZONES, settings(COMMAND, CUSTOM), *map(select, MODES)):
        return True
    return (way, r) == shown({place: r[place:place + 3] for place in PLACES}) if len(r) == 65 else False


def changed(message, places):
    """The same report with other bytes in some places."""
    r = bytearray(message[1])
    for place, byte in places.items():
        r[place] = byte
    return message[0], bytes(r)


def never():
    """What must not go out."""
    direct, colors = settings(COMMAND, CUSTOM), part(0, bytes(range(1, 10)))[0]
    good = [INIT, MODE, COLORS, ZONES, direct, select(CUSTOM), colors]
    return [
        report(0x50, 0x55), report(0x50), report(0x41, 1), report(0x41, 0),  # save
        *[report(0x41, what) for what in range(256) if what not in (0, 1, 0x80)],  # other control, 03 among them
        *[report(0x52, what) for what in range(256) if what not in (0x28, 0xA8)],  # other questions: the colors of an effect, buttons 10 and 18
        *[report(0x52, COMMAND, 0, 0, mode) for mode in MODES],
        *[report(0x51, what) for what in range(256) if what not in (0x28, 0x30, 0xA8)],  # buttons 10 and others
        *[report(what, 0x80) for what in range(256) if what != 0x41], *[report(what, 0x28) for what in range(256) if what not in (0x51, 0x52)],
        *[report(what, 0xA8) for what in range(256) if what not in (0x51, 0x52)],
        # the settings of effects as OpenRGB sends them, then those of the custom mode with something else, and for the other models
        *[settings(COMMAND, mode, 0x31, flag, 0xFF, 1, 2, 3, 0, 0, 0) for mode in MODES if mode != CUSTOM for flag in (0, 0x20)],
        settings(COMMAND, CYCLE, 0x31, 0, 0x7F), changed(settings(COMMAND, STARS, 0x31, 0, 0xFF, 1, 2, 3, 4, 5, 6), {8: 0x21}),
        *[settings(COMMAND, mode) for mode in range(256) if mode != CUSTOM],
        *[changed(direct, {place: byte}) for place in range(3, 65) for byte in (1, 0x31, 0x7F) if byte != direct[1][place]],
        settings(0x2B ^ 0x2C ^ COMMAND, CUSTOM), report(0x51, COMMAND, 0, 0, CUSTOM), report(0x51, COMMAND, 0, 0, CUSTOM, 0, 0x20, 0xFF, 0xFF, 0xFF),
        # multilayer
        *[report(0x51, 0x30, 0, 0, value) for value in range(1, 256)], report(0x51, 0xA0, 1, 0, 0, 1), report(0x51, 0xA0, 1, 0, 0, 1, 0, 0, 1, 2, 3),
        *[select(mode) for mode in range(256) if mode not in MODES],
        # bytes that are 0 in the source, and on the MM720 and MM730 the color of the buttons, that have no light there
        *[changed(r, {place: byte}) for r in good if r != direct for place in range(3, 65) for byte in (1, 0xFF)
          if not (r == colors and any(at <= place < at + 3 for at in PLACES)) and not (r == select(CUSTOM) and place == 5)],
        *[changed(colors, {11: 1, 12: 2, 13: 3})] * (11 not in PLACES),
        *[wrong for r in good for wrong in (*spoiled(r), ("o", r[1][1:]), ("o", r[1][:14]), ("o", r[1] + bytes(63)), ("o", r[1][1:] + b"\0"))],
        report(), report(0xFF), report(0x51), report(0x52), report(0x41), report(0, 0x51, 0xA8), ("o", b""), ("o", b"\0"), ("f", b""), ("a", bytes(65)), ("f", bytes(65))]


def choose(variant=""):
    """Switch this file to one of the mice."""
    globals().update(FORMS[variant])
    globals().update(
        LIGHTS=len(PLACES), ANSWERS=answers(STARS, READ), CLOSING=closing(STARS, READ), NEVER=never(),
        # Still in the custom mode, with the colors of a frame. In another mode it says something else than before.
        CRASHED=answers(CUSTOM, bytes(range(1, 10))), OTHERWISE={"answers": answers(BREATHING, OTHER), "frame": frame, "closing": closing(BREATHING, OTHER)},
        # 0097 is the MM531, turned off in OpenRGB; 0101 the MM711 and 0169 the MM712, other controllers there; 003b a keyboard with the same interface
        OTHERS=[(ID, RELEASE, 0), (ID, RELEASE, 2)] + [(number, RELEASE, 1) for number in ("2516:0097", "2516:0101", "2516:0169", "2516:003b", "1532:" + ID[5:])],
        STRANGERS=[(answers(mode, READ), OPENING[:2]) for mode in range(256) if mode not in MODES][::9] + [(answers(mode, READ), OPENING[:2]) for mode in (5, 0xB1, 0xE0, 0xE1, 0xFF)] + [
            (answers(STARS, READ, mode_is=said), OPENING[:2]) for said in (  # not its answer: an event, other first bytes, a report number, too short
                answer(0x43, 1, 0, 0, 3), answer(0x52, COMMAND, 0, 0, 3), answer(0x51, 0x28, 0, 0, 3), answer(0xFF, 0x28, 0, 0, 3), answer(0, 0x52, 0x28, 0, 3), b"\x52\x28\0\0")] + [
            (answers(STARS, READ, colors_are=said), OPENING) for said in (
                answer(0x43, 1, 0, 0, *READ), answer(0x52, 0x28, 0, 0, *READ), answer(0x51, 0xA8, 0, 0, *READ), answer(0xFF, 0xA8, 0, 0, *READ), answer(0, 0x52, 0xA8, 0, *READ),
                bytes([0x52, 0xA8, 0, 0, *READ[:5]]))] + [
            (without(question), asked) for question, asked in (("005228", OPENING[:2]), ("0052a8", OPENING))])
    globals().pop("CASES", None)
    if not variant:  # families_check.py knows cases only for the family itself
        globals()["CASES"] = [{"name": f"mode {mode:02x}", "answers": answers(mode, colors), "outputs": [], "lights": LIGHTS, "opening": OPENING, "frame": frame, "closing": closing(mode, colors)}
                              for mode in MODES for colors in (OTHER, bytes(9))]


choose()
