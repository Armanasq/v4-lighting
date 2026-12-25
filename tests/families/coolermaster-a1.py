"""What a Cooler Master LED Controller A1 should get, written from the source and not from native/coolermaster_a1.c.

OpenRGB a4d6ce27, CoolerMasterController/CMARGBGen2A1Controller: CMARGBGen2A1Controller.cpp: 1 port for 01cb and 3 for the others (line 36), RefreshPort (155),
ReadPortGeneration (195), ReadGen2Topology (236), SendRealtimePreamble (482), ExitRealtimeMode (532), SetRealtimeColors (579), RealtimeWorker (655),
SendRealtimeFrameLocked (730), SendCommandPage (1339: 65 bytes out, an answer begins like the question but with 03); RGBController_CMARGBGen2A1Controller.cpp:
SetupZones (1320: 60 lights at most), BuildRealtimeTargets (1684); the .h has the numbers; ...ControllerDetect.cpp (454): interface 1, page FF01, usage 1.

Difference: OpenRGB also asks a Gen 1 port for its layout (06) and takes that number of lights if the user gave none, and at least 6; and it asks for the firmware (B4).
What no check here sees: the first colors go out 104 ms after the second "on", "off" 10 ms after the last colors, and that OpenRGB sends "off" twice if it is not answered.
Chosen by this project and in no source: Gen 1 lights only as the user says, more than 60 are refused before anything is asked, the power limit (80% of the
maker's 2.0 A for a port and 4.5 A for all), FPS as OpenRGB's 40 ms, RELEASE, DESCRIPTOR (its page and usage are OpenRGB's), the lights in ANSWERS.
"""
from fractions import Fraction
from types import SimpleNamespace

RELEASE, INTERFACE, VERSION = "0100", 1, 0
MA = 1600, 3600  # the most mA for one port and for the whole hub, 80% of the maker's figures: 1 for a light and 20 more for each color at 255
DESCRIPTOR = bytes.fromhex("0601ff0901a101150026ff00750895400901810209019102c0")
GAP, FPS, MARK, LASTS = 0, 25, 5, 40
VARIANTS = ("mini",)
GEN1, SILENT = "Gen 1", None  # instead of the devices of a Gen 2 port: [(its bit, its lights), ...]
# WHITE, by hand: (1600 - 65) * 255 // 20 = 19571 for the 195 colors of the first port, and (1600 - 57) .. = 19673 for 171.
FORMS = {
    "": dict(ID="2516:0173", PORTS=[[(1, 20), (4, 45)], GEN1, [(2, 7)]], WHITE=100, TOLD=True, OUTPUTS=[0, 25, 0], TOO_MANY=[[0, 61, 0], [61, 61, 61]]),
    "mini": dict(ID="2516:01cb", PORTS=[[(1, 41), (2, 16)]], WHITE=115, TOLD=False, OUTPUTS=[]),
}


def report(*data):
    return "o", bytes([0, *data]).ljust(65, b"\0")


def answer(asked, *said):
    return f"o 00{bytes(asked).hex()} {bytes(said).ljust(64, bytes(1)).hex()}"


def answers(ports):
    """What the hub says about its ports, and to "on" and "off". An empty Gen 2 port may stay silent (line 184)."""
    said = [answer((0x80, 1, 2, on), 0x80, 1, 3, on) for on in (0, 1)]
    for port, devices in enumerate(ports):
        if devices is not SILENT:
            said.append(answer((0x80, 0x0B, 1, 1 << port), 0x80, 0x0B, 3, 1 << port, devices == GEN1))
        if devices and devices != GEN1:
            said.append(answer((0x80, 7, 1, 1 << port), 0x80, 7, 3, 1 << port, len(devices), *(v for device in devices for v in device)))
    return said


def opening(ports):
    return [r for port, devices in enumerate(ports) for r in [report(0x80, 0x0B, 1, 1 << port)] + [report(0x80, 7, 1, 1 << port)] * (devices not in (SILENT, GEN1))]


def targets(ports, outputs):
    """[(port, its bit, the device's bit, lights), ...]"""
    found = []
    for port, devices in enumerate(ports):
        found += [(port, 1 << port, bit, min(count, 60)) for bit, count in
                  ([(0, [*outputs, 0, 0, 0][port])] if devices == GEN1 else devices or ()) if count and (bit or devices == GEN1)]
    return found


def dimmed(found, rgb):
    """The tightest limit dims the whole frame, as in nollie.py."""
    limits, at = {None: [MA[1], 0, 0]}, 0
    for port, _, _, count in found:
        for one in (limits.setdefault(port, [MA[0], 0, 0]), limits[None]):
            one[1] += count
            one[2] += sum(rgb[at:at + count * 3])
        at += count * 3
    may, total = min((((ma - lights) * 255 // 20, total) for ma, lights, total in limits.values() if total), key=lambda one: Fraction(*one), default=(0, 0))
    return bytes(v * may // total for v in rgb) if total > may else rgb


def pieces(outer, bit, colors):
    """One device: always 60 lights in three reports. The first has 59 bytes of color, the second 62, the third 59."""
    colors = colors.ljust(180, b"\0")
    return [report(0, 9, outer, bit, 60, *colors[:59]), report(1, 9, *colors[59:121]), report(0x82, 9, *colors[121:])]


ON, OFF, BLACK = report(0x80, 1, 2, 1), report(0x80, 1, 2, 0), pieces(0xFF, 0xFF, b"")
PREAMBLE = [ON, *BLACK * 2, ON, *BLACK * 5]


def cycle(found):
    """All devices, as they go out every 40 ms."""
    def shown(rgb):
        rgb, sent = dimmed(found, rgb), []
        for _, outer, bit, count in found:
            sent += pieces(outer, bit, rgb[:count * 3])
            rgb = rgb[count * 3:]
        return sent
    return shown


def framed(found):
    return lambda rgb: PREAMBLE + cycle(found)(rgb)


def part(light, rgb):
    """The reports when only this light changed, and of a frame that is repeated: all devices, without the preamble."""
    return cycle(TARGETS)(rgb)


def repeated(rgb):
    return cycle(TARGETS)(rgb)


def after(way, r):
    """How many ms must pass after this report: only the colors have a pace, the rest waits for its answer."""
    return 2 if r[2] == 9 else 0


# By hand from the lines above.
assert [r.hex() for _, r in PREAMBLE[:4]] == ["0080010201" + "00" * 60, "000009ffff3c" + "00" * 59, "000109" + "00" * 62, "008209" + "00" * 62] and len(PREAMBLE) == 23
# Second device of port 3 with 60 lights: the first is 010203, the 20th AABBCC (its blue is in the second report), the last FEDCBA.
assert [r.hex() for _, r in cycle([(2, 4, 2, 60)])(bytes([1, 2, 3]) + bytes(54) + bytes([0xAA, 0xBB, 0xCC]) + bytes(117) + bytes([0xFE, 0xDC, 0xBA]))] == [
    "00000904023c010203" + "00" * 54 + "aabb", "000109cc" + "00" * 61, "008209" + "00" * 56 + "fedcba" + "000000"]
# The limit: two white devices with 50 lights on one port may have (1600 - 100) * 255 / 20 = 19125 together, that is 63 for each color.
assert dimmed([(0, 1, 1, 50), (0, 1, 2, 50)], b"\xff" * 300) == bytes([63]) * 300


def choose(variant=""):
    for name in ("TOO_MANY", "OWN", "CASES", "MORE"):
        globals().pop(name, None)
    globals().update(FORMS[variant])
    globals().update(TARGETS=targets(PORTS, OUTPUTS), ANSWERS=answers(PORTS), OPENING=opening(PORTS), CLOSING=[OFF])
    globals().update(LIGHTS=sum(count for *_, count in TARGETS), frame=framed(TARGETS),
                     OTHERS=[(ID, RELEASE, 0), (ID, RELEASE, 2), (ID, RELEASE, 1, {"descriptor": DESCRIPTOR.replace(b"\x06\x01\xff", b"\x06\0\xff")}), (ID, RELEASE, 1, {"descriptor": DESCRIPTOR.replace(b"\x95\x40", b"\x95\x20")}), ("1532:" + ID[5:], RELEASE, 1)]
                     # Cooler Master's small, ARGB and other hubs, its Wraith Prism, and numbers close by
                     + [("2516:" + number, RELEASE, 1) for number in ("004f", "1000", "1011", "01c8", "01ca", "01cc", "0172", "0174", "0051")])
    refused = lambda *said: [line if "0080010201" not in line else answer((0x80, 1, 2, 1), *said) for line in ANSWERS]
    globals().update(
        # No port has a generation that is known: nothing more is asked.
        STRANGERS=[([answer((0x80, 0x0B, 1, 1 << port), 0x80, 0x0B, 3, 1 << port, 2) for port in range(len(PORTS))], [report(0x80, 0x0B, 1, 1 << port) for port in range(len(PORTS))])],
        # "On" is refused, answered for something else, or not answered: no colors.
        REFUSED=[(refused(0x80, 1, 2, 1), 1), (refused(0x80, 1, 3, 0), 1), ([line for line in ANSWERS if "0080010201" not in line], 1)], NEVER=never())
    if variant:
        return
    full = [(1 << i, 60) for i in range(5)]
    cases = {"nothing on two ports, which don't answer": ([[], GEN1, []], [0, 60, 0]), "the most lights": ([full, full, full], []),
             "a port of its own above 2 A": ([[(1, 8)], [*full[:4]], GEN1], [0, 0, 1]), "more than 60 on a device": ([[(1, 70), (2, 3)], GEN1, GEN1], [0, 0, 0]),
             "Gen 2 goes by the hub and not by the user": (PORTS, [30, 25, 9]), "empty places in the list": ([[(1, 0), (2, 5), (0, 9), (8, 30)], [], [(16, 60)]], []),
             "a port without an answer": ([[(1, 12)], SILENT, GEN1], [0, 20, 33])}
    globals().update(OWN=sum(count for port, *_, count in TARGETS if PORTS[port] != GEN1),  # what the hub tells by itself
                     CASES=[dict(name=name, answers=answers(ports), outputs=told, lights=sum(count for *_, count in targets(ports, told)), opening=opening(ports),
                                 frame=framed(targets(ports, told)), closing=[OFF]) for name, (ports, told) in cases.items()],
                     MORE=[SimpleNamespace(ID="2516:01c9", RELEASE=RELEASE, INTERFACE=1, DESCRIPTOR=DESCRIPTOR, ANSWERS=ANSWERS, OPENING=OPENING, LIGHTS=LIGHTS, frame=frame, CLOSING=CLOSING)])


def never():
    wrong = [
        # effects, colors that stay, number of lights of a port, identify, generation, order of the devices, overlay
        (0x80, 3, 2, 1, 1, 1, 2, 255), (0x80, 3, 2, 0xFF, 0xFF, 0, 2, 255), (0x80, 3, 1, 1, 1), (0x80, 4, 1, 1, 1, 2), (0x80, 4, 2, 1, 1, 2), (0x80, 6, 2, 1, 2, 30), (0x80, 6, 1, 1),
        (0, 8, 2, 1, 1), (1, 8, 2, 1, 1), (2, 8, 2, 1, 1), (0x80, 8, 2, 1, 1), (0x82, 8, 2, 1, 1), (0x83, 8, 2, 1, 1), (0x80, 8, 1, 1, 1), (0x80, 0x0A, 2, 1, 1),
        (0x80, 0x0B, 2, 1, 0), (0x80, 0x0B, 2, 1, 1), (0x80, 0x0B, 2, 4, 1), (0x80, 0x0C, 1, 1, 1), (0x80, 0x0C, 2, 1, 1), (0x80, 0x0D, 2, 1, 1, 2, 4, 8, 16, 2, 1, 4, 8, 16),
        (0x80, 7, 2, 1), (0x80, 7, 2, 1, 1, 1, 20), (0x80, 0x10, 1, 1), (0x80, 0x10, 2, 1), (0x80, 0x11, 1), (0x80, 0x11, 2, 0, 0x32), (0x80, 0x11, 2, 1, 0x32),
        # save, reset, refresh, firmware, serial number, clear, layers
        (0x80, 0xB0, 2), (0x80, 0xB0, 1), (0x80, 0xB1, 2, 0), (0x80, 0xB1, 2, 1), (0x80, 0xB1, 2, 2), (0x80, 0xB2, 2, 0xFF), (0x80, 0xB2, 2, 1), (0x80, 0xB3, 2), (0x80, 0xB4, 2),
        (0x80, 0xB5, 1), (0x80, 0xB5, 2, *range(1, 33)), (0x80, 0xB6, 2), (0x80, 0xB6, 2, 1), (0x80, 0xC0, 1), (0x80, 0xC0, 2, 0), (0x80, 0xC0, 2, 1),
        # the live mode with something that no source knows, answers sent back
        (0x80, 1, 2, 2), (0x80, 1, 2, 255), (0x80, 1, 2, 1, 1), (0x80, 1, 2, 0, 1), (0x80, 1, 1), (0x80, 1, 1, 1), (0x80, 1, 3, 1), (0x80, 0x0B, 3, 1), (0x80, 7, 3, 1), (0x80,), (0x80, 0),
        (0, 1, 2, 1), (0x81, 1, 2, 1), (1, 0x0B, 1, 1), (0x80, 0x0B, 1, 0), (0x80, 7, 1, 0), (0x80, 0x0B, 1, 3), (0x80, 0x0B, 1, 0xFF), (0x80, 7, 1, 0xFF), (0x80, 7, 1, 8), (0x80, 0x0B, 1, 8),
        (0x80, 0x0B, 1, 1, 1), (0x80, 7, 1, 1, 1), (0x80, 0x0B, 1), (), (0xFF, 0xFF),
        # colors for a port or device that is not there, for several, with another number of lights, a piece that is none
        (0, 9, 0, 1, 60), (0, 9, 8, 1, 60), (0, 9, 3, 1, 60), (0, 9, 7, 1, 60), (0, 9, 0xFF, 1, 60), (0, 9, 1, 0xFF, 60), (0, 9, 1, 0, 60), (0, 9, 1, 3, 60), (0, 9, 1, 16, 60), (0, 9, 1, 32, 60),
        (0, 9, 2, 1, 60), (0, 9, 4, 1, 60), (0, 9, 0xFF, 0xFF, 0), *((0, 9, 1, 1, n) for n in (0, 1, 20, 59, 61, 255)),
        (2, 9), (0x80, 9), (0x81, 9), (0x83, 9), (3, 9), (0x82, 9, *bytes(59), 1), (0x82, 9, *bytes(61), 1)]
    good = next(r for _, r in cycle(TARGETS)(bytes([9]) * (LIGHTS * 3)))
    wrong += [(0x80, 0x0B, 1, 2), (0x80, 0x0B, 1, 4), (0x80, 7, 1, 2)] if len(PORTS) == 1 else []
    return [report(*data) for data in wrong] + [
        ("o", good[1:]), ("o", good[:-1]), ("o", good + b"\0"), ("o", b"\1" + good[1:]), ("o", OFF[1][:5]), ("o", OFF[1] + b"\0"), ("o", b""), ("o", b"\0"), ("o", good.ljust(1025, b"\0")),
        ("f", good), ("a", good), ("f", ON[1]), ("f", OFF[1]), ("a", bytes(65)), ("a", OPENING[0][1])]


def valid(way, r):
    """Whether the source knows such a report for this hub with these devices."""
    if way != "o" or len(r) != 65 or r[0]:
        return False
    if r[1] == 0x80:
        ports = [1 << port for port in range(len(PORTS))]
        return not any(r[5:]) and (r[2:4] == b"\1\2" and r[4] <= 1 or r[2:4] in (b"\x0b\1", b"\7\1") and r[4] in ports)
    if r[2] != 9:
        return False
    if r[1] == 0:
        return r[5] == 60 and (r[3], r[4]) in [(0xFF, 0xFF), *((outer, bit) for _, outer, bit, _ in TARGETS)]
    return r[1] == 1 or r[1] == 0x82 and not any(r[62:])


choose()
