# Install on Windows

For Windows 10 (1809 or newer) or 11, 64-bit. Nothing else needs to be installed first, and it asks for no administrator rights.

## Installer

1. From the [releases](https://github.com/Armanasq/v4-lighting/releases) page, download `v4-lighting-X.Y.Z-windows-x64-setup.exe`.
2. Run it. The files are not signed yet, so Windows may show *Windows protected your PC*. **More info → Run anyway** starts it. You can check
   first that the file is the one that was released: compare `Get-FileHash <file>` with its line in `SHA256SUMS`.
3. Tick **Light everything when I sign in** if you want that. It can be changed later in Settings.

It installs into `%LOCALAPPDATA%\Programs\V4 Lighting`, for you only.

## Portable

Unpack `v4-lighting-X.Y.Z-windows-x64-portable.zip` anywhere and start `V4Lighting.exe`.

## What each device needs

| Device | Needs |
|---|---|
| Razer | Razer Synapse running, and V4 Lighting switched on in Chroma → Connect |
| MSI Titan GT77HX keyboard | SteelSeries GG running |
| Network and Bluetooth lights | **Gear → Add lights**. Close any phone app that holds the strip |
| Others | Switch them on in the app. Switch off Windows' Dynamic Lighting for a device that has it |

## Update

Run the newer installer. It closes the app, replaces the files and keeps your settings.

## Where your things are

Profiles, their history, backups and the log are in `%LOCALAPPDATA%\V4 Lighting`. The portable zip uses the same folder.

## Uninstall

**Settings → Apps → V4 Lighting → Uninstall**. It closes the app and removes its start at sign-in and its entry in SteelSeries GG. Your
profiles stay; delete `%LOCALAPPDATA%\V4 Lighting` to remove them too. For the portable zip, run `v4lighting-cli.exe --uninstall` and delete
the folder.

## If something is wrong

`"%LOCALAPPDATA%\Programs\V4 Lighting\v4lighting-cli.exe" --selftest` says whether the program is complete, and `--diagnose` prints what a
[problem report](https://github.com/Armanasq/v4-lighting/issues/new/choose) needs.
