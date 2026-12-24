#!/bin/sh
# Shows where the digests in steelseries_check.sh come from.
# Usage: steelseries_reference.sh <OpenRGB checkout> [ge66-lighting checkout]
#   git clone --depth 1 https://gitlab.com/CalcProgrammer1/OpenRGB
#   git clone --depth 1 https://github.com/Negraldi/ge66-lighting
# Compiles the untouched MSILaptopController.cpp of OpenRGB against stand-ins for its libraries and runs it
# in a sandbox without network, devices or home folder. No code of theirs (GPL) is part of this project.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
theirs=$(cd "$1/Controllers/MSILaptopController" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat > "$work/hidapi.h" <<'H'
#pragma once
#include <cstddef>
struct hid_device;
extern "C" int hid_send_feature_report(hid_device *, const unsigned char *, size_t);
extern "C" int hid_write(hid_device *, const unsigned char *, size_t);
extern "C" int hid_get_serial_number_string(hid_device *, wchar_t *, size_t);
extern "C" void hid_close(hid_device *);
H
cat > "$work/RGBController.h" <<'H'
#pragma once
#include <string>
#include <vector>
typedef unsigned int RGBColor; /* 0x00BBGGRR, as in OpenRGB */
#define RGBGetRValue(c) ((c) & 255)
#define RGBGetGValue(c) ((c) >> 8 & 255)
#define RGBGetBValue(c) ((c) >> 16 & 255)
#define ToRGBColor(r, g, b) ((RGBColor)((b) << 16 | (g) << 8 | (r)))
struct led { std::string name; unsigned int value; };
H
cat > "$work/StringUtils.h" <<'H'
#pragma once
#include <string>
struct StringUtils { static std::string wstring_to_string(std::wstring) { return ""; } };
H
keys=$(sed -n '/KEYS\[\] = {/,/^};/p' "$here/../../v4/native/steelseries.c" | grep -o '0x[0-9A-F]*')
bwrap --unshare-all --die-with-parent --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --tmpfs /tmp --ro-bind "$work" /stand-in --ro-bind "$theirs" /theirs --ro-bind "$here/steelseries_reference.cpp" /harness.cpp \
    --clearenv --setenv PATH /usr/bin ${DUMP:+--setenv DUMP 1} --chdir /tmp \
    sh -c 'g++ -std=c++17 -I/stand-in -I/theirs -o /tmp/run /harness.cpp /theirs/MSILaptopController.cpp && exec /tmp/run "$@"' - $keys

# The rear lights. ge66-lighting drives 1132, a relative with another number of zones. Its function gives the layout; the
# 29 zones come from M-Control-Releases v1.4.6. With DUMP set it prints the report too.
[ $# -lt 2 ] || bwrap --unshare-all --die-with-parent --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --tmpfs /tmp --ro-bind "$(cd "$2" && pwd)/ge66_lighting/model.py" /model/model.py --clearenv ${DUMP:+--setenv DUMP 1} --chdir /tmp /usr/bin/python3 -B -I -c '
import os, sys
sys.path.insert(0, "/model")
from model import direct_write
digest = 14695981039346656037
report = b"\0" + direct_write([(zone, *((at * 7 + 3) & 255 for at in range(zone * 3, zone * 3 + 3))) for zone in range(29)])
for byte in report:
    digest = (digest ^ byte) * 1099511628211 % 2 ** 64
if "DUMP" in os.environ:
    print(report.hex())
print(f"{digest:016x}")'
