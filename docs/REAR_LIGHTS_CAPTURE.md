# Recording what SteelSeries GG sends to the rear lights

The driver for the lights at the back of the Titan GT77HX 13V is ready but stays off, because nobody has shown that this
controller (USB `1038:1146`) understands what it would send. SteelSeries GG in Windows does know. If you record what GG
sends while it shows one color, a small program here compares the two and says PROVEN or DIFFERENT.

It takes about 20 minutes. V4 Lighting sends nothing to the lights for this. GG does what it always does when you
pick a color, and it may store that color, so note your present setting first.

**Never do these**

- Never click *Update* or anything about firmware in GG. If it offers one for the laptop, say no.
- Never use Zadig or change a driver. MSI names that as a reason why GG stops finding the lights.
- Type no passwords while recording. If you follow part 2, no typing is recorded, but be safe.

## 1. Install

1. Start Windows on the laptop itself, not in a virtual machine. SteelSeries GG must be installed and able to change the rear lights.
2. Download Wireshark from [wireshark.org](https://www.wireshark.org/download.html). In its installer tick **USBPcap**. Restart Windows.

## 2. Choose only the rear lights

The list in Wireshark calls most devices just "USB Composite Device". So first find out which one it is.

1. Open PowerShell and run:

   ```powershell
   Get-PnpDevice -PresentOnly | Where-Object InstanceId -like "USB\VID_1038&PID_1146\*" |
     Get-PnpDeviceProperty -KeyName DEVPKEY_Device_LocationInfo | Select-Object Data
   ```

   It prints something like `Port_#0009.Hub_#0001`. The number after `Port_` is what you need. In Linux it is port 9.
2. In the same window run `& "C:\Program Files\USBPcap\USBPcapCMD.exe"`. It lists every device as `[Port 9] ...`. Count: is
   yours the first, second, third ... of the devices that start with `[Port`? Remember the number and the name in the line
   above the list, such as `USBPcap1`. Type `q` and Enter.
   If it asks to restart all USB devices, answer `n` and restart Windows.
3. Open Wireshark. Click the small gear to the left of that *USBPcap1*. Under *Attached USB Devices* the same devices stand in
   the same order. The number in brackets is another one here, so go by the place in the list.
4. In that window:
   - untick *Capture from all devices connected*
   - untick *Capture from newly connected devices*
   - leave *Inject already connected devices descriptors into capture data* ticked
   - tick **only** your device from step 2, and nothing else. Every external keyboard stays unticked: what you type on it would
     be recorded

The rear lights have no typing keys, so with only them ticked the file can't hold what you type.

## 3. Record

1. Open GG, go to *Engine* and open the page of the rear lights. MSI's help calls the entry *MSI AURORA*; on this laptop it may have
   another name. Do not change anything yet.
2. In Wireshark click *Start*. Wait 5 seconds.
3. In GG choose one fixed color, not an effect, for **all** of the rear lights: plain red, `FF0000`, full brightness. Click *Save*.
4. Look at the back of the laptop: is all of it red? Wait 10 seconds.
5. In Wireshark click the red square to **stop**.
6. *File, Save As*, type **pcapng**, name `rear.pcapng`. Close Wireshark and put your old setting back in GG.

Write down which parts at the back turned red.

## 4. Ask for the result

Copy the file to the folder of V4 Lighting in Linux and run there:

```sh
python3 tests/hardware/read_capture.py rear.pcapng --rear
```

| It says | Meaning |
|---|---|
| `PROVEN` | GG sent exactly what the driver would send. Tell the developer. The first try on the real lights still happens step by step, with you watching |
| `DIFFERENT` | It names the first difference. The driver stays off until it is changed to what GG sends |
| `NOT DECIDED` | GG did not show plain red on all zones, or showed it as an effect. Try part 3 again, with a fixed color |
| `the device is not in this recording` | Another device was ticked. Delete the file and go back to part 2 |
| `WARNING` | Other devices are in the file, perhaps with typed keys. Do not pass it on: delete it and record again |

To remove everything afterwards: uninstall *Wireshark* and *USBPcap* in Windows' settings and restart.

---

## For the developer

The program compares every color report: feature report without a number on interface 0, 524 bytes, `0c 00 1d 00`, 29 x (zone,
R, G, B) with the zones 0 to 28 in order, then zeros. Red tells the order R, G, B. It also lists what else GG sent, because the
driver sends nothing before its colors but the version question. `tests/capture_check.py` tests it with recordings built by hand.

This guide was not tried in Windows. The names in Wireshark and the order of the list are read from USBPcap's source
([enum.c](https://github.com/desowin/usbpcap/blob/master/USBPcapCMD/enum.c), [cmd.c](https://github.com/desowin/usbpcap/blob/master/USBPcapCMD/cmd.c)),
and the names in GG from [MSI's help](https://www.msi.com/support/technical_details/NB_KB_SteelSeries), not from this laptop.
