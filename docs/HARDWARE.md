# The hardware this app must support

Read from the owner's computer on 24 December 2026. The laptop is an MSI Titan GT77HX 13VI (board MS-17Q2) with
Ubuntu 22.04, GNOME on X11.

| Device | USB id | What is known | State |
|---|---|---|---|
| Razer BlackWidow V4 (RZ03-0469) | 1532:0287, interface 3 | 8x23 frame. Keys in rows 0-5, one column further right than in `core/layout.py`; column 0 is empty. Row 6 is the light bars: columns 0-8 left, 9-17 right. Row 7 is unused (OpenRGB, razerdash) | works, tested on the device |
| Razer Goliathus Extended Chroma (RZ02-0250) | 1532:0c02, interface 0 | one zone (OpenRGB, OpenRazer), effects and brightness in the device | works, tested on the device |
| SteelSeries KLC, the laptop's own per-key keyboard | 1038:113a, interface 0 | One volatile report: feature, 524 bytes, `0c 00 66 00` and 130 x (key, R, G, B). OpenRGB (merge requests 3670 and 4000) and M-Helper (issue 9) lit a 113a with it, in other MSI models. 99 keys, places measured in a photo, see `core/layout_titan.py` | driver `backends/steelseries.py`. Lit on the real keyboard on 24 December 2026, the owner watched |
| SteelSeries ALC, the lights at the back of the laptop | 1038:1146, interface 0 | 29 zones, 0 to 28. Color report: feature, 524 bytes, `0c 00 1d 00`, 29 x (zone, R, G, B), then zeros. See below for what is proven | driver `backends/steelseries.py`, tested only against simulated lights. First try, after the keyboard: `tests/hardware/laptop_keyboard.py rear`. Where each zone is, is assumed |
| MSI M99 Pro mouse (Holtek chip, calls itself E-Signal) | 04d9:a31c | One color for the whole mouse and 12 effects of its own, over interface 2, which Linux gives no driver. On 24 December 2026 the owner saw it steady green (color `0C`, effect `0D` 8), and it took its old lighting back. Every change may be permanent, see MSI_M99_CAPTURE.md | driver `backends/msi_mouse.py` with the root program `native/mouse_light.c`. It lit the real mouse on 24 December 2026, the owner watched |
| Lights on the local network | | no model named by the owner yet | to do |

Interface 4 of the BlackWidow is a HID LampArray (usage page 59 hex). `backends/lamparray.py` could drive it, but the app's own
driver is tested and comes first. `python3 -m v4.devices.backends.lamparray` shows what the keyboard says about its lamps
without changing a light; nobody has run it on the real keyboard yet.

OpenRGB 1.0 knows the two Razer devices. It has no detector for 1038:113a, 1038:1146 or 04d9:a31c; its source after 1.0 has
one for 113a, for other laptops by their model name. An OpenRGB that the user starts is outside the app's control: these
devices stay lit by the app then, both programs may write to the two Razer devices, and the card of each device warns of it.

Interface 1 of the KLC and ALC carries media keys, and interfaces 0 and 1 of the mouse carry its movement and keys.
Lighting must never open them for writing.

## Other Razer devices, none of them here

111 more Razer models in `devices/products/makers/razer.json` get their colors from the same driver, with OpenRazer's own
reports, but for one byte: an effect that hands the lights back has storage 0, where OpenRazer has 1 or the active profile, so
that nothing is written into the device. (The oldest models have no such byte.) `tests/razer_check.py` compares each of them
with OpenRazer's C code. Nobody has tried one on a real device, so each stays dark until the user switches it on
(`devices/untried.py`), and it waits while the user's own OpenRGB runs (`devices/products/programs.json`). They get colors, one read-only question and the effect that hands
the lights back, and no other command. What the device said to a frame is read after each one, so that the window doesn't call one
lit that refuses, and one that is busy or refuses gets fewer and fewer frames. The DeathAdder V2 (0084) stays soft white when the lights
are given back, as its owners report that any effect
of its own stops it until it is unplugged (OpenRGB issues 2890, 3496 and 3596). If OpenRazer's kernel driver holds the device, it is left to OpenRazer. An interface whose description has keys is never opened, and the system rule gives no
access to it. That leaves many older keyboards and the Blades to OpenRazer; `tests/support/make_razer.py` prints which, and
why.

Not checked anywhere: whether the lights show what they are sent, whether a sleeping mouse wakes or loses battery from it, and
whether the interface has keys on each real model.

## HyperX without repeats: open

The Pulsefire Surge, Core, FPS Pro and Dart, the Origins 2 65 and the Eve 1800 get a picture once, not again and again as from OpenRGB. No source
says after how long without a message such a device goes back to its own effect. If one does under a still picture, the light looks as
if it ignored the app; nothing is harmed. Only a real device can show it.

## The rear lights, 1038:1146

Nobody has published that they lit this controller with single colors. What the driver rests on:

| Claim | Source | For this controller? |
|---|---|---|
| It is the rear light controller of the GT77 (`msi-gt77-alc`) | steelseriesgg-linux, `docs/development/gg-parity.md`; M-Control-Releases v1.3.43, for board MS-17Q2 | yes, names from SteelSeries' own software |
| Exactly 29 zones, 0 to 28 | M-Control-Releases v1.4.6, from SteelSeries' description | yes, one source |
| It reacts to commands on this board | M-Control-Releases v1.3.45: a user saw the rear lights follow an effect | yes, but with another report |
| The color report `0c 00 count 00`, with the number of zones as count | lit 1132 (ge66-lighting), 114b and 1169 (M-Helper), 1161 ([Linux kernel patch](https://patchew.org/linux/20260605175035.12257-1-david.glushkov@sntiq.com/), version 10, applied by the HID maintainer) | no, relatives only |
| Zeros after the last zone | SteelSeries' own software on 1169 (recorded by M-Helper), the Linux patch on 1161 up to version 7, ge66-lighting on 1132. Since version 8 the patch fills with `ff`, because it sends 4 zones with the count 6, and zeros within the count would set zone 0. Here all 29 are sent, so the count is full | no, relatives only |
| The version query `10` | ge66-lighting on 1132 | no, relatives only |
| Which zone is where, and whether the logo on the lid is one | nobody. M-Control found no reliable way to the lid's logo | unknown |

One owner's 1146 vanished from USB and had not come back by 31 October 2026. The program had sent it a table of 53 zones,
made for another laptop. That this was the cause is not proven (M-Control-Releases, `docs/gt77-alc-usb-followup.md`).
So the driver refuses every count but 29, every other order of zones, and the keyboard's report. The hardware test looks
in `/sys` after every picture whether both controllers are still there, and sends nothing more if one is not.

**Verdict of 24 December 2026: likely, but not proven.** The kernel patch is for 1161, not for 1146.

| | 1161 in the kernel patch | 1146 here |
|---|---|---|
| Interface and way | 0, feature report, number 0 (`wValue 0x0300`) | 0, the same, read from its descriptor |
| Size | 524 bytes | 524 bytes, read from its descriptor |
| Report descriptor | not in the patch | the same 37 bytes as the keyboard 1038:113a, which takes this report |
| Third byte | `06`, though 4 zones are lit | `1d`, from the count of 29 |
| Zones | 0 to 3. Versions 1 to 7 sent 0 to 5 and version 8 sent 0, 1, 2, 5. That zones it does not have were harmless there says nothing about 1146 | 0 to 28 |

- **What would decide it**: a recording of the USB traffic while SteelSeries GG shows a fixed color on this laptop's rear lights,
  in Windows, see [REAR_LIGHTS_CAPTURE.md](REAR_LIGHTS_CAPTURE.md). That sends nothing new to the controller. If GG sends `0c 00 1d 00` and 29 zones, it is proven.
- **No read-only question decides it.** The smallest question is the version query `10`: 64 bytes, output report. It is only known
  from 1132, and a right answer would prove that the two speak alike, but not that the color report is right.
- **The worst that one wrong report could do**: the rear lights are gone for good. The controller is soldered in, and one owner's
  1146 did vanish from USB, see above.

The patch sends the keyboard 1038:1122 what the driver here sends 113a: `0c 00 66 00`, then key, R, G, B, with `ff` for unused
places, 524 bytes. It sends all 102 keys in one report, the driver here two halves, because on 113a entries after about the
100th are ignored. Its keyboard has the keys `47`, `4b` and `4e` (Scroll Lock, Page Up and Page Down) that this one lacks.

## The keys: 99 here, 103 in SteelSeries' software

M-Control-Releases v1.3.45 counts 103 codes in SteelSeries' configuration for this keyboard, in groups of 42, 36 and 25. It
names two that the driver does not have: `e8`, the CHERRY logo on the palm rest, and `48`, marked as a place without a light.
If the 99 here are all among them, two more are left. They are not named, and the full list is not published. `e8` has only this one source, so the driver refuses it.
The hardware test asks what the logo does while all keys are green.

## Never

Never send the KLC the reports `09` (stores in flash) and `0b` (effects): together they ended the backlight of two laptops
for good (github.com/Askannz/msi-perkeyrgb/issues/24). The driver can't send them to either
controller, nor `0e` and `0d`.
