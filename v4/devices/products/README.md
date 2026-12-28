# The product list

This folder says which lights V4 Lighting knows and which driver is right for each. It has these levels, because
hundreds of brands sell devices that talk in only a few ways:

| Level | Folder | One file is | Example |
|---|---|---|---|
| How it talks | `families/` | one protocol, with its driver, its dangers and its sources | `razer.json` |
| Who sells it | `makers/` | one maker, with its products | `msi.json` |
| What must get no maker's commands | `shared.json` | USB numbers where a wrong one can break the device, mostly because many products share them | |
| What other programs know | `others.json` | all of OpenRGB's and OpenRazer's devices. Written by `tests/support/make_catalog.py`, not by hand | |
| Which other programs light devices | `programs.json` | the names of their processes and the USB numbers that each can light, by its own list. Those of Linux and of Windows apart | |

A device that is plugged in gets the first of these that fits. With a number from `shared.json` only 2. is possible, and
the app says what the danger is:

1. a product in `makers/`, if everything in its `when` is true; if no product has its number, a family that knows it by itself (`match`);
2. an open standard that the device itself declares, such as HID LampArray;
3. OpenRazer, if that lists it;
4. nothing. Then it is named, and nothing is ever sent to it. If OpenRGB lists it, the app says that it has no driver for it yet.
   Of a number in `shared.json` it says "V4 Lighting leaves it alone: " and then the `danger`, so that has to go on from there.

## Add a product

Is it sold under another name but known to work like one that is here? Then one line in `makers/<maker>.json` is all:

```json
{"id": "1532:0287", "name": "Razer BlackWidow V4", "kind": "keyboard", "family": "razer", "proof": "tested"}
```

- `id`: the USB number, from `lsusb`. Of a graphics card it is the maker and the model of the card (`subsystem_vendor:subsystem_device` below
  `/sys/bus/pci/devices`), and `when` has `pci`, the vendor and device of its chip: without that a USB device with the same number could be taken for it.
  Memory has `029e:0058`, Corsair's number at JEDEC and where the lights of its first module are, and `part`, how its part number begins.
- `family`: the name of a file in `families/`.
- `proof`: `tested` only if someone saw the right colors on a real one. Otherwise `written`, and the app says so.
- `when`: what tells it from others with the same USB number. Many cheap devices share the number of their chip's
  maker, and the wrong commands have broken some for good. Possible: `release`, `product`, `board`, `usage`, `descriptor`, `pci`, `part`.
- `model`, `lights`, `sources`: if you know them.
- `battery`: `true` only if a source says that it runs on one. Then a picture that stands still is repeated after 20 s at the earliest, and its
  lights go off after 10 minutes in which nobody used the computer, or what the user sets (`"app": {"battery_minutes": 10}` in `looks.json`).
  One that gets a single still picture stays lit, as each change may wear it out. Sources: OpenRazer's `get_battery_level` (Razer), the names
  "Wireless", "2.4GHz" and "Receiver" in OpenRGB's detectors and the "(Wired)" or "USB" number of the same model (ASUS, HyperX, Logitech,
  Roccat, SteelSeries), HeadsetControl's table (Logitech G733 and G933) and Linux' `hid-playstation.c` (Sony).
- `unlit`: `true` for a device that the app sets no lights of, only what it keeps itself (a Razer mouse with settings and no lights that the
  app can set). It is off until the user switches it on, has no place on the desk and gets no colors. `make_razer.py` writes these too.
- `protocol`: only in what `tests/support/make_razer.py` writes: how each of those Razer models gets its colors, and where
  that stands in OpenRazer's source. The script writes the driver's own table and the system rule at the same time, so
  don't change these lines by hand. It also says which models it leaves out, and why.

Then run this. It says in words what is wrong:

```
python3 -m v4.devices.products
python3 tests/catalog_check.py
```

A line here is not enough to make a driver send something new: each driver has its own list of what it accepts (for cards `native/bus_cards.h`). So for a
model that the driver does not know yet, add it there too.

## Add a family

For a protocol that no driver here speaks. It takes three files, and no other code has to change:

1. `native/<name>.c`: the driver, in C. It includes `native/hid_light.h`, which opens the device, refuses interfaces that
   can report keys, spaces the reports and lets nothing out that the driver's own `allowed()` does not know byte for byte.
   `native/ite8291.c` is a small example.
2. `families/<name>.json` here, with `"driver": "backends.hid"`, and the products in `makers/`. Each interface also gets a
   line in `system/setup-root.sh`, which gives the app access to it.
3. `tests/families/<name>.py`: what the device should get. Write it from your source and not from the driver, best by
   someone else. Then `python3 tests/families_check.py <name>` tries the driver on a simulated device, unplugs it at every
   moment, and throws 40000 wrong reports at its list.

If the devices of a protocol say themselves that they speak it, no list is needed. Then the family has a `match`, and no products:

```json
"match": {"usage": "ff60:0061", "serial": "vial:f64c2b3c"}
```

`usage` is what the interface must declare, and nothing else beside it. `vendor` and `serial` (a part of the serial text) can be added. If
several families fit, the one that asks for more is tried first, and if its driver says `EPROTONOSUPPORT` after it asked the device, the next.
A number in `shared.json` is never matched.
`vialrgb.json` is an example. The product `ID` in its test is a made-up one.

`still`: so many seconds from one change of color to the next, for a controller that many changes can harm. It then gets one still color.

With `moves`, a usage such as `ff55:0001`, only a device that declares exactly that can show moving pictures: a version without it is known to hang, or can't be told
from one that does. The others get still ones, whatever their user allows.

In a family, `danger` is for whoever changes the driver: what must never be sent, and why. `warn`, if there is one, is what the
window shows before the user switches such a device on: one or two plain sentences, only if the user has to know or decide something.
`outputs` is how many outputs a hub or mainboard has and how many lights the driver takes on one, if the user has to say what hangs
on them. A product can have its own. `fps` is the most colors a second that a light of the family gets: what its source or its maker's own program
sends, and 10 if none of them says. `power` says what feeds the lights:

- `maker`: the maker's own supply, which fits them. Nothing is limited.
- `user`: a supply that the user chose. The app asks what its label says, and until then counts with little (`devices/power.py`).
- `port`: plugs of the device, on which the user's own strips hang. Then `amps` has what the maker allows for one plug and for all together, and where
  that stands: `"amps": {"each": 3, "all": null, "source": "https://..."}`, or `null` if no figure was found. The driver calls `hl_feed()` for each plug,
  with at most 80% of that, or `HL_PLUG` without a figure, and `hid_light.h` dims the whole frame until each plug stands it. The test names
  these milliamperes as `MA = (each, all or None)`, and `WHITE`, worked out by hand: the value that a white picture may have.

`after` is `white` or `last` if soft white
or the last color stays until the device is unplugged. The window says so, so it is only there if the note has a source for it.

A product stays `written` until someone saw the right colors on a real one. Until then it stays dark until the user
asks for it (`devices/untried.py`). It also waits while another program of `programs.json` runs that can light it, as two programs must not light one device.

## Your device is not known

This prints what a developer needs. It has no serial number, and it sends nothing to the device:

```
python3 -m v4.devices.catalog --report 1234:5678
```

## Rules

1. Nothing is guessed. A product is added only if a source documents exactly that model, or an owner tried it.
2. Two products with one USB number need a `when` that tells them apart. If that is not possible, neither is lit.
3. No commands for firmware, and none that write to a device's memory with every change. `keeps` is `true`
   where a change may be stored, `false` where a source shows that it is not, and `"unknown"` where nobody has data. Both `true` and
   `"unknown"` mean one still picture and at most 40 changes a day ([wear.py](../wear.py)). For `"unknown"` the user can lift that, for one light.
4. Name the source. From a project whose license does not allow copying, take only facts.
