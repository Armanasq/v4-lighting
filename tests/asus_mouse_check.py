#!/usr/bin/env python3
"""What families_check.py does not see of the driver for ASUS mice, on simulated ones. No real one is touched.

    python3 tests/asus_mouse_check.py

What a mouse tells and gets is in tests/families/asus-mouse.py. Pass criteria, written before the first run:

 refused    a mouse that says no (ff aa) twice and then answers: the same question again after at least 100 ms, then the other parts, and at the end
            what it told
 asleep     the same with two empty answers
 used up    two refusals for the first part, then only refusals for the second: 4 repeats together, the third part is not asked, it opens,
            shows colors, and all lights get 32 at the end
 foreign    100 other reports before each answer (four kinds, also one of zeros and one of a single byte): opened as if there were none
 endless    other reports without end: an error within 2 seconds after one question. A mouse that says nothing: an error after 0.3 to 0.8 s
 one limit  so many foreign reports that a part takes 0.45 to 0.75 s: a mouse with one part opens, one with three is an error within 1.5 s
 left       closed without hl_release, twice, while it tells our own colors: it is asked each time, and gets at the end what it told first
 failed     the same after an hl_release that failed because the mouse was gone
 forgotten  after a good hl_release the next opening counts anew
 others     another model on that port, and the same model on another port, get what they told themselves
 two        two of one model at once, both closed without hl_release and opened again: each gets its own
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from families_check import HERE, ROOT, check, colors, device, plain, results, sent, told

NO = "o 001203 ffaa" + "00" * 62


def inside(folder):
    from v4.devices.backends import hid
    from v4.devices.products import families
    f, driver = told("asus-mouse"), hid.load(families()["asus-mouse"]["native"])
    ours = f.mouse("197b 0 100 3 0 each each 0064010165000000 006402086c000000 0064030f73000000")  # what it tells once we have set it
    grey, rgb = f.frame(bytes([32]) * 9), colors(3)

    def mouse(name, tells=f, port="1", **files):
        entry = device(folder, tells, name=name)
        (entry / "identity").write_text(f"{tells.ID[:4]} {tells.ID[5:]} usb-0000:00:14.0-{port}/input{tells.INTERFACE}")
        for file, text in files.items():
            (entry / file).write_text(text)
        return entry

    def tell(entry, tells):
        (entry / "answers").write_text("\n".join(tells.ANSWERS) + "\n")

    def opened(entry):
        """The handle, the questions with their times, and how long it took."""
        error, begin = ctypes.c_int(), time.monotonic()
        handle = driver.hl_open(str(entry / "node").encode(), 0x100, ctypes.byref(error), None, 0)
        return handle, sent(entry), time.monotonic() - begin

    def ended(entry, handle):
        driver.hl_release(handle)
        last = plain(sent(entry))
        driver.hl_close(handle)
        return last

    def left(entry, handle):
        """Colors, then closed as after a USB error. From now on it tells these colors."""
        driver.hl_frame(handle, rgb, 9)
        driver.hl_close(handle)
        sent(entry)
        tell(entry, ours)

    for name, no in (("refused", [NO]), ("asleep", [f"o 001203{i:02x} 1203{i:02x}" + "00" * 61 for i in range(3)])):
        entry = mouse(name, answers="\n".join(no) + "\n", later="\n".join(f.ANSWERS) + "\n", then="after 3 awake")
        handle, asked, _ = opened(entry)
        waits = [(b[2] - a[2]) / 1e6 for a, b in zip(asked, asked[1:])][:2]
        last = ended(entry, handle)
        check(name, handle and plain(asked) == [f.ask(0)] * 2 + f.OPENING and min(waits) >= 100 and last == f.CLOSING,
              f"{len(asked)} questions, repeated after {waits} ms")

    entry = mouse("used", answers=NO + "\n", later=f.ANSWERS[0] + "\n" + NO + "\n", then="after 3 awake")
    handle, asked, _ = opened(entry)
    error, shown, last = driver.hl_frame(handle, rgb, 9), plain(sent(entry)), ended(entry, handle)
    check("used up", handle and plain(asked) == [f.ask(0)] * 3 + [f.ask(1)] * 3 and not error and shown == f.frame(rgb) and last == grey,
          f"asked {[r[3] for _, r, _ in asked]}, end {[r[1:10].hex(' ') for _, r in last]}")

    wrong = []
    for i, report in enumerate(("1207000000" + "28c81e3c" * 14, "00" * 64, "12", "5128000000" + "11" * 59)):
        entry = mouse(f"foreign{i}", noise=f"100 {report}")
        handle, asked, took = opened(entry)
        wrong += [(report[:8], took)] * (not handle or plain(asked) != f.OPENING or ended(entry, handle) != f.CLOSING)
    check("foreign", not wrong, wrong or "all opened")

    entry = mouse("endless", noise="-1 1207000000" + "28c81e3c" * 14)
    handle, asked, took = opened(entry)
    quiet, _, silence = opened(mouse("silent", mute=""))
    check("endless", not handle and took < 2 and plain(asked) == [f.ask(0)] and not quiet and .3 < silence < .8,
          f"error after {took:.2f} s, {len(asked)} question; silent {silence:.2f} s")

    single = f.mouse("1a70 0 100 1 1 each each 0146a0b0c0000000")
    foreign = "1207000000" + "28c81e3c" * 14
    count, control, part = 5000, None, 0
    for i in range(6):  # how many take so long depends on this computer
        if not .45 < part < .75:
            count = int(count * .6 / part) if part else count
            control, _, part = opened(mouse(f"control{i}", single, noise=f"{count} {foreign}"))
    handle, asked, took = opened(mouse("limit", noise=f"{count} {foreign}"))
    check("one limit", control and .45 < part < .75 and not handle and took < 1.5 and 1 < len(asked) < 4,
          f"one part {part:.2f} s; three: error after {took:.2f} s and {len(asked)} questions")

    entry, wrong = mouse("left", port="2"), []
    for _ in range(2):
        handle, asked, _ = opened(entry)
        wrong += [plain(asked)] * (plain(asked) != f.OPENING)
        left(entry, handle)
    handle, asked, _ = opened(entry)
    last = ended(entry, handle)
    check("left", not wrong and plain(asked) == f.OPENING and last == f.CLOSING, [r[1:10].hex(" ") for _, r in last])
    handle, _, _ = opened(entry)
    last = ended(entry, handle)
    check("forgotten", last == ours.CLOSING, [r[1:10].hex(" ") for _, r in last])

    entry = mouse("failed", port="3")
    handle, _, _ = opened(entry)
    driver.hl_frame(handle, rgb, 9)
    (entry / "gone").touch()
    error = driver.hl_release(handle)
    driver.hl_close(handle)
    (entry / "gone").unlink()
    sent(entry)
    tell(entry, ours)
    handle, _, _ = opened(entry)
    last = ended(entry, handle)
    check("failed", error < 0 and last == f.CLOSING, f"error {error}; {[r[1:10].hex(' ') for _, r in last]}")

    wrong, wired = [], f.mouse("197d 0 100 3 0 each each 0033010203000000 0134040506000000 0435070809000000")
    for name, tells, port in (("model", wired, "4"), ("port", ours, "5")):
        entry = mouse(f"first-{name}", port="4")
        left(entry, opened(entry)[0])
        entry = mouse(name, tells, port)
        last = ended(entry, opened(entry)[0])
        wrong += [(name, [r[1:10].hex(" ") for _, r in last])] * (last != tells.CLOSING)
    check("others", not wrong, wrong or "each its own")

    second = f.mouse("197b 0 100 3 0 each all 0546112233010100 = =")
    pair = [(mouse("pair-1", port="6"), f), (mouse("pair-2", second, port="7"), second)]
    handles = [opened(entry)[0] for entry, _ in pair]
    for (entry, _), handle in zip(pair, handles):
        left(entry, handle)
    handles = [opened(entry)[0] for entry, _ in pair]
    lasts = [ended(entry, handle) for (entry, _), handle in zip(pair, handles)]
    check("two", lasts == [tells.CLOSING for _, tells in pair], [[r[1:10].hex(" ") for _, r in last] for last in lasts])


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
