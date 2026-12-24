# The hardware this app must support

Read from the owner's computer on 24 December 2026. The laptop is an MSI Titan GT77HX 13VI (board MS-17Q2) with
Ubuntu 22.04, GNOME on X11.

| Device | USB id | What is known | State |
|---|---|---|---|
| Razer BlackWidow V4 (RZ03-0469) | 1532:0287, interface 3 | 8x23 frame. Keys in rows 0-5, one column further right than in `core/layout.py`; column 0 is empty. Row 6 is the light bars: columns 0-8 left, 9-17 right. Row 7 is unused (OpenRGB, razerdash) | works, tested on the device |
| Razer Goliathus Extended Chroma (RZ02-0250) | 1532:0c02, interface 0 | one zone (OpenRGB, OpenRazer), effects and brightness in the device | works, tested on the device |
| SteelSeries KLC, the laptop's own per-key keyboard | 1038:113a, interface 0 | One volatile report: feature, 524 bytes, `0c 00 66 00` and 130 x (key, R, G, B). OpenRGB (merge requests 3670 and 4000) and M-Helper (issue 9) lit a 113a with it, in other MSI models. 99 keys, places measured in a photo, see `core/layout_titan.py` | driver `backends/steelseries.py`, tested only against a simulated keyboard. First try: `tests/hardware/laptop_keyboard.py` |
| SteelSeries ALC, probably the lights at the back of the laptop | 1038:1146, interface 0 | Same report sizes as the KLC. No source documents this id. Reviews (Tom's Hardware, notebookcheck) find lights in the rear exhausts and the lid logo, and no light bar | no driver: commands not proven. On the desk its size and lights are assumed |
| MSI M99 Pro mouse (Holtek chip, calls itself E-Signal) | 04d9:a31c | three light areas by its manual: rear, dragon shield, wheel. Interface 2 is the configuration channel; Linux gives it no driver because it has no IN endpoint. Commands are published only for its sibling 04d9:a09f | no driver: commands not proven. Next: a recording, see MSI_M99_CAPTURE.md |
| Lights on the local network | | no model named by the owner yet | to do |

Interface 4 of the BlackWidow is a HID LampArray (usage page 59 hex). `backends/lamparray.py` could drive it, but the app's own
driver is tested and comes first. `python3 -m v4.devices.backends.lamparray` shows what the keyboard says about its lamps
without changing a light; nobody has run it on the real keyboard yet.

OpenRGB 1.0 knows the two Razer devices. It has no detector for 1038:113a, 1038:1146 or 04d9:a31c; its source after 1.0 has
one for 113a, for other laptops by their model name. The server that the app starts has these detectors switched off, by
name (`OURS` in `system/openrgb.py`). An OpenRGB that the user starts is outside the app's control.

Interface 1 of the KLC and ALC carries media keys, and interfaces 0 and 1 of the mouse carry its movement and keys.
Lighting must never open them for writing.

Never send the KLC the reports `09` (stores in flash) and `0b` (effects): together they ended the backlight of two laptops
for good (github.com/Askannz/msi-perkeyrgb/issues/24). The driver can't send them, nor `0e` and `0d`.
