#!/usr/bin/env python3
"""Compares what tests/families say a device gets with what the original's own C++ code sends. No device is touched.

    OPENRGB_SRC=/path/to/OpenRGB python3 tests/original_check.py [family ...]

families_check.py compares a driver with a file in tests/families, and both were written by reading the same source. Here that source makes the
bytes itself: its controller is compiled with stand-ins for the USB library and the log, and gets the colors that frame() gets.
Pass criterion, written before the first run: for every family of ORIGINALS and each of its variants, the reports of a whole frame are the
same, byte for byte and in the same order. `as_ours` leaves out what the original sends and we don't, on purpose.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

from families_check import check, colors, results, told

SOURCE = Path(os.environ.get("OPENRGB_SRC", "")).resolve()
CM = "Controllers/CoolerMasterController/CMKeyboardController/"
CM_KEYS = [CM + "CMKeyboardAbstractController.cpp", CM + "CMKeyboardDevices.cpp", "StringUtils.cpp", "KeyboardLayoutManager/KeyboardLayoutManager.cpp",
           "RGBController/RGBControllerKeyNames.cpp"]


class Original(NamedTuple):
    files: list         # its sources; the header of the first is included
    code: str           # sends one picture, with `dev`, `info`, `leds` (value: the number of a light) and `colors`
    numbers: object = lambda f: range(f.LIGHTS)  # of the lights, by their place in the frame. -1: there is none
    as_ours: object = lambda f, reports: reports  # without those that are left out on purpose


ORIGINALS = {
    # it reads the profile once more before each effect
    "coolermaster-ck": Original([CM + "CMKeyboardV3Controller.cpp", *CM_KEYS], """
        CMKeyboardV3Controller c(dev, &info, "x");
        std::vector<mode> modes;
        c.InitializeModes(modes);
        c.SetMode(modes[0]);
        c.SetLeds(leds, colors);""", lambda f: sum(f.KEYS, []), lambda f, reports: [one for one in reports if one[1][1] != 2]),
    # it asks for the version first. Byte 9 of 56 81 and the tenth report for the SK620: see the top of that file
    "coolermaster-mk": Original([CM + "CMKeyboardV2Controller.cpp", *CM_KEYS], """
        CMKeyboardV2Controller c(dev, &info, "x");
        c.SetLeds(leds, colors);""", lambda f: sum(f.KEYS, []), lambda f, reports: [
        (way, r[:9] + bytes([10]) + r[10:] if f.DIRECT and r[1:3] == b"\x56\x81" else r) for way, r in reports[2:] if r[1:3] != b"\x56\x83" or r[3] < f.COUNT]),
}
MAIN = """
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>
#include "HEADER"

static std::vector<std::string> answers, heard;

/* What it sends goes out as a line, and the next thing it reads is what `answers` has for it: "o 000281 02..", as in tests/families. */
static int say(char way, const unsigned char *data, size_t size)
{
    std::string line(1, way);
    char two[3];
    line += ' ';
    for(size_t i = 0; i < size; i++) {
        snprintf(two, sizeof two, "%02x", data[i]);
        line += two;
    }
    puts(line.c_str());
    for(const std::string &one : answers) {
        size_t space = one.find(' ', 2);
        if(!line.compare(0, space, one, 0, space))
            heard.push_back(one.substr(space + 1));
    }
    return (int)size;
}
static int hear(unsigned char *data, size_t size)
{
    size_t got = 0;
    if(heard.empty())
        return 0;
    for(; got < size && got * 2 + 1 < heard[0].size(); got++)
        data[got] = (unsigned char)strtol(heard[0].substr(got * 2, 2).c_str(), nullptr, 16);
    heard.erase(heard.begin());
    return (int)got;
}
extern "C" {
int hid_write(hid_device *, const unsigned char *data, size_t size) { return say('o', data, size); }
int hid_send_feature_report(hid_device *, const unsigned char *data, size_t size) { return say('f', data, size); }
int hid_get_feature_report(hid_device *, unsigned char *data, size_t size) { say('a', data, size); return hear(data, size); }
int hid_read(hid_device *, unsigned char *data, size_t size) { return hear(data, size); }
int hid_read_timeout(hid_device *, unsigned char *data, size_t size, int ms) { return ms ? hear(data, size) : 0; }
int hid_get_manufacturer_string(hid_device *, wchar_t *text, size_t) { *text = 0; return 0; }
int hid_get_product_string(hid_device *, wchar_t *text, size_t) { *text = 0; return 0; }
int hid_get_serial_number_string(hid_device *, wchar_t *text, size_t) { *text = 0; return 0; }
int hid_set_nonblocking(hid_device *, int) { return 0; }
const wchar_t *hid_error(hid_device *) { return L""; }
void hid_close(hid_device *) {}
}

int main(int, char **arg)
{
    hid_device_info info = {};
    hid_device *dev = nullptr;
    std::vector<led> leds;
    std::vector<RGBColor> colors;
    unsigned value, r, g, b;
    info.path = (char *)"x";
    info.product_id = (unsigned short)strtol(arg[1], nullptr, 16);
    for(std::string line; std::getline(std::cin, line);) {
        if(sscanf(line.c_str(), "light %u %u %u %u", &value, &r, &g, &b) == 4) {
            led one;
            one.value = value;
            leds.push_back(one);
            colors.push_back(ToRGBColor(r, g, b));
        } else {
            answers.push_back(line);
        }
    }
    {CODE
    }
}
"""


def build(family, folder):
    """(the program, why it could not be built)"""
    own, main, program = ORIGINALS[family], folder / f"{family}.cpp", folder / family
    main.write_text(MAIN.replace("HEADER", Path(own.files[0]).with_suffix(".h").name).replace("CODE", own.code), encoding="utf-8")
    where = [folder, *{(SOURCE / name).parent for name in own.files}, *(SOURCE / name for name in (
        "", "RGBController", "KeyboardLayoutManager", "hidapi_wrapper", "dependencies/hidapi-win/include", "dependencies/json"))]
    run = subprocess.run(["g++", "-std=c++17", "-w", *(f"-I{path}" for path in where), "-o", program, main, *(SOURCE / name for name in own.files), "-pthread"], capture_output=True, text=True)
    return program, "\n".join(line for line in run.stderr.splitlines() if "error" in line or "undefined" in line)[:900] if run.returncode else ""


def main(names):
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "LogManager.h").write_text("#pragma once\n" + "".join(f"#define LOG_{name}(...) (void)0\n" for name in ("ERROR", "WARNING", "INFO", "VERBOSE", "DEBUG", "TRACE")))
        for family in names or ORIGINALS:
            own, (program, failed) = ORIGINALS[family], build(family, folder)
            if failed:
                check(family, False, failed)
                continue
            for variant in ("", *getattr(told(family), "VARIANTS", ())):
                f = told(f"{family}@{variant}")
                rgb = colors(f.LIGHTS)
                lights = [f"light {number} {rgb[i * 3]} {rgb[i * 3 + 1]} {rgb[i * 3 + 2]}" for i, number in enumerate(own.numbers(f)) if number >= 0]
                run = subprocess.run([program, f.ID[5:]], input="\n".join(lights + f.ANSWERS) + "\n", capture_output=True, text=True)
                theirs = [(line[0], bytes.fromhex(line[2:])) for line in run.stdout.splitlines()]
                theirs, ours = own.as_ours(f, theirs), f.frame(rgb)
                differ = next((i for i, (a, b) in enumerate(zip(ours, theirs)) if a != b), None)
                check(f"{family} {variant}".strip(), not run.returncode and ours and ours == theirs, f"{len(ours)} reports, {len(theirs)} of the original"
                      + ("" if differ is None else f"; number {differ} differs: {ours[differ][1].hex(' ')} and {theirs[differ][1].hex(' ')}"))
    print(f"Original check: {'PASS' if results and all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
    return not (results and all(results))


if __name__ == "__main__":
    if not os.environ.get("OPENRGB_SRC"):
        sys.exit("Set OPENRGB_SRC, see the top of this file")
    sys.exit(main(sys.argv[1:]))
