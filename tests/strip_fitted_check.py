#!/usr/bin/env python3
"""Checks that the C part which divides a picture into the pieces of a strip gives what the Python code gives:  python3 tests/strip_fitted_check.py [seconds]

Pass criterion, written before the first run:
    known    by hand: 0 0 0 9 9 in two pieces stays as it is; 0 0 10 90 in two pieces is 3 3 3 90, as (0 + 0 + 10) / 3 = 3.33; 1 2 in one piece is
             2 2, as Python rounds 1.5 to the even neighbor, and 2 3 is 2 2 too
    same     colors and borders are equal, to the last bit, for each of at least 3000 pictures in films of 12, on strips of 1 to 1000 chips
    memory   the same films under gcc's address and undefined-behavior checks: no complaint
    refused  borders that no picture can have are refused by the C part, nothing is written, and fitted() still gives what Python gives
    broken   a copy of the C part with one comparison changed must be noticed by `same`
"""
import colorsys
import ctypes
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from v4.devices.network import banlanx  # noqa: E402
from v4.system import setup  # noqa: E402

SOURCE, failed = ROOT / "v4/native/strip.c", []
SECONDS = float(sys.argv[1]) if sys.argv[1:] and sys.argv[1] != "inside" else 15


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)
    if not ok:
        failed.append(name)


def films(rng):
    """(how many pieces, whether the borders are kept, 12 pictures one after the other)"""
    def rainbow(n, k, s):
        return [tuple(round(255 * v) for v in colorsys.hsv_to_rgb((i / n * s + k) % 1, 1, 1)) for i in range(n)]
    makers = (rainbow, lambda n, k, s: [tuple(rng.randrange(256) for _ in range(3)) for _ in range(n)],
              lambda n, k, s: [rng.choice([(0, 0, 0), (255, 255, 255), (1, 0, 0), (10, 10, 10)]) for _ in range(n)],
              lambda n, k, s: [(int(255 * i / n), int(127 + 127 * k), 0) for i in range(n)],
              lambda n, k, s: [tuple(min(255, max(0, v + rng.randrange(-3, 4))) for v in c) for c in rainbow(n, k, s)],
              lambda n, k, s: [(255, 255, 255) if i == int(k * n) else (0, i % 3, 0) for i in range(n)])
    while True:
        make, n, s, step = rng.choice(makers), rng.choice([1, 2, 3, 13, 14, 15, 30, 87, 87, 87, 150, 449, 1000]), 3 * rng.random(), .05 * rng.random()
        yield rng.choice([banlanx.most(n), banlanx.most(n), 14, 1, 2, 5]), rng.random() < .8, [make(n, k * step % 1, s) for k in range(12)]


def other(seconds):
    """(pictures compared, how many were not the same)"""
    rng, end, count, bad = random.Random(5), time.monotonic() + seconds, 0, 0
    for most, keep, pictures in films(rng):
        ours, theirs = [], []
        for colors in pictures:
            a, b = banlanx.fitted(colors, most, *[ours] * keep), banlanx._fitted(colors, most, *[theirs] * keep)
            count += 1
            bad += a != b or ours != theirs
        if time.monotonic() > end:
            return count, bad


def built(place, change=lambda text: text, *more):
    text = change(SOURCE.read_text())
    (place / "strip.c").write_text(text)
    subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", *more, "-shared", "-fPIC", "-o", place / "strip.so", place / "strip.c"], check=True)
    return place / "strip.so"


if sys.argv[1:2] == ["inside"]:  # with another build of the C part
    setup.build_driver = lambda name: Path(sys.argv[2])
    many, bad = other(float(sys.argv[3]))
    print(many, bad)
    sys.exit(bool(bad) or banlanx._native() is None)

check("built", banlanx._native() is not None)
gray = lambda *values: [(v, v, v) for v in values]  # noqa: E731
got = [[c[0] for c in f(gray(*v), n)] for f in (banlanx.fitted, banlanx._fitted) for v, n in (((0, 0, 0, 9, 9), 2), ((0, 0, 10, 90), 2), ((1, 2), 1), ((2, 3), 1))]
check("known", got == 2 * [[0, 0, 0, 9, 9], [3, 3, 3, 90], [2, 2], [2, 2]], str(got))
many, bad = other(SECONDS)
check("same", many >= 3000 and not bad, f"{many} pictures, {bad} other")

with tempfile.TemporaryDirectory() as folder:
    place = Path(folder)
    asan = subprocess.run(["cc", "-print-file-name=libasan.so"], capture_output=True, text=True).stdout.strip()
    run = subprocess.run([sys.executable, __file__, "inside", built(place, lambda t: t, "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover"), "8"], capture_output=True, text=True,
                         env={**os.environ, "LD_PRELOAD": asan, "ASAN_OPTIONS": "detect_leaks=0"})
    check("memory", run.returncode == 0, (run.stdout + run.stderr)[-300:].strip())
    wrong = built(place, lambda t: t.replace("if (losses[i] < losses[at])", "if (losses[i] <= losses[at])"))
    run = subprocess.run([sys.executable, __file__, "inside", wrong, "4"], capture_output=True, text=True)
    check("broken", run.returncode == 1 and int(run.stdout.split()[1]) > 0, f"pictures, other ones: {run.stdout.strip()} {run.stderr[-200:]}")

native, colors, ok = banlanx._native(), [(i, 2 * i, 0) for i in range(20)], True
for borders in ([1, 20], [0, 5, 5, 20], [0, 30], [0, -3, 20], [0, 9, 4, 20]):
    memory, known, out = (ctypes.c_int * 21)(*borders), ctypes.c_int(len(borders)), ctypes.create_string_buffer(b"x" * 60, 60)
    ok &= native(bytes(v for c in colors for v in c), 20, 5, 100., 2.5, memory, known, out) == -1 and out.raw == b"x" * 60 and list(memory[:len(borders)]) == borders
for count, most, known in ((0, 5, 0), (20, 0, 0), (20, 5, 22), (20, 5, -1), (-1, 5, 0), (10 ** 6, 5, 0)):
    ok &= native(bytes(60), count, most, 100., 2.5, (ctypes.c_int * 21)(), ctypes.c_int(known), ctypes.create_string_buffer(60)) == -1
check("refused", ok and banlanx.fitted([], 5) == banlanx._fitted([], 5) == [])
print(f"Strip fitted check: {'FAIL in ' + ', '.join(failed) if failed else 'PASS'}")
sys.exit(bool(failed))
