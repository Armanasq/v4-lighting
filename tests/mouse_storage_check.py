#!/usr/bin/env python3
"""Check tests/hardware/mouse_storage.py with the simulated mouse of tests/support/fake_mouse.h and the real root program.

    python3 tests/mouse_storage_check.py        about 40 seconds; needs a C compiler. No real device is opened

Pass criteria, written before the first run. The mouse gets 2e9bff 0301ff and had ff00ff 0401ff, as the real one on 24 December:
 kept       comes back with ours: STORED
 lost       comes back with the old lighting: NOT STORED
 mixed      only the effect was kept, or a third lighting: UNCLEAR
 written    it lost ours, but the app wrote it again before it was read: UNCLEAR and not STORED
 short      gone for 1 s: UNCLEAR
 late       it answers only after the app may have written, whose wait is 3 s here: UNCLEAR
 in time    the same answer with the app's real wait, a minute since 76b5108: STORED
 same       ours and the old color agree, or nothing is ours: UNCLEAR, without unplugging
 never      nobody unplugs it, or it is not there: 1
No case may write to the mouse.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE / "tests/hardware")]
import mouse_storage as test  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="v4mouse-"))
os.environ.update(FAKE_MOUSE=str(TMP / "mouse"), FAKE_NOW="0")
OURS, OLD = "2e9bff 0301ff", "ff00ff 0401ff"
bad = []


def hold(lighting):
    data = bytearray((TMP / "mouse").read_bytes())
    data[:6] = bytes.fromhex(lighting)
    (TMP / "mouse").write_bytes(data)


def plug(number):
    (TMP / "usb/1-8").mkdir(parents=True)
    for name, text in (("idVendor", "04d9"), ("idProduct", "a31c"), ("busnum", "1"), ("devnum", number)):
        (TMP / "usb/1-8" / name).write_text(f"{text}\n")


def writes():
    return sum(int.from_bytes((TMP / "mouse").read_bytes()[at:at + 4], "little") for at in (16, 20))


def case(name, wanted, back=None, gone=3.3, wrote=False, late=0, ours=OURS):
    shutil.rmtree(TMP / "usb", ignore_errors=True)
    (TMP / "ledger").unlink(missing_ok=True)
    (TMP / "mouse").write_bytes(bytes.fromhex(OLD).ljust(2000, b"\0"))
    data = bytearray((TMP / "mouse").read_bytes())
    data[16 + 4 * 15:16 + 4 * 16] = b"\xff" * 4  # never gone while it is asked
    data[16 + 4 * 7:16 + 4 * 8] = (1000000).to_bytes(4, "little")
    (TMP / "mouse").write_bytes(data)
    plug(10)
    if ours:
        subprocess.run([TMP / "helper", "set", *ours.split()], check=True, capture_output=True)
    before, sent = writes(), 0

    def owner():
        nonlocal sent
        time.sleep(.5)
        shutil.rmtree(TMP / "usb/1-8")
        hold(back)
        time.sleep(gone)
        if wrote:  # before the script can look
            (TMP / "slow").write_text("")
        if late:
            (TMP / "deaf").write_text(str(time.time() + late))
        plug(11)
        if wrote:
            subprocess.run([TMP / "helper", "set", *OURS.split()], check=True, capture_output=True)
            sent = writes() - before
            (TMP / "slow").unlink()
    thread = threading.Thread(target=owner)
    if back:
        thread.start()
    code = test.main()
    if back:
        thread.join()
    (TMP / "deaf").unlink(missing_ok=True)
    ok = code == wanted and writes() - before == sent and bool(sent) == wrote
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} exit code {code}, {writes() - before - sent} writes by the test\n", flush=True)


try:
    subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-include", HERE / "tests/support/fake_mouse.h", f'-DDEVICES="{TMP}/usb"',
                    f'-DLEDGER="{TMP}/ledger"', "-o", TMP / "helper", HERE / "v4/native/mouse_light.c"], check=True)
    # as pkexec: it waits while the app holds the mouse, and fails while the mouse is not ready
    (TMP / "pkexec").write_text(f'#!/bin/sh\nwhile [ -e "{TMP}/slow" ]; do sleep .05; done\n[ -e "{TMP}/deaf" ] && [ "$(date +%s)" -lt '
                                f'"$(cut -d. -f1 "{TMP}/deaf")" ] && exit 1\nexec "{TMP}/helper" "$@"\n')
    (TMP / "pkexec").chmod(0o755)
    test.setup.USB, test.msi_mouse.COMMAND = TMP / "usb", [str(TMP / "pkexec")]
    case("kept", 0, OURS)
    case("lost", 3, OLD)
    case("mixed", 4, "ff00ff 0301ff")
    case("mixed", 4, "ff0000 08ff00")
    case("written", 4, OLD, wrote=True)
    case("short", 4, OURS, gone=1)
    case("in time", 0, OURS, late=5)
    real, test.SOON = test.SOON, 3
    case("late", 4, OURS, late=5)
    test.SOON = real
    case("same", 4, ours="ff00ff 0301ff")
    case("same", 4, ours="")
    test.PATIENCE = 1
    case("never", 1)
    shutil.rmtree(TMP / "usb")
    test_code = test.main()
    bad += [] if test_code == 1 else ["never"]
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Mouse storage check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
sys.exit(bool(bad))
