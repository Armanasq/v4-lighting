# Install on Windows

For Windows 10 (1809 or newer) or 11, 64-bit. Nothing else needs to be installed first, and it asks for no administrator rights.

While no version is on the [releases](https://github.com/Armanasq/v4-lighting/releases) page, [run it from source](#from-source).

## Installer

1. From the [releases](https://github.com/Armanasq/v4-lighting/releases) page, download `v4-lighting-X.Y.Z-windows-x64-setup.exe`.
2. Run it. The files are not signed yet, so Windows may show *Windows protected your PC*. **More info → Run anyway** starts it. You can check
   first that the file is the one that was released: compare `Get-FileHash <file>` with its line in `SHA256SUMS`.
3. Tick **Light everything when I sign in** if you want that. It can be changed later in Settings.

It installs into `%LOCALAPPDATA%\Programs\V4 Lighting`, for you only.

## Portable

Unpack `v4-lighting-X.Y.Z-windows-x64-portable.zip` anywhere and start `V4Lighting.exe`.

## From source

With 64-bit Python 3.13. No compiler is needed: the lighting engine comes ready-built, in [v4/native/prebuilt](../v4/native/prebuilt). In
the folder of the app:

```powershell
py -3.13 -m pip install -r requirements-windows.txt
py -3.13 v4lighting.py
```

To get exactly the versions of all parts that are listed for it, each checked by its hash, install with
`py -3.13 -m pip install --require-hashes -r requirements-windows.lock` instead.

## What each device needs

| Device | How it is lit | What it needs |
|---|---|---|
| Razer keyboard, mousepad and other Razer devices | Razer's Chroma service | Razer Synapse running, and V4 Lighting switched on in Chroma → Connect |
| Keyboard of the MSI Titan GT77HX | SteelSeries GG (GameSense) | SteelSeries GG running. The lights at the back stay dark: GG accepts colors for them and none arrives |
| MSI M99 Pro mouse | Its own HID interface | Your switching it on, if V4 Lighting never lit it |
| Devices with the HID LampArray standard | V4 Lighting's own driver | Never tried on a real one. Switch off Windows' Dynamic Lighting for the device |
| Other USB lights with a driver in the [device list](DEVICES.md) | V4 Lighting's own drivers, the same as on Linux | Never tried under Windows, so each stays dark until you switch it on. Close its maker's program first. Not on Windows: MSI and Gigabyte mainboards, Alienware and Dell G computers, the Roccat Horde Aimo |
| Network and Bluetooth lights, such as the SP548E | Directly | **Gear → Add lights → Network and Bluetooth**. Close any phone app that already has the strip open |

If another lighting program runs that can reach a lit device, such as SignalRGB or OpenRGB, the card of the device says so.

## Update

Run the newer installer. It closes the app, replaces the files and keeps your settings. Installing an older version over a newer one asks
first, as the older one would not know newer settings.

## Where your things are

Profiles, their history, backups and the log are in `%LOCALAPPDATA%\V4 Lighting`. The portable zip uses the same folder.

## Uninstall

**Settings → Apps → V4 Lighting → Uninstall**. It closes the app and removes its start at sign-in and its entry in SteelSeries GG. Your
profiles stay; delete `%LOCALAPPDATA%\V4 Lighting` to remove them too. For the portable zip, run `v4lighting-cli.exe --uninstall` and delete
the folder.

## If something is wrong

See [questions and troubleshooting](FAQ.md). `"%LOCALAPPDATA%\Programs\V4 Lighting\v4lighting-cli.exe" --selftest` says whether the program
is complete, and `--diagnose` prints what a [problem report](https://github.com/Armanasq/v4-lighting/issues/new/choose) needs.
