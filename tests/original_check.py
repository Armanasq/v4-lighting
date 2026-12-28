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
STEEL = "Controllers/SteelSeriesController/"
HYPERX = "Controllers/HyperXKeyboardController/"
ROCCAT = "Controllers/RoccatController/"
CM_KEYS = [CM + "CMKeyboardAbstractController.cpp", CM + "CMKeyboardDevices.cpp", "KeyboardLayoutManager/KeyboardLayoutManager.cpp",
           "RGBController/RGBControllerKeyNames.cpp"]


class Original(NamedTuple):
    files: list         # its sources; their headers are included
    code: str           # sends one picture, with `dev`, `info`, `leds` (value: the number of a light) and `colors`
    numbers: object = lambda f: range(f.LIGHTS)  # of the lights, by their place in the frame. -1: there is none
    as_ours: object = lambda f, reports: reports  # without those that are left out on purpose
    picture: object = lambda f: colors(f.LIGHTS)
    device: object = None  # instead of `numbers`, if the frame has other places than the device: for each light of that, its place in the frame or None


ORIGINALS = {
    # it reads the profile once more before each effect
    "coolermaster-ck": Original([CM + "CMKeyboardV3Controller.cpp", *CM_KEYS], """
        CMKeyboardV3Controller c(dev, &info, "x");
        std::vector<mode> modes;
        c.InitializeModes(modes);
        c.SetMode(modes[0]);
        c.SetLeds(leds, colors);""", lambda f: sum(f.KEYS, []), lambda f, reports: [one for one in reports if one[1][1] != 2]),
    # it asks for the version first. Byte 9 of 56 81, the tenth report and what else is left out: see the top of that file
    "coolermaster-mk": Original([CM + "CMKeyboardV2Controller.cpp", *CM_KEYS], """
        CMKeyboardV2Controller c(dev, &info, "x");
        c.SetLeds(leds, colors);""", lambda f: sum(f.KEYS, []), lambda f, reports: [
        (way, r[:9] + bytes([10]) + r[10:] if f.DIRECT and r[1:3] == b"\x56\x81" else r) for way, r in reports[2:]
        if r[1] not in (0x12, 0x42, 0x43) and r[1:3] != b"\x51\0" and (r[1:3] != b"\x56\x83" or r[3] < f.COUNT)]),
    "coolermaster-monitor": Original(["Controllers/CoolerMasterController/CMMonitorController/CMMonitorController.cpp"], 'CMMonitorController(dev, info, "x").SendDirect(colors);'),
    # it asks for the mode, sets it again, asks for its color, and leaves and enters the direct mode by what it hears; here it hears that it is static
    "coolermaster-mm712": Original(["Controllers/CoolerMasterController/CMMM712Controller/CMMM712Controller.cpp"], 'CMMM712Controller(dev, (char *)"x").SetLedsDirect(colors[0]);',
                                   as_ours=lambda f, reports: [one for one in reports if one[1][1] != 0x4C]),
    "trust-gxt180": Original(["Controllers/TrustController/TrustGXT180Controller/TrustGXT180Controller.cpp"], 'TrustGXT180Controller(dev, info, "x").SetMode(colors[0], 5, 0, 1);'),
    "msi-clutch-gm11": Original(["Controllers/MSIClutchController/MSIClutchGM11Controller/MSIClutchGM11Controller.cpp"],
                                'MSIClutchGM11Controller(dev, info, "x").SetMode(colors[0], 2, 255, 0, 0, MODE_COLORS_MODE_SPECIFIC);'),
    # strong colors only: with the others it takes another one of its seven, see the top of that file
    "msi-vigor-gk30": Original(["Controllers/MSIVigorController/MSIVigorGK30Controller.cpp"], 'MSIVigorGK30Controller(dev, info, "x").SetMode(colors, 3, 0, 0x70, MODE_FLAG_HAS_BRIGHTNESS, MODE_COLORS_PER_LED, 0);',
                               picture=lambda f: f.PURE),
    # as a feature report without the last byte, see there
    "steelseries-rival-5": Original([STEEL + "SteelSeriesRival5Controller/SteelSeriesRival5Controller.cpp", STEEL + "SteelSeriesMouseController/SteelSeriesMouseController.cpp"],
                                    'SteelSeriesRival5Controller c(dev, RIVAL_5, "x", "x"); c.UpdateLEDs(colors);', as_ours=lambda f, reports: [("o", r + bytes(65 - len(r))) for _, r in reports]),
    "steelseries-arctis-nova-3": Original([STEEL + "SteelSeriesArctisNova3Controller/SteelSeriesArctisNova3Controller.cpp"],
                                          'SteelSeriesArctisNova3Controller c(dev, info, "x"); c.SetDirect(0, colors[0]); c.SetDirect(1, colors[1]);'),
    "gigabyte-case": Original(["Controllers/GigabyteAorusPCCaseController/GigabyteAorusPCCaseController.cpp"], 'GigabyteAorusPCCaseController(dev, "x", "x").SetMode(1, {colors[0], 9, 9});'),
    # a yellow or cyan has another number there, see the top of that file
    "aorus-backlight": Original(["Controllers/GigabyteAorusLaptopController/GigabyteAorusLaptopController.cpp"], 'GigabyteAorusLaptopController(dev, info, "x").SetMode(1, 0, 50, 1, colors[0]);',
                                picture=lambda f: b"\0\xff\0"),
    # its window puts the numbers and colors together, and a thread of its own sends 08. The first two are its reset, which is left out
    "mountain-everest-60": Original(["Controllers/MountainKeyboardController/Mountain60KeyboardController.cpp"], """
        Mountain60KeyboardController c(dev, "x", "x");
        std::vector<unsigned char> all;
        for(size_t i = 0; i < leds.size(); i++)
            all.insert(all.end(), {(unsigned char)leds[i].value, (unsigned char)RGBGetRValue(colors[i]), (unsigned char)RGBGetGValue(colors[i]), (unsigned char)RGBGetBValue(colors[i])});
        c.SendDirect(4, all.data(), (unsigned)all.size());
        c.UpdateData();""", lambda f: sum(f.KEYS, []), lambda f, reports: reports[2:]),
    # without the 0 in front, see the top of that file
    "fnatic-streak65": Original(["Controllers/FnaticStreakController/FnaticStreakController.cpp"], """
        leds[0].value = 0;
        FnaticStreakController c(dev, &info, "x", FNATIC_STREAK_TYPE_65);
        c.SetLEDsDirect(leds, colors, 100);
        c.SendRGBToDevice();""", as_ours=lambda f, reports: [(way, b"\0" + r) for way, r in reports]),
    "coolermaster-gpu": Original(["Controllers/CoolerMasterController/CMR6000Controller/CMR6000Controller.cpp"], 'CMR6000Controller(dev, (char *)"x", info.product_id).SetMode(0, 0xFF, colors[0], 0, 0, 0xFF);'),
    "instant-mouse": Original(["Controllers/InstantMouseController/InstantMouseController.cpp"], """
        InstantMouseController c(dev, info, "x");
        c.SetMode(0x0A, 0, 7, 0);
        c.SendColor(colors[0]);"""),
    # it asks first which effect is shown
    "coolermaster-rgb": Original(["Controllers/CoolerMasterController/CMRGBController/CMRGBController.cpp"], 'CMRGBController(dev, (char *)"x").SetMode(0, 5, 0xFF, colors[0], 0);',
                                 as_ours=lambda f, reports: reports[2:]),
    # its brightness of 100 gets past its own limit of 64, see few_lights.c
    "glorious-model-i": Original(["Controllers/LaviewTechnologyController/LaviewTechnologyController/LaviewTechnologyController.cpp"], 'LaviewTechnologyController(dev, &info, "x").SetMode(1, 64, 0, colors.data());'),
    "aoc-amm700": Original(["Controllers/AOCMousematController/AOCMousematController.cpp"], 'AOCMousematController(dev, "x", "x").SendDirect(colors.data());'),
    "zet-blade": Original(["Controllers/ZETKeyboardController/ZETBladeOpticalController.cpp"], 'ZETBladeOpticalController(dev, "x", "x").SetLEDDirect(colors, 4);',
                          lambda f: [place if place in f.PLACES else -1 for place in range(f.LIGHTS)]),
    "witmod": Original(["Controllers/WitmodKeyboardController/WitmodKeyboardController.cpp"], """
        WitmodKeyboardController c(dev, info, "x");
        mode direct;
        direct.value = 0x0A, direct.brightness = 4, direct.speed = 0, direct.direction = 0, direct.colors_max = 0;
        c.SetMode(direct);
        c.SetLEDsData(colors, leds);""", lambda f: [number or -1 for row in f.KEYS for number in row], lambda f, reports: reports[1:]),  # without the question
    "evga-x20": Original(["Controllers/EVGAUSBController/EVGAMouseController/EVGAMouseController.cpp"], """
        EVGAMouseController c(dev, (char *)"x", info.product_id == 0x2402 ? 2 : 0, "x");
        c.SetMode(1);
        for(int i = 0; i < 3; i++)
            c.SetLed(i, 100, 0, colors[i]);""", as_ours=lambda f, reports: [(way, r if way == "f" else bytes(65)) for way, r in reports]),  # what is in the buffer that an answer goes into
    "asus-sagaris": Original(["Controllers/AsusLegacyUSBController/AsusSagarisKeyboardController/AsusSagarisKeyboardController.cpp"], '''AsusSagarisKeyboardController c(dev, "x", 0, "x");
        c.SetColor(0, RGBGetRValue(colors[0]) >> 4, RGBGetGValue(colors[0]) >> 4, RGBGetBValue(colors[0]) >> 4); c.SetMode(1, 3, 0, 0);'''),
    # each in its order of the keys, but for the places that two of them skip by themselves. What it calls unused is black here
    "hyperx-alloy": Original([HYPERX + "HyperXAlloyOriginsController/HyperXAlloyOriginsController.cpp", HYPERX + "HyperXAlloyElite2Controller/HyperXAlloyElite2Controller.cpp",
                              HYPERX + "HyperXAlloyOrigins60and65Controller/HyperXAlloyOrigins60and65Controller.cpp"], """
        if(info.product_id == 0x16E5) HyperXAlloyOriginsController(dev, "x", "x").SetLEDsDirect(colors);
        else if(info.product_id == 0x1711) HyperXAlloyElite2Controller(dev, "x", "x").SetLEDsDirect(colors);
        else HyperXAlloyOrigins60and65Controller(dev, "x", "x").SetLEDsDirect(colors);""", device=lambda f: [place for place in f.DEVICE if place is not None or f.ID in ("0951:1734", "03f0:038f")]),
    "hyperx-quadcast-s": Original(["Controllers/HyperXMicrophoneController/HyperXMicrophoneController.cpp"], """
        hidapi_wrapper calls = {};
        calls.hid_send_feature_report = hid_send_feature_report;
        calls.hid_close = hid_close;
        HyperXMicrophoneController(calls, dev, "x", "x").SendDirect(colors);"""),
    # it reads 32 colors, however many the mat has
    "hyperx-mat": Original(["Controllers/HyperXMousematController/HyperXMousematController.cpp"], """
        hidapi_wrapper calls = {};
        calls.hid_send_feature_report = hid_send_feature_report;
        calls.hid_close = hid_close;
        colors.resize(32);
        HyperXMousematController(calls, dev, "x", "x").SendDirect(colors.data());"""),
    "roccat-sense": Original([ROCCAT + "RoccatSenseAimoController/RoccatSenseAimoController.cpp"], 'RoccatSenseAimoController c(dev, (char *)"x", "x"); c.SetMode(c.GetMode().profile, 0x0B, 0, 0, colors); c.SendDirect(colors);',
                             as_ours=lambda f, reports: [(way, r[:18] + f.BEFORE[18:] if len(r) == 19 else r) for way, r in reports if way == "f"]),  # it sets the last byte to 0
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
int hid_get_indexed_string(hid_device *, int, wchar_t *text, size_t) { *text = 0; return 0; }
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
    info.manufacturer_string = info.product_string = info.serial_number = (wchar_t *)L"";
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
    main.write_text(MAIN.replace("HEADER", '"\n#include "'.join(path.name for name in own.files if (path := (SOURCE / name).with_suffix(".h")).exists())).replace("CODE", own.code), encoding="utf-8")
    where = [folder, *{path for name in own.files for path in list((SOURCE / name).parents)[:2]}, *(SOURCE / name for name in (
        "", "RGBController", "KeyboardLayoutManager", "hidapi_wrapper", "dependencies/hidapi-win/include", "dependencies/json"))]
    run = subprocess.run(["g++", "-std=c++17", "-w", *(f"-I{path}" for path in where), "-o", program, main, *(SOURCE / name for name in own.files), SOURCE / "StringUtils.cpp", "-pthread"], capture_output=True, text=True)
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
                rgb = own.picture(f)
                if own.device:
                    lights = [f"light {i} {' '.join(map(str, rgb[place * 3:place * 3 + 3] if place is not None else (0, 0, 0)))}" for i, place in enumerate(own.device(f))]
                else:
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
