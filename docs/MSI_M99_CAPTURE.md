# Recording what MSI's tool sends to the M99 Pro mouse

V4 Lighting can set the color and the effects of this mouse without a recording. One would still help with what is open, see
"For the developer" below: MSI's own Windows tool knows all commands, and if you record what it sends while you change one
setting at a time, they can be read from the recording. V4 Lighting sends nothing to the mouse for this.

**What it can cost.** MSI's tool stores your choices in the mouse, as it always does. That is normal use, but
note your present lighting first, because there may be no way back to the factory setting.

**Never do these**

- Never click anything called *Update*, *Firmware*, *ISP* or *Restore*. A failed update can kill the mouse.
- Leave buttons, DPI, polling rate and macros alone. Only the lighting is needed.
- Do not type passwords while recording. A recording can hold everything typed on a USB keyboard.

## 1. Find the right tool

You need a Windows computer, not a virtual machine.

1. The tool most forum posts link to (`S12-0400C90-V33-driver.zip`, "MSI RGB GAMING MOUSE M99") is for the older
   M99. Its settings name USB id `a09f`; your mouse is `a31c`. It will most likely not find your mouse.
2. Open the support page of your laptop on msi.com and look for *Gaming Mouse* among the downloads. A post
   in MSI's forum points to that section on the page of the Cyborg 15 A12VF. Also try MSI Center with the mouse
   plugged in. Take nothing from other sites.
3. Install it, open PowerShell and run this, with the folder where it was installed:

   ```powershell
   Get-ChildItem "C:\Program Files (x86)\MSI*" -Recurse -File | Select-String "a31c" -List | Select-Object Path
   ```

   If it prints a file, keep a copy of that file: it probably holds the key of the commands. If it prints
   nothing and the tool does not find the mouse, stop here and say so. There is nothing to record.

## 2. Prepare the recording

1. Install Wireshark from wireshark.org and tick **USBPcap** in its installer. Restart Windows.
2. Plug the mouse directly into the computer. Close MSI's tool.
3. In Wireshark's list are entries named *USBPcap1*, *USBPcap2* and so on. Click the gear next to the first one.
   Under *Attached USB Devices* look for *USB Gaming Mouse* or a device that disappears when you unplug the
   mouse. Try the next entry if it is not there.
4. In the same window untick *Capture from all devices connected* and *Capture from newly connected devices*, leave
   *Inject already connected devices descriptors into capture data* ticked, and tick only the mouse.

## 3. Record, one change at a time

For every line: press *Start*, wait 5 seconds, do the step, wait 5 seconds after each click on *Apply*, stop, and
save with *File, Save As* as **pcapng** under the name given.

| File | What to do |
|---|---|
| `0-open` | Open MSI's tool, touch nothing, close it |
| `1-colors` | Effect *Standard* (one fixed color). Apply red, then green, blue, white, black, in this order |
| `2-brightness` | Same effect in red. Apply lowest, middle, highest brightness |
| `3-effects` | Apply every effect once, from the top of the list to the bottom |
| `4-speed` | Effect *Breathing*. Apply slowest, middle, fastest |
| `5-areas` | Only if the tool can set them apart: rear red, then dragon shield red, then wheel red |

Write down for every file what you clicked and what lit up on the mouse: rear, dragon shield or wheel.

Then one test without recording: apply green, wait 5 seconds, unplug the mouse while the tool is still open, close
the tool, and plug the mouse in again. Note whether it is green. If it is, every change is stored in the mouse.

## 4. Look at the result

On the computer with V4 Lighting:

```sh
python3 tests/hardware/read_capture.py 1-colors.pcapng
```

You should see one block for each color, and only a few bytes that differ between them. Keep the files private;
they hold everything the chosen device sent.

---

## For the developer

State of 24 December 2026. **The mouse is supported without a recording.** `tests/hardware/mouse_color.c` ran on the real one:
4 writes, color `00 ff 00` and effect `08 ff 00`, both read back, and then its old lighting `ff 00 ff` and `04 01 ff`. The owner saw
a steady green. So `0C` sets the color, `0D` the effect, and 8 is steady, as on the Ardor Fury, which has the same release 3.06.

The parts above are still of use for what is open: which of the three lights the color changes, what the other effects
look like and how fast the speeds are.

| Question | Answer | How sure |
|---|---|---|
| Configuration channel | Interface 2: HID, no boot protocol, one interrupt OUT endpoint 0x03 (64 bytes, every 4 ms), no IN endpoint, report descriptor of 28 bytes | read from the device |
| Its report descriptor | On `a09f` also 28 bytes: page 0xFF00, 32-byte output, 8-byte feature, no report id | likely the same, not read |
| Why no driver | `usbhid_probe` refuses a HID interface without an interrupt IN endpoint. The kernel log says "couldn't find an input interrupt endpoint". No quirk is involved, and none helps | certain |
| Relation to `04d9:a09f` (E-Signal G10, MSI M99, Ardor Fury) | The 84-byte configuration descriptor is identical, as are the names. The Ardor Fury also has release 3.06, and a 3327 sensor like the M99 Pro | same design. `80`, `8C`, `8D`, `0C` and `0D` work on the real `a31c` |
| Commands of `a09f` | 8 bytes: command, 6 values, checksum, scrambled with a 6-character key. 0C color, 0D effect, 10 color table, 08 save | certain for `a09f`: several projects, and all 12 commands of a recording of an M99 decode with MSI's key |
| Key of `a31c` | `FB1464`. `a09f` products each have their own (`64A3E2` in MSI's M99 tool) | read from the device, and it answers to it |
| Meaning of the values | Differs even within `a09f`: fixed color is effect 8 on the Ardor and effect 1 on the M99 and C-13. The color table is 36 bytes on the M99, 24 on the others | effect 8 is steady on `a31c`, seen by the owner. The other numbers are taken from the Ardor Fury |
| Rear, shield, wheel | No source describes three areas | unknown |
| Stored? | A color and an effect that stayed are: after 11 s without power it came back with ours, `2e 9b ff` and `03 01 ff`, before anything was written (`tests/hardware/mouse_storage.py`, 24 December 2026). Whether it stores colors that keep changing too is open; `tests/hardware/mouse_changing.c` would show it with 12 to 28 writes and was not run | first part certain |
| Danger | MSI's M99 package holds a flash writer for Holtek's HT66FB5x0 chips. Reading group 09 hangs a C-13 until it is replugged. A PCYes Argus lost its sensor until its settings were written back | certain for `a09f` |

The mouse stores what it is sent, at least when that stays, so the driver never streams to it: the mouse gets the main color
of the look, or an effect of its own that comes near, 3 seconds after the last change of a setting. The limit of 6 writes a
minute, 50 a day and 1000 a year is our choice. How many the memory bears is published for the chip that the mouse probably has: "Flash program
memory can be re-programmed up to 10,000 times" (Holtek, data sheet HT66FB540/542/550/560, V1.81 of 29 October 2021, page 7, "Features").
50 a day would use that up in 200 days, 1000 a year in ten years. That sheet names no other memory that keeps its data. Not known: whether the chip is one
of these (only the flash writer in MSI's package says so), and whether the mouse spreads its writes over several places. There was a limit of 20 an hour too. It saved the memory nothing, as the day has its
own, and left the owner with a mouse that did not change.

The limits go by a clock of the count's own, as the date of a computer can be wrong at each start or be set. While the computer runs, the
seconds since its start count. How long it was off, only the date can say, so that counts only if the date was right the last time too, and for 30
days at most. A computer whose clock is wrong at each start therefore gets new changes only for the time that it runs, and one that starts
once in the far future gets the changes of one more day, once. A change can wait longer than it has to, but the mouse is never locked for good.

**Access on Linux.** hidraw can never reach interface 2, so usbfs is the only way. Two ways to allow it:

| | udev rule for `/dev/bus/usb` | program that runs as root (chosen) |
|---|---|---|
| What opens | the whole mouse, for every program of the person at the computer | "read the light" and "set one color and one effect", for the same person |
| What a faulty or hostile program could do | send any command, such as `03` that ended the sensor of a PCYes Argus, reset the mouse, take it from its driver, read its movement | set the color, up to the limit |
| Limit for writes | in the app, so any other program goes past it | in the program, counted in a file that only root can change |
| What is installed | one line in `/etc/udev/rules.d` | `/usr/local/libexec/v4-lighting/mouse-light`, a polkit rule for just this file, the folder `/var/lib/v4-lighting` |

`USBDEVFS_DROP_PRIVILEGES` can't make the udev way narrower: a program gives up these rights by itself, or doesn't.
The setup job `mouse` installs it with the app's usual password window. It does not run all the time and is not setuid: `pkexec`
starts it for half a second. polkit allows that without a password only to the person at the screen, not over the network.

**Without Windows: the key is FB1464.** Read from a real `a31c` on 24 December 2026 with `tests/hardware/mouse_read.c`, which
only reads. After plugging in, the feature report was `27 28 f5 ff e8 05 86 76`. That fits two keys, so the mouse was asked:

| Question | Key FB1255 | Key FB1464 |
|---|---|---|
| `80`, version | ignored, the report did not change | `80 03 06`, the release that USB reports |
| `8C`, color | not asked | `8c ff 00 ff` |
| `8D`, effect | not asked | `8d 04 01 ff` |

So `a31c` uses the scrambling, the checksum and at least these three questions of `a09f`. Its interface 2 has the report
descriptor `0600ff0a00ffa101150026ff00750895200921910209229508b102c0`: 32 bytes output, 8 bytes feature, no input report.
To give the owner's lighting back: color `ff 00 ff`, effect `04 01 ff`.

MSI's M99 tool, as installed on the owner's Windows, lists `a09f` and `8008` only, not this mouse.

**Sources**

- [holtek-a09f-config, PROTOCOL.md](https://github.com/salahmak/holtek-a09f-config/blob/main/docs/PROTOCOL.md): commands, keys, storage, the hang
- [Gaming-Fury-Mouse-for-Linux](https://github.com/Abnegation/Gaming-Fury-Mouse-for-Linux): the same scrambling, read from another vendor's tool
- [pcyes-argus-mouse-linux](https://github.com/JConradoN/pcyes-argus-mouse-linux): the same, and the lost sensor; [libratbag 1905](https://github.com/libratbag/libratbag/issues/1905)
- [libratbag 1812](https://github.com/libratbag/libratbag/issues/1812): descriptors of an `a09f` mouse
- OpenRGB [1393](https://gitlab.com/CalcProgrammer1/OpenRGB/-/issues/1393) (recording of an MSI M99) and [3721](https://gitlab.com/CalcProgrammer1/OpenRGB/-/issues/3721) (Ardor Fury, release 3.06). OpenRGB's own code has neither id
- [MSI's M99 tool](https://download.msi.com/nb_drivers/misc/S12-0400C90-V33-driver.zip), linked in [MSI's forum](https://forum-en.msi.com/index.php?threads/359528/), unpacked but never run. SHA-256 of the zip: `bc1370f2302e35aa54c8439b4f515bcdafdf17b96da1d0a44b23734b6baaa587`. `apConfig.bin` lists `04d9:a09f` and `04d9:8008` only
- Linux 6.8: [hid-core.c](https://github.com/torvalds/linux/blob/v6.8/drivers/hid/usbhid/hid-core.c#L1358), [hid-quirks.c](https://github.com/torvalds/linux/blob/v6.8/drivers/hid/hid-quirks.c), [devio.c](https://github.com/torvalds/linux/blob/v6.8/drivers/usb/core/devio.c)
