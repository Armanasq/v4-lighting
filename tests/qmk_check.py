#!/usr/bin/env python3
"""Checks the drivers for keyboards with QMK firmware against that firmware itself, and the rule that gives access to them. No real device is touched.

    QMK_SRC=... python3 tests/qmk_check.py

QMK_SRC is a folder with the few files of the firmware that FILES names (GPL-2.0-or-later, not part of this repository). They are compiled only
if they are, byte for byte, those that were read. Without it these parts say SKIP. Pass criteria, written before the first run:

 firmware   for each driver, built together with the firmware's own functions and with sanitizers:
              opening finds the number of lights (and the keys, if it can tell them) and changes nothing
              40 frames of random colors: every light shows the driver's effect, no channel is off by more than 5 of 255 from what was sent (times
              the greatest brightness of the keyboard, 200). Keychron has one brightness for all: there hue and saturation of light colors, by 8
              all black is black, also after each single message with which it is sent again. Handing back leaves every value as it was,
              and sends nothing if no frame was sent
              if the keyboard takes its stored brightness again at the first picture, it is right a second later
              the driver runs in a process that is killed at each message from its first frame to the end of its closing, just before the keyboard gets
              it and just after. Then it is opened anew, with and without a frame of its own: all values are as they were at the beginning. One gap is
              known: a Keychron darker than 96, killed at the last messages, has its own effect, but its brightness is a little off
              after a crash too it is not opened while its light is off, nor if the memory says that it was off, and nothing is changed
              if its light is off it is not opened, and stays as it was; the same for an effect that Vial's messages have no number for
              one that answers each question, but slowly, is given up after HL_OPEN_MS, here .5 s
              nothing was stored, nothing was read or written outside of an array, and no function for keys, macros or the bootloader was called
 rule       the test in setup-root.sh and setup.only() say the same: yes for QMK's descriptor, no for one with keys in any form, with a second
            application, or another usage. The same for HID LampArray. Its own job, so that "access" opens no such keyboard
 agreed     the rule is for the keyboards that the user agreed to and no other: one after another gives both, twice gives no second line, a rule for all
            keyboards from before is gone, and whatever is not 4:4 lower hex digits is refused before anything is written, by the script and by the app
 asks       the app asks for access to exactly the keyboard that the user switched on, and one without access that he did not switch on is no reason to
            ask. Agreeing to the number and the name ("feed:0001 Test") is not agreeing to another keyboard with that number
 told       the text of the job says all of it: keys pressed, keys changed for good, macros and passwords, erased settings, new firmware. The "warn" of each
            family, two sentences at most, says that the light must be switched on before and what a light key stores until it is unplugged and after
"""
import errno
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
from v4.devices import untried  # noqa: E402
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
    "keychron, per-key colors before": ("keychron", "-DKEYCHRON -DSHOWN=23", 87, 26, 8), "keychron, dim before": ("keychron", "-DKEYCHRON -DBRIGHT=20", 87, 26, 8),
    "keychron, dim per-key colors before": ("keychron", "-DKEYCHRON -DSHOWN=23 -DBRIGHT=20", 87, 26, 8), "via": ("qmk", "-DVIA_ONLY", 1, 0, 5),
    "vialrgb, off": ("vial", "-DVIAL -DOFF", 104, 26, 5), "vialrgb, unnamed effect": ("vial", "-DVIAL -DSHOWN=5 -DNOT_OFF", 104, 26, 5),
    "keychron, off": ("keychron", "-DKEYCHRON -DOFF", 87, 26, 8), "via, off": ("qmk", "-DVIA_ONLY -DOFF", 1, 0, 5),
    "vialrgb, slow": ("vial", "-DVIAL -DSLOW -DHL_OPEN_MS=500", 104, 26, 5),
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
                        ["cc", *flags, "-Wall", "-Wextra", "-Werror", *(["-DONE_BRIGHTNESS"] if folder == "keychron" else []), *build.split(), f'-DDRIVER="{ROOT}/v4/native/{name.split(",")[0]}.c"', HERE / "native/qmk_check.c",
                         place / "firmware.o", "-o", place / "check", "-no-pie", "-pthread", "-Wl,--unresolved-symbols=ignore-all"], [place / "check"]):
            run = subprocess.run(command, capture_output=True, text=True, timeout=60, env={**os.environ, "XDG_RUNTIME_DIR": str(place)})
            if run.returncode:
                return check(name, False, (run.stdout + run.stderr)[:1500])
            said = run.stdout
    got = json.loads(said)
    if "OFF" in build or "SLOW" in build:
        return check(name, (got["error"], got["untouched"], got["stored"]) == (-errno.ETIMEDOUT if "SLOW" in build else -errno.ESHUTDOWN, 1, 0) and got["ms"] < 700, said.strip())
    check(name, (got["error"], got["lights"], got["keys"], got["untouched"], got["shows"], got["dark"], got["back"], got["stored"], got["flash"], got["idle"], got["lost"], got["lost_closing"], got["refused"])
          == (0, lights, keys, 1, 1, 0, 1, 0, 0, 0, 0, 8 if name == "keychron, dim before" else 0, 1)
          and got["worst"] <= far and got["late"] <= far, f"off by at most {got['worst']}; {got['each']} messages for a frame, {got['opening']} to open; {said.strip()}")


def rule():
    script = (ROOT / "v4/system/setup-root.sh").read_text()
    raw = bytes.fromhex("0660ff 0961 a101 0962 1500 26ff00 9520 7508 8102 0963 1500 26ff00 9520 7508 9102 c0")
    lamps = bytes.fromhex("05590901a1018501c0")
    keys = {"page 7": "0507", "page 7, long": "060700", "page 7, 4 bytes": "0707000000", "a usage with its page": "0b04000700", "a range with its page": "1b04000700"}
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


def agreed():
    script = (ROOT / "v4/system/setup-root.sh").read_text()
    functions, bad = script.removesuffix('main "$@"\n'), []
    line = re.compile(r'ATTRS\{idVendor\}=="(....)", ATTRS\{idProduct\}=="(....)", GOTO="v4_qmk_ask"')
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "rules"

        def allow(number):
            """The one function, with a rule file of its own and without udev: not the script, and never as root."""
            run = subprocess.run(["/bin/sh", "-c", functions + 'QMK_RULES=$1; reload_rules() { :; }; allow_qmk_access "$2"', "sh", path, number], capture_output=True, text=True)
            return run.returncode, [":".join(pair) for pair in line.findall(path.read_text())] if path.exists() else []
        path.write_text('SUBSYSTEM!="hidraw", GOTO="v4_qmk_end"\n' + re.search(r"^PROGRAM.*?uaccess\"$", script[script.index("qmk_rule()"):], re.M)[0] + '\nLABEL="v4_qmk_end"\n')
        steps = [allow(number) for number in ("feed:0001", "3434:0e20", "feed:0001")]
        text = path.read_text()
        for number in ("", "feed", "feed:000", "feed:00011", "FEED:0001", "feed:0001 1", 'feed:00"1', "fe*d:0001", "feed-0001", "feed:0001\n", "feed:$(id)", "....:....", "feed:0001;id"):
            job = f"qmk-access:{number}"
            bad += [job] * (allow(number)[0] == 0 or path.read_text() != text or subprocess.run(["/bin/sh", ROOT / "v4/system/setup-root.sh", "--check", job], capture_output=True).returncode != 2)
            try:
                bad += [("app", job)] * bool(setup.about(job))
            except KeyError:
                pass
    lines = [one for one in text.splitlines() if one and one[0] != "#"]
    order = [("GOTO=\"v4_qmk_end\"" in one) + 2 * ("v4_qmk_ask" in one) + 4 * one.startswith("PROGRAM") for one in lines]
    check("agreed", steps == [(0, ["feed:0001"]), (0, ["3434:0e20", "feed:0001"]), (0, ["3434:0e20", "feed:0001"])] and order == [1, 2, 2, 1, 2, 4, 0] and not bad
          and not subprocess.run(["/bin/sh", ROOT / "v4/system/setup-root.sh", "--check", "qmk-access:feed:0001"], capture_output=True).returncode, f"{steps}, {order}; wrongly taken: {bad}")


def asks():
    import families_check
    from v4.devices.backends import hid
    from v4.devices.base import NotReady
    from v4.devices.products import families
    vial, steps = families_check.told("vialrgb"), {}
    with tempfile.TemporaryDirectory() as folder:
        os.environ["V4_HIDRAW"], setup.HIDRAW, untried.PROC = folder, Path(folder), Path(folder)  # an OpenRGB that runs here now doesn't count
        one, other = (families_check.device(Path(folder), vial, number, name=f"hidraw{i}") / "node" for i, number in enumerate(("feed:0001", "feed:0003")))
        one.chmod(0), other.chmod(0)

        def fix(*on):
            try:
                return hid.find((), {"untried": list(on)})
            except NotReady as problem:
                return problem.fix
        steps["one"], steps["other"], steps["nobody"] = fix("feed:0001"), fix("feed:0003"), fix()
        steps["name"], steps["another name"] = fix("feed:0001 Test"), fix("feed:0001 Tester")
        before = setup.done("qmk-access:feed:0001")
        one.chmod(0o600)
        steps["done"] = before, setup.done("qmk-access:feed:0001"), setup.done("qmk-access:feed:0003")
    check("asks", steps == {"one": "qmk-access:feed:0001", "other": "qmk-access:feed:0003", "nobody": None, "name": "qmk-access:feed:0001", "another name": None,
                            "done": (False, True, False)}, steps)
    text = setup.about("qmk-access:feed:0001")[1]
    wanted = "see which keys are pressed", "for good", "macros", "passwords", "erase", "firmware", "every program"
    dangers = {name: families()[name]["warn"] for name in ("vialrgb", "keychron", "via")}
    short = [name for name, danger in dangers.items() if not ("light key" in danger and "unplug" in danger and "switched on" in danger and len(re.findall(r"\.(?: |$)", danger)) <= 2)]
    check("told", all(word in text for word in wanted) and not short, [word for word in wanted if word not in text] + short)


rule()
agreed()
asks()
if SOURCES:
    wrong = [name for name, (_, digest) in FILES.items() if not hashlib.sha256((SOURCES / name).read_bytes()).hexdigest().startswith(digest)]
    check("the files are those that were read", not wrong, wrong)
    for name, more in DRIVERS.items() if not wrong else ():
        firmware(name, *more)
else:
    print("SKIP  firmware: set QMK_SRC to a folder with\n" + "\n".join(f"      {name}  from {source}" for name, (source, _) in FILES.items()))
print(f"QMK check: {'PASS' if all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
sys.exit(not all(results))
