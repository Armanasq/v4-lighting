#!/usr/bin/env python3
"""Logitech devices that answer in another way than the one of each family in tests/families. All are simulated.

    python3 tests/native/logitech_check.py

Pass criteria, written before the first run:
 G560       the colors of four zones are the bytes that claudiosanches/g560-led publishes for "solid ff6600", apart from our mark
            and the byte "no ramp", which are as in OpenRGB's G933 driver
 G933       says that it has no function 8 (Solaar's dump of one): its colors come all the same, with the same bytes as in OpenRGB's driver
 old        version 0 of feature 8070 knows no byte for "volatile". With function 8 it is lit, without it no color is ever sent
 mat        a Powerplay pad is asked and lit as number 7
 others     a mouse without feature 8070, a G915 X, a G515 and a device with 200 zones: an error, and nothing but the questions before
 G4         a G915 with all keys: the light in row 4, column 0 is zone 183, alone in its report, and then the frame
            ends. A whole frame lights the 117 zones that OpenRGB's G915 driver counts (full_led_count)
 busy       a device that is always busy gets each report three times, then it is an error. One that sleeps is an error at once
"""
import ctypes
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent)]
import families_check as check  # noqa: E402

VOID = bytes(16).hex()


def main(folder):
    from v4.devices.backends import hid
    driver, zones, keys = hid.load("logitech"), check.told("logitech-zones"), check.told("logitech-g915")
    receiver = check.told("logitech-receiver")
    tried = []

    def run(number, f, answers, rgb=None, new=None, interface=None):
        """(error of opening or of the first frame, reports of opening, of the frame, of one with new colors)."""
        entry = check.device(Path(folder), f, number, interface=interface, name=f"hidraw{len(tried)}")
        tried.append(number)
        (entry / "answers").write_text("\n".join(answers) + "\n")
        error = ctypes.c_int()
        handle = driver.hl_open(str(entry / "node").encode(), 0, ctypes.byref(error), None, 0)
        got = [[r for _, r in check.plain(check.sent(entry))]]
        problem = error.value
        for colors in (rgb, new) if handle else ():
            if colors:
                problem = driver.hl_frame(handle, colors, len(colors)) or problem
                got.append([r for _, r in check.plain(check.sent(entry))])
        if handle:
            driver.hl_release(handle), driver.hl_close(handle)
        else:
            got += [[bytes(20)]] * sum(map(bool, (rgb, new)))
        return problem, *got

    def color(count, version=3, dev="ff", eight=None):
        """Feature 8070 has index 4 and `count` zones, each with "off" and "fixed color"."""
        return [f"o 11{dev}000d8070 11{dev}000d0400{version:02x}", f"o 11{dev}040d 11{dev}040d{count:02x}" + VOID, f"o 11{dev}041d 11{dev}041d00000102" + VOID,
                *(f"o 11{dev}042d{zone:02x}{effect:02x} 11{dev}042d{zone:02x}{effect:02x}00{effect:02x}" + VOID for zone in range(min(count, 4)) for effect in (0, 1)),
                eight or f"o 11{dev}048d 11{dev}048d" + VOID, f"o 11{dev}043d 11{dev}043d" + VOID]

    refused = "o 11ff048d 11ffff048d07" + bytes(14).hex()
    error, _, sent = run("046d:0a78", zones, color(4), bytes.fromhex("ff6600") * 4, interface=2)
    published = [bytes.fromhex(f"11ff043a0{zone}01ff66000000000000000000000000") for zone in range(4)]
    check.check("G560", not error and len(sent) == 5 and [r[:3] + b"\x3a" + r[4:9] + b"\0" + r[10:] for r in sent[1:]] == published and all(r[3] == 0x3D and r[9] == 2 for r in sent[1:]),
                sent[1].hex(" "))
    error, _, sent = run("046d:0a5b", zones, color(2, eight=refused), bytes((1, 2, 3, 4, 5, 6)))
    check.check("G933", not error and sent[1:] == [bytes([0x11, 0xFF, 4, 0x3D, zone, 1, *rgb, 2]) + bytes(10) for zone, rgb in enumerate(((1, 2, 3), (4, 5, 6)))], sent[-1].hex(" "))
    lit = run("046d:0a87", zones, color(2, 0), bytes(range(6)))
    dark = run("046d:0a87", zones, color(2, 0, eight=refused), bytes(range(6)))
    check.check("old", not lit[0] and len(lit[2]) == 3 and dark[0] < 0 and [r[3] for r in dark[2]] == [0x8D], f"error {dark[0]}")
    error, first, sent = run("046d:c53a", receiver, color(1, 4, "07"), b"\x09\x08\x07")
    check.check("mat", not error and {r[1] for r in first + sent} == {7} and sent[-1][4:10] == bytes((0, 1, 9, 8, 7, 2)), sent[-1].hex(" "))
    wrong = [run("046d:c539", receiver, ["o 1101000d 1101000d" + VOID]), run("046d:0a5c", zones, color(200))]
    for name in b"G915 X LIGHTSPEE", b"G515 LS TKL\0\0\0\0\0", b"PRO X Wireless\0\0":
        wrong.append(run("046d:c547", keys, [keys.ANSWERS[0], "o 1101031d 1101031d" + name.hex(), *keys.ANSWERS[2:]]))
    check.check("others", all(w[0] < 0 for w in wrong) and [len(w[1]) for w in wrong] == [1, 2, 2, 2, 2], [(w[0], len(w[1])) for w in wrong])
    every = [f"o 11010b0d00{page:02x} 11010b0d00{page:02x}" + "ff" * 14 for page in range(3)]
    before = check.colors(132)
    after = before[:88 * 3] + bytes((250, 3, 128)) + before[89 * 3:]
    error, _, whole, sent = run("046d:c541", keys, every + keys.ANSWERS, before, after)
    count = sum(len([z for z in r[4::4] if z != 0xFF and z]) for r in whole[1:-1])
    check.check("G4", not error and count == 117 and sent == [bytes((0x11, 1, 11, 0x1D, 183, 250, 3, 128, 0xFF)) + bytes(11), bytes((0x11, 1, 11, 0x7D)) + bytes(16)],
                f"{count} zones lit, {[r.hex(' ') for r in sent]}")
    busy = run("046d:0a5b", zones, ["o 11ff000d 11ffff000d08" + bytes(14).hex()])
    asleep = run("046d:c539", receiver, ["o 1101000d 10018f000d0900"])
    check.check("busy", busy[0] == -16 and len(busy[1]) == 3 and asleep[0] == -121 and len(asleep[1]) == 1, (busy[0], len(busy[1]), asleep[0], len(asleep[1])))
    print(f"Logitech check: {'PASS' if all(check.results) else 'FAIL'}, {sum(check.results)} of {len(check.results)}")
    return not all(check.results)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        sys.exit(main(sys.argv[2]))
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(["cc", "-shared", "-fPIC", "-o", f"{folder}/fake.so", HERE.parent / "support/fake_hid.c", "-ldl"], check=True)
        sys.exit(subprocess.run([sys.executable, "-B", __file__, "--inside", folder], env={**os.environ, "LD_PRELOAD": f"{folder}/fake.so", "XDG_CACHE_HOME": f"{folder}/cache"}).returncode)
