# The product list

This folder says which lights V4 Lighting knows and which driver is right for each. It has three levels, because
hundreds of brands sell devices that talk in only a few ways:

| Level | Folder | One file is | Example |
|---|---|---|---|
| How it talks | `families/` | one protocol, with its driver, its dangers and its sources | `razer.json` |
| Who sells it | `makers/` | one maker, with its products | `msi.json` |
| What other programs know | `others.json` | all of OpenRGB's and OpenRazer's devices. Written by `tests/support/make_catalog.py`, not by hand | |

A device that is plugged in gets the first of these that fits:

1. a product in `makers/`, if everything in its `when` is true;
2. an open standard that the device itself declares, such as HID LampArray;
3. another program that lists it: OpenRazer or OpenRGB;
4. nothing. Then it is named, and nothing is ever sent to it.

## Add a product

Is it sold under another name but known to work like one that is here? Then one line in `makers/<maker>.json` is all:

```json
{"id": "1532:0287", "name": "Razer BlackWidow V4", "kind": "keyboard", "family": "razer", "proof": "tested"}
```

- `id`: the USB number, from `lsusb`.
- `family`: the name of a file in `families/`.
- `proof`: `tested` only if someone saw the right colors on a real one. Otherwise `written`, and the app says so.
- `when`: what tells it from others with the same USB number. Many cheap devices share the number of their chip's
  maker, and the wrong commands have broken some for good. Possible: `release`, `product`, `board`, `usage`, `descriptor`.
- `model`, `lights`, `sources`: if you know them.
- `openrgb`: the names of OpenRGB's detectors for it, a list. A `written` product that OpenRGB knows needs them: copy each
  first argument of the `REGISTER_..._DETECTOR` lines for its USB number, word for word. When the user switches the product
  on, the app starts its OpenRGB without them; `python3 -m v4.devices.products` says where they are missing.
- `protocol`: only in what `tests/support/make_razer.py` writes: how each of those Razer models gets its colors, and where
  that stands in OpenRazer's source. The script writes the driver's own table and the system rule at the same time, so
  don't change these lines by hand. It also says which models it leaves out, and why.

Then run this. It says in words what is wrong:

```
python3 -m v4.devices.products
python3 tests/catalog_check.py
```

A line here is not enough to make a driver send something new: each driver has its own list of what it accepts. So for a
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

A product stays `written` until someone saw the right colors on a real one. Until then it stays dark until the user
asks for it (`devices/untried.py`), and OpenRGB may light it.

## Your device is not known

This prints what a developer needs. It has no serial number, and it sends nothing to the device:

```
python3 -m v4.devices.catalog --report 1234:5678
```

## Rules

1. Nothing is guessed. A product is added only if a source documents exactly that model, or an owner tried it.
2. Two products with one USB number need a `when` that tells them apart. If that is not possible, neither is lit.
3. No commands for firmware, and none that write to a device's memory with every change (`keeps` says where a
   change is always stored).
4. Name the source. From a project whose license does not allow copying, take only facts.
