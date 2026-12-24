#!/usr/bin/env python3
"""Checks the drivers for keyboards with QMK firmware against that firmware itself, and the rule that gives access to them. No real device is touched.

    QMK_SRC=... python3 tests/qmk_check.py

QMK_SRC is a folder with the few files of the firmware that FILES names (GPL-2.0-or-later, not part of this repository). They are compiled only
if they are, byte for byte, those that were read. Without it these parts say SKIP. Pass criteria, written before the first run:

 firmware   for each driver, built together with the firmware's own functions and with sanitizers:
              opening finds the number of lights (and the keys, if it can tell them) and changes nothing
              40 frames of random colors: every light shows the driver's effect, no channel is off by more than 5 of 255 from what was sent (times
              the greatest brightness of the keyboard, 200). Keychron has one brightness for all: there hue and saturation of light colors, by 8
              all black is black. Handing back leaves every value as it was
              if the keyboard takes its stored brightness again at the first picture, it is right a second later
              nothing was stored, nothing was read or written outside of an array, and no function for keys, macros or the bootloader was called
 rule       the test in setup-root.sh and setup.only() say the same: yes for QMK's descriptor, no for one with keys in any form, with a second
            application, or another usage. The same for HID LampArray. Its own job, so that "access" opens no such keyboard
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from v4.system import setup  # noqa: E402

RAW = "https://raw.githubusercontent.com/"
VIAL, KEYCHRON, QMK = (RAW + place for place in ("vial-kb/vial-qmk/dd43959ae5c08d8a28d38a1acf7b04e86b14a344/", "Keychron/qmk_firmware/57e682caa0a821e6de1b589e6f983f266151ab02/",
                                                 "qmk/qmk_firmware/8994cbebf5784968a835ca128e154bf2ea82a5c5/"))
FILES = {  # in QMK_SRC: (where it is from, start of its SHA-256)
    "color.c": (VIAL + "quantum/color.c", "afda5e7242bde4dc"), "color.h": (VIAL + "quantum/color.h", "d99ab54a015b6534"),
    "vial/vialrgb.c": (VIAL + "quantum/vialrgb.c", "f4114003495a12e3"), "vial/vialrgb.h": (VIAL + "quantum/vialrgb.h", "2b56d06b09c26a05"),
    "vial/vialrgb_effects.inc": (VIAL + "quantum/vialrgb_effects.inc", "4bcd1426ce215d69"),
    "vial/via.c": (VIAL + "quantum/via.c", "f8d0220363b944b8"), "vial/via.h": (VIAL + "quantum/via.h", "82cfa43bbc578185"),
    "keychron/keychron_rgb.c": (KEYCHRON + "keyboards/keychron/common/rgb/keychron_rgb.c", "f3d747d0ddd62f0e"),
    "keychron/keychron_rgb_type.h": (KEYCHRON + "keyboards/keychron/common/rgb/keychron_rgb_type.h", "62c887df5d0e9a2f"),
    "keychron/via.c": (KEYCHRON + "quantum/via.c", "760c38b8368f8341"), "keychron/via.h": (KEYCHRON + "quantum/via.h", "282af86241830291"),
    "qmk/via.c": (QMK + "quantum/via.c", "002f68bbe024ca3b"), "qmk/via.h": (QMK + "quantum/via.h", "fdf2231eb0ba8699"),
}
DRIVERS = {
    "vialrgb": ("vial", "-DVIAL", 104, 26, 5), "keychron": ("keychron", "-DKEYCHRON", 87, 26, 8),
    "keychron, per-key colors before": ("keychron", "-DKEYCHRON -DSHOWN=23", 87, 26, 8), "via": ("qmk", "-DVIA_ONLY", 1, 0, 5),
}  # its folder, how qmk_firmware.c is built, lights, keys, how far a channel may be off
SOURCES = Path(os.environ["QMK_SRC"]) if os.environ.get("QMK_SRC") else None
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f": {detail}" if detail else ""), flush=True)


def firmware(name, folder, build, lights, keys, far):
    with tempfile.TemporaryDirectory() as place:
        place = Path(place)
        there = {path.name for path in (*SOURCES.glob("*"), *(SOURCES / folder).glob("*"))}
        for path in (*SOURCES.glob("*.*"), *(SOURCES / folder).glob("*.*")):  # the headers that these files want and don't need here: empty ones
            for wanted in re.findall(r'#\s*include\s*["<]([^">]+)', path.read_text()):
                if wanted not in there | {"inttypes.h", "string.h", "stdint.h", "stdbool.h"}:
                    (place / wanted).parent.mkdir(parents=True, exist_ok=True)
                    (place / wanted).touch()
        flags = ["-std=gnu11", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie"]
        said = ""
        for command in (["cc", *flags, "-w", *build.split(), f"-I{place}", f"-I{SOURCES / folder}", f"-I{SOURCES}", "-c", HERE / "native/qmk_firmware.c", "-o", place / "firmware.o"],
                        ["cc", *flags, "-Wall", "-Wextra", "-Werror", *(["-DONE_BRIGHTNESS"] if folder == "keychron" else []), f'-DDRIVER="{ROOT}/v4/native/{name.split(",")[0]}.c"', HERE / "native/qmk_check.c",
                         place / "firmware.o", "-o", place / "check", "-no-pie", "-pthread", "-Wl,--unresolved-symbols=ignore-all"], [place / "check"]):
            run = subprocess.run(command, capture_output=True, text=True, timeout=60)
            if run.returncode:
                return check(name, False, (run.stdout + run.stderr)[:1500])
            said = run.stdout
    got = json.loads(said)
    check(name, (got["error"], got["lights"], got["keys"], got["untouched"], got["shows"], got["dark"], got["back"], got["stored"]) == (0, lights, keys, 1, 1, 0, 1, 0)
          and got["worst"] <= far and got["late"] <= far, f"off by at most {got['worst']}; {got['each']} messages for a frame, {got['opening']} to open; {said.strip()}")


def rule():
    script = (ROOT / "v4/system/setup-root.sh").read_text()
    raw = bytes.fromhex("0660ff 0961 a101 0962 1500 26ff00 9520 7508 8102 0963 1500 26ff00 9520 7508 9102 c0")
    lamps = bytes.fromhex("05590901a1018501c0")
    keys = {"page 7": "0507", "page 7, long": "060700", "a usage with its page": "0b04000700", "a range with its page": "1b04000700"}
    made = {**{f"{label} with {name}": (start[:-1] + bytes.fromhex(more) + start[-1:], "") for label, start in (("QMK", raw), ("lamps", lamps)) for name, more in keys.items()},
            "QMK": (raw, "ff60:0061"), "lamps": (lamps, "0059:0001"), "QMK and a keyboard": (raw + bytes.fromhex("05010906a101c0"), ""), "a keyboard first": (bytes.fromhex("05010906a101c0") + raw, ""),
            "another maker's page": (raw.replace(b"\x60\xff", b"\x61\xff", 1), ""), "another usage": (raw.replace(b"\x09\x61", b"\x09\x62", 1), ""), "a mouse": (bytes.fromhex("05010902a101c0"), ""), "nothing": (b"", "")}
    wrong = []
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "described"
        for name, usage in (("qmk_rule", "ff60:0061"), ("lamp_rule", "0059:0001")):
            text = re.search(rf"^{name}\(\).*?^PROGRAM==\"/bin/sh -c '(.*?)'\", TAG\+=\"uaccess\"$", script, re.S | re.M)[1]
            text = text.replace("$$", "$").replace("%S%p/device/report_descriptor", str(path))
            for label, (descriptor, right) in made.items():
                path.write_bytes(descriptor)
                opens = subprocess.run(["/bin/sh", "-c", text]).returncode == 0
                wrong += [(name, label, opens)] * (opens != (right == usage) or (setup.lamps(descriptor) if name == "lamp_rule" else setup.only(descriptor, usage)) != opens)
    check("rule", not wrong, f"{len(made)} descriptors, 2 rules; wrong: {wrong}")
    access = re.search(r"^allow_access\(\).*?^}", script, re.S | re.M)[0]
    possible = subprocess.run(["/bin/sh", ROOT / "v4/system/setup-root.sh", "--check", "qmk-access"], capture_output=True, text=True)
    check("a job of its own", "qmk_rule" not in access and not possible.returncode and "qmk-access" not in setup.missing() and "see which keys are pressed" in setup.JOBS["qmk-access"][1], possible.stderr)


rule()
if SOURCES:
    wrong = [name for name, (_, digest) in FILES.items() if not hashlib.sha256((SOURCES / name).read_bytes()).hexdigest().startswith(digest)]
    check("the files are those that were read", not wrong, wrong)
    for name, more in DRIVERS.items() if not wrong else ():
        firmware(name, *more)
else:
    print("SKIP  firmware: set QMK_SRC to a folder with\n" + "\n".join(f"      {name}  from {source}" for name, (source, _) in FILES.items()))
print(f"QMK check: {'PASS' if all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
sys.exit(not all(results))
