# Which lights exist, and how to reach them

Read on 25 December 2026 from the source code and documents of other projects. Nothing here was tried on a device by this
project; what is inferred is marked so in the files. Each entry has its sources, with commit and lines where possible.

| File | Holds |
|---|---|
| `usb-brands.json` | standards that a device declares by itself, 27 families of the main brands, 19 projects with their licenses |
| `usb-whitelabel.json` | 28 USB numbers that many products share, 13 families of Chinese and no-brand devices, 10 that must never get anything |
| `network.json` | 26 families of network and Bluetooth lights, 30 projects |
| `cooling-control.md` | how 25 families of coolers, fans, pumps and power supplies are read and set, a verdict for each, and the rules for a safe controller |
| `memory-bus.md` | lights on memory modules, mainboards and graphics cards on the SMBus: what is proven, what has broken devices, what was built, and a decision for each group that was refused |

## What follows from it

- **A driver of our own** where the protocol is documented, a color is not stored, and many devices speak it. They are in
  `v4/devices/products/families/`.
- **Through another program** where one covers a brand well: OpenRazer, Home Assistant. OpenRGB no longer: the app has only
  drivers of its own for what that knows. `"way": "openrgb"` in `usb-brands.json` was the advice of that day; it now means
  that OpenRGB's source is where the protocol was read.
- **Not yet**: in `coverage/`, one file per maker, `not yet` lists what OpenRGB knows and the app has no driver for, with the reason.
  Where the reasons were gone through again without OpenRGB, each number stands in one of three groups instead: `blocked` (it can do harm: wear
  its memory, change what keys do, disturb a pump), `not possible` (an interface that also reports keys, or one without a device file) and
  `unknown` (with what is missing). `settings` in `razer.json`: which models can be told a resolution, a polling rate and so on, and why the others can't.
  `peripherals.json` has the makers with only a few mice and keyboards.
- **Only a name, and no command**, where products can't be told apart or have been damaged: see `never` and `shared_numbers`.

## Results against our first expectation

- HID LampArray is an open standard, but few products are proven to have it.
- Most cheap keyboards and mice store every change in a memory that wears out, so they can't follow an effect.
- The largest groups of no-brand devices can't be told apart by their USB number. Wrong commands have broken keyboards:
  OpenRGB issues 2679 and 5951.
- Tuya and TP-Link lights need an account or a key from a cloud, so they stay with Home Assistant.

Left out of the ASUS Aura boards on purpose: 1867 and 18a5, as no report shows how they describe themselves; 1889, the ROG Aura Terminal, a
box of its own that nobody has looked at yet; 1aa6 and 1bed, which OpenRGB lights only after a message that may be stored; 1b29, which is a pump.

Counting: `v4/devices/products/others.json` is the list to count from. A plain search for `REGISTER_HID_DETECTOR` in OpenRGB finds other
numbers, as two files use one name for two makers, a usage page stands where a product would, or the line is commented out. These are no
products: 0059:0001, 0416:0002, 046d:ff00, 046d:ff43, 046d:ffa0, 0db0:3fa4 (is 1462:3fa4), 1044:a070, 1044:a1e8 and 1044:a1fa (are 04d9),
187c:1830 and 187c:1968 (are 04f2), 2516:0097 (MM531, commented out there), 258a:0016 (the same, and in `shared.json`), 258a:ff00,
258a:ffff and 3434:ff60 (every Keychron, which the family keychron lights).

OpenRGB after a4d6ce2, up to 04aeccb (27 December 2026), has three new things on USB. The Turtle Beach Magma (10f5:5024) is the Magma of
Roccat, whose interface for the lights also declares keys. The MSI board MS-7E62 is one more behind 0db0:0076, see `msi_mainboards.json`. The
laptops MSI Alpha 17 C7VF and C7VG have the controller 1038:113a with other keys; no source names their board (MS-...), by which this app
tells such laptops apart, and a mistake there can't be unplugged.

A family is built only after its messages were read again in the source, and its simulated device is described by someone who
has not seen the driver. What failed on the way stands in the commit messages and in `docs/HARDWARE.md`.
