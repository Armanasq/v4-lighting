# The hardware this app must support

Read from the owner's computer on 24 December 2026. The laptop is an MSI Titan GT77HX 13VI (board MS-17Q2) with
Ubuntu 22.04, GNOME on X11.

| Device | USB id | What is known | State |
|---|---|---|---|
| Razer BlackWidow V4 (RZ03-0469) | 1532:0287, interface 3 | 8x23 frame. Keys in rows 0-5, one column further right than in `core/layout.py`; column 0 is empty. Row 6 is the light bars: columns 0-8 left, 9-17 right. Row 7 is unused (OpenRGB, razerdash) | works, tested on the device |
| Razer Goliathus Extended Chroma (RZ02-0250) | 1532:0c02, interface 0 | one zone (OpenRGB, OpenRazer), effects and brightness in the device | works, tested on the device |
| SteelSeries KLC, the laptop's own per-key keyboard | 1038:113a, interface 0 | vendor page 0xFFC1: output 64 bytes, feature 524 bytes. Published protocol: msi-perkeyrgb, OpenRGB, keyglow. OpenRGB knows the id but opens it only on laptop models in its list, and this one is not in it | to do |
| SteelSeries ALC, the laptop's light bar | 1038:1146, interface 0 | same report sizes as the KLC. No source for exactly this id found yet; it is not in OpenRGB | to do |
| MSI M99 Pro mouse (Holtek chip, calls itself E-Signal) | 04d9:a31c | three light areas by its manual: rear, dragon shield, wheel. Interface 2 is the configuration channel; Linux gives it no driver because it has no IN endpoint. Commands are published only for its sibling 04d9:a09f | no driver: commands not proven. Next: a recording, see MSI_M99_CAPTURE.md |
| Lights on the local network | | no model named by the owner yet | to do |

Interface 1 of the KLC and ALC carries media keys, and interfaces 0 and 1 of the mouse carry its movement and keys.
Lighting must never open them for writing.
