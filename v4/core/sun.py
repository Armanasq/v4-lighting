"""When and where the sun rises, worked out here: nothing is asked of the network.

    place()                          (latitude, longitude) of the city that names this computer's time zone, or a guess from its clock
    height(when, latitude, longitude)     degrees of the sun over the horizon, and its direction from north, at a time.time()
    rises(when, latitude, longitude)      the next time.time() at which its upper edge comes over a flat horizon, or None where it does not within a day

The formulas are those of the "low accuracy" sun of the Astronomical Almanac, good to a hundredth of a degree from 1950 to 2050. The city can be some hundred kilometres away: 4 minutes for each degree of longitude.
"""
import datetime
import math
import os
import re
import time
from pathlib import Path

ZONES = Path("/usr/share/zoneinfo")
EDGE = -.833  # degrees: half its width, and what the air lifts it


def _angle(text):
    """+DDMM or +DDMMSS, with three digits for the degrees of a longitude."""
    digits = text[1:]
    whole = 2 if len(digits) in (4, 6) else 3
    value = int(digits[:whole]) + int(digits[whole:whole + 2]) / 60 + int(digits[whole + 2:] or 0) / 3600
    return -value if text[0] == "-" else value


def place(zone=None):
    try:
        zone = zone or os.environ.get("TZ", "").lstrip(":") or str(Path("/etc/localtime").resolve().relative_to(ZONES.resolve()))
        for line in (ZONES / "zone.tab").read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) > 2 and parts[2] == zone and (found := re.fullmatch(r"([+-]\d{4,6}?)([+-]\d{5,7})", parts[1])):
                return _angle(found[1]), _angle(found[2])
    except (OSError, ValueError):
        pass
    # ponytail: Windows and a clock without a city. The time is right to about an hour; a place that the user sets would be better
    return 40., -time.timezone / 240


def height(when, latitude, longitude):
    n = when / 86400 - 10957.5  # days from noon of the first day of 2000
    mean, far = math.radians(280.460 + .9856474 * n), math.radians(357.528 + .9856003 * n)
    along = mean + math.radians(1.915 * math.sin(far) + .020 * math.sin(2 * far))
    tilt = math.radians(23.439 - 4e-7 * n)
    right, up = math.atan2(math.cos(tilt) * math.sin(along), math.cos(along)), math.asin(math.sin(tilt) * math.sin(along))
    turn = math.radians((280.46061837 + 360.98564736629 * n + longitude) % 360) - right
    at = math.radians(latitude)
    over = math.asin(math.sin(at) * math.sin(up) + math.cos(at) * math.cos(up) * math.cos(turn))
    way = math.atan2(-math.sin(turn), math.tan(up) * math.cos(at) - math.sin(at) * math.cos(turn))
    return math.degrees(over), math.degrees(way) % 360


def rises(when, latitude, longitude):
    step, below = 600, height(when, latitude, longitude)[0] < EDGE
    for k in range(1, 145):
        if height(when + k * step, latitude, longitude)[0] >= EDGE:
            if below:
                early, late = when + (k - 1) * step, when + k * step
                while late - early > 1:
                    middle = (early + late) / 2
                    early, late = (early, middle) if height(middle, latitude, longitude)[0] >= EDGE else (middle, late)
                return late
        else:
            below = True
    return None


if __name__ == "__main__":  # python3 -m v4.core.sun
    # NOAA's solar calculator, https://gml.noaa.gov/grad/solcalc, and the almanac: Greenwich on 21 June 2024 03:43 UTC, on 21 December 2024 08:04 UTC
    for day, hand in ((datetime.datetime(2024, 6, 21, tzinfo=datetime.timezone.utc), 3 * 60 + 43), (datetime.datetime(2024, 12, 21, tzinfo=datetime.timezone.utc), 8 * 60 + 4)):
        found = (rises(day.timestamp(), 51.48, 0.) - day.timestamp()) / 60
        assert abs(found - hand) < 2, (found, hand)
    assert abs(_angle("+3540") - 35.6667) < .001 and abs(_angle("+05126") - 51.4333) < .001 and abs(_angle("-0740023") + 74.0064) < .001
    print("ok:", *place(), time.strftime("%H:%M", time.localtime(rises(time.time(), *place()))))
