#!/usr/bin/env python3
"""Compares the temperatures and speeds that the app reads on this computer with what `sensors` of lm-sensors says, which reads them by itself.
Reading only. For a person: python3 tests/hardware/cooling_sensors.py

Passes if both list the same values under the same labels and chips, and each value of the app lies between what `sensors` said just before and just
after, with room for how fast it moves: 25 degrees for a core of the processor, 3 for any other temperature, 15 % for a speed.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.system import sensors  # noqa: E402


def theirs():
    """{(chip, "temp1"): (label, value)}, chips of one name numbered by their address, as the app numbers them by where they sit."""
    said = json.loads(subprocess.run(["sensors", "-j"], capture_output=True, text=True, check=True).stdout)
    found = {}
    names = [chip.rsplit("-", 2)[0] for chip in said]
    for chip in sorted(said):
        name = chip.rsplit("-", 2)[0]
        number = 1 + sum(1 for other in sorted(said) if other < chip and other.rsplit("-", 2)[0] == name)
        for label, files in said[chip].items():
            for file, value in files.items() if isinstance(files, dict) else ():
                if at := re.fullmatch(r"((?:temp|fan)\d+)_input", file):
                    found[f"{name} {number}" if names.count(name) > 1 else name, at[1]] = label, value
    return found


before = theirs()
rows = sensors.hardware()
after = theirs()
ours = {(row["device"], row["name"].rsplit(".", 1)[1]): row for row in rows}
bad = [f"only in one: {key}" for key in sorted(ours.keys() ^ before.keys())]
for key in sorted(ours.keys() & before.keys() & after.keys()):
    row, label, low, high = ours[key], before[key][0], *sorted((before[key][1], after[key][1]))
    if not re.fullmatch(r"(temp|fan)\d+", label) and label != row["label"]:
        bad.append(f"{key}: label {row['label']!r}, sensors says {label!r}")
    room = (25 if row["label"].startswith(("Core", "Package")) else 3) if row["unit"] == "°C" else .15 * high
    if row["value"] is None or not low - room <= row["value"] <= high + room:
        bad.append(f"{key}: {sensors.shown(row)}, sensors says {low} to {high}")
    print(f"{row['device']:<12} {row['label']:<16} {sensors.shown(row):>10}   sensors: {low:.1f} to {high:.1f}")
print("\n".join(bad))
print(f"{'FAIL' if bad or not ours else 'PASS'}  {len(ours)} values of the app, {len(before)} of sensors")
sys.exit(bool(bad) or not ours)
