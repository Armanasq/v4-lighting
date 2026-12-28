#!/usr/bin/env python3
"""What families_check.py does not see of the Corsair drivers, on simulated devices. No real one is touched.

    python3 tests/corsair_check.py

Pass criteria, written before the first run:

 trace      the MM700 gets, byte for byte, what Corsair's own program sent to a real one (recorded in ckb-next's issue 842), for all white
 sisters    each USB product of makers/corsair.json opens at its interface and gets the frame of tests/families/<its family>.py, but for those that families_check.py opens itself (MORE). A keyboard is
            told twice to use its own effect, 30 ms apart
 stranger   an MM700 that says it is another product: refused after that one question
 left open  an MM700 whose lights are still open: closed and opened once more, and an error if that does not help. No colors then
 alive      an unchanged frame on an MM700: nothing, and when it is due only the sign of life and the colors, not the start again
"""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from families_check import HERE, ROOT, check, colors, device, plain, results, sent, told

TRACE = ["08 01 03 00 02", "08 0D 00 01", "08 06 00 09 00 00 00 FF FF FF FF FF FF FF FF FF"]


def report(text):
    return "o", (b"\0" + bytes.fromhex(text)).ljust(65, b"\0")


def opened(driver, entry):
    error = ctypes.c_int()
    return driver.hl_open(str(entry / "node").encode(), 0x100, ctypes.byref(error), None, 0), error.value


def inside(folder):
    from v4.devices.backends import hid
    from v4.devices.products import families
    mat, driver, white = told("corsair_mm700"), hid.load("corsair_mm700"), b"\xff" * 9
    entry = device(folder, mat, name="trace")
    handle, _ = opened(driver, entry)
    sent(entry)
    driver.hl_frame(handle, white, 9)
    got = plain(sent(entry))
    check("trace", got == [report(line) for line in TRACE], " | ".join(r[1:18].hex(" ") for _, r in got))

    wrong, products = [], json.loads((ROOT / "v4/devices/products/makers/corsair.json").read_text())["products"]
    products = [p for p in products if families()[p["family"]]["driver"] == "backends.hid"]  # memory hangs on another bus: native/bus_light_check.sh
    elsewhere = {one.ID for name in {p["family"] for p in products} if hasattr(told(name), "MORE") for kind in ("", *getattr(told(name), "VARIANTS", ()))
                 for f in [told(f"{name}@{kind}" if kind else name)] for one in (f, *f.MORE)}
    products = [p for p in products if p["id"] not in elsewhere]
    for product in products:
        number, f = product["id"], told(product["family"])
        answers = [line.replace("9b1b", number[7:] + number[5:7]) for line in f.ANSWERS]  # an MM700 says which one it is
        sister = type("Sister", (), {**vars(f), "ID": number, "ANSWERS": answers})
        entry, other = device(folder, sister, interface=product["interface"], name=number[5:]), hid.load(families()[product["family"]]["native"])
        handle, error = opened(other, entry)
        sent(entry)
        rgb = colors(f.LIGHTS)
        wanted = f.frame(rgb, number) if product["family"] == "corsair_keyboard" else f.frame(rgb)
        if not handle or other.hl_frame(handle, rgb, len(rgb)) or plain(sent(entry)) != wanted:
            wrong.append((product["name"], error))
        if product["family"] == "corsair_keyboard" and handle:
            other.hl_release(handle)
            first, second = sent(entry)
            wrong += [(product["name"], "given back too fast")] * (second[2] - first[2] < 30e6)
    check("sisters", len(products) > 10 and not wrong, f"{len(products)} products, {len(elsewhere)} more in families_check.py; {wrong or 'all as described'}")

    entry = device(folder, mat, "1b1c:1bc9", name="stranger")
    handle, error = opened(driver, entry)
    check("stranger", not handle and error == -19 and len(sent(entry)) == 1, f"error {error}")

    entry = device(folder, mat, name="left")
    (entry / "answers").write_text("o 00080d 000d03" + "00" * 61 + "\no 000805 0005" + "00" * 62 + "\n" + "\n".join(mat.ANSWERS) + "\n")
    handle, _ = opened(driver, entry)
    sent(entry)
    error, got = driver.hl_frame(handle, white, 9), plain(sent(entry))
    check("left open", error < 0 and got == [report(line) for line in (TRACE[0], TRACE[1], "08 05 01 00", TRACE[1])], f"error {error}, {len(got)} reports")

    # The same driver with 0.2 s instead of 20.
    source, slow = (ROOT / "v4/native/corsair_mm700.c").read_text(), ".again = 20000 *"
    (folder / "fast.c").write_text(source.replace(slow, ".again = 200 *"))
    subprocess.run(["cc", "-std=gnu11", "-shared", "-fPIC", "-I", ROOT / "v4/native", "-o", folder / "fast.so", folder / "fast.c"], check=True)
    fast = ctypes.CDLL(str(folder / "fast.so"))
    fast.hl_open.restype, fast.hl_open.argtypes, fast.hl_frame.argtypes = driver.hl_open.restype, driver.hl_open.argtypes, driver.hl_frame.argtypes
    entry = device(folder, mat, name="alive")
    (entry / "answers").write_text("o 000812 0012" + "00" * 62 + "\n" + "\n".join(mat.ANSWERS) + "\n")
    handle, _ = opened(fast, entry)
    fast.hl_frame(handle, white, 9)
    sent(entry)
    fast.hl_frame(handle, white, 9)
    early = sent(entry)
    time.sleep(.25)
    error, got = fast.hl_frame(handle, white, 9), plain(sent(entry))
    check("alive", slow in source and not early and not error and got == [report("08 12"), report(TRACE[2])], f"{len(got)} reports, error {error}")


def main():
    if sys.argv[1:2] == ["--inside"]:
        inside(Path(sys.argv[2]))
        return not all(results)
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        subprocess.run(["cc", "-shared", "-fPIC", "-o", folder / "fake.so", HERE / "support/fake_hid.c", "-ldl"], check=True)
        return subprocess.run([sys.executable, "-B", __file__, "--inside", folder], timeout=60, cwd=ROOT, env={
            **os.environ, "LD_PRELOAD": str(folder / "fake.so"), "XDG_CACHE_HOME": str(folder / "cache"), "XDG_RUNTIME_DIR": str(folder)}).returncode


if __name__ == "__main__":
    sys.exit(main())
