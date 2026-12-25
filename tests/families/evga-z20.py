"""What an EVGA Z20 (ANSI and UK) should get, written from OpenRGB (commit a4d6ce27) and not from the driver: the same report as the Z15 (see evga-z15.py), and
24 lights more. EVGAKeyboardController.cpp packet_map lines 47-57: right side 176-184, left side 160-168, feature button 0, macro keys 1 to 5 21, 43, 65, 82 and
102; RGBController_EVGAKeyboard.cpp lines 27-39: zones of their own without a place on the keyboard; led_names 159-184; EVGAKeyboardControllerDetect.cpp 24-25, 47-48.

The numbers count along the rows, so the feature button and macro keys 1 to 5 are the left end of rows 1 to 6: column 0. The source says
of the sides only left and right, and not where along them number 1 is: SIDES is this project's choice, and was learnt from what its driver sends.
By hand, Esc 11 22 33: 06 EA 02 01 00 00 00 1E, FF 00 00 00 (feature button), FF 11 22 33, ... The checksum: 132 lights x FF + 66 = 83E2, and E2 + 1E = 100.
"""
import runpy
from pathlib import Path

globals().update({name: value for name, value in runpy.run_path(str(Path(__file__).with_name("evga-z15.py"))).items() if not name.startswith("__")})
SIDES = [n * 5 // 8 for n in range(9)]  # the row of the picture that lights 1 to 9 of a side show
PLACES |= {number: row * 22 for row, number in enumerate((0, 21, 43, 65, 82, 102))}
PLACES |= {first + n: row * 22 + column for first, column in ((160, 0), (176, 21)) for n, row in enumerate(SIDES)}
assert len(PLACES) == 132
Z20 = keyboard("3842:260a", ["3842:2609", "3842:260b", "3842:260f", "3842:2611", "3842:2422"], PLACES, 0x1E)
globals().update(Z20)
MORE = [Other("3842:2610", Z20)]
