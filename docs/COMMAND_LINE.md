# Command line

Everything the window does with profiles can be scripted. Run from source, the command is `python3 v4lighting.py` on Linux and
`py -3.13 v4lighting.py` on Windows. In the installed Windows app it is `v4lighting-cli.exe`, in
`%LOCALAPPDATA%\Programs\V4 Lighting` or in the folder of the portable zip. For the Linux package, see [Install on Linux](INSTALL_LINUX.md).

Without an option, the window opens. Only one of these options can be given at a time.

| Option | What it does |
|---|---|
| `--select NAME` | Show a profile, and start the service if it does not run. `NAME` is described below |
| `--quit` | Close the window and the lights, and wait until the devices are given back |
| `--service` | Run the lights without a window |
| `--install` | Linux: add the app menu entry, start at login and GNOME shortcuts. Windows: start the lights at sign-in |
| `--uninstall` | Undo `--install`, on Linux also `--setup`. Profiles stay |
| `--setup` | Linux only: install what is still missing |
| `--import-vendors` | Bring in or refresh the profiles that other lighting programs keep on this computer |
| `--import-chroma FILE` | Import a Razer Chroma Studio `.ChromaEffects` export |
| `--import-legacy FOLDER` | Add the looks of an earlier V4 Lighting from the folder with its `profiles.json` (and `steelseries_profiles.json`, if it has one) |
| `--diagnose` | Print what a [problem report](FAQ.md#make-a-problem-report) needs, without serial numbers or addresses |
| `--selftest` | Check that this copy is complete, without touching a device. Exit code 0 means it is |
| `--version` | Print the version |
| `--help` | Print these options |

## Names for `--select`

- The name of a profile, as the window shows it. Put it in quotes if it has spaces.
- `next` or `next-profile`, and `previous-profile`.
- `off` turns the lights off, and choosing a profile turns them on again.
- The keys of the first profiles, which keep working if you rename them: `sync`, `aurora`, `ember`, `ice`, `wave`, `drop`, `music`.

A name that does not exist ends with an error that lists all profiles.

```
python3 v4lighting.py --select "Ice Blue"
python3 v4lighting.py --select next
python3 v4lighting.py --select off
```

## A shortcut of your own

On GNOME, `--install` sets Ctrl+Alt+Shift+1 to 7, Ctrl+Menu and Ctrl+Alt+Shift+0, and stops without a change if one of them is taken. On
another desktop, give a command such as `python3 /path/to/v4lighting.py --select next` a shortcut in the keyboard settings of your system.

## What the app sees on your computer

These send nothing to any device.

| Command | What it prints |
|---|---|
| `python3 -m v4.devices.catalog` | Every device that is plugged in, and how it could be lit |
| `python3 -m v4.devices.catalog --report 1234:5678` | Linux: what a developer needs to add the device with that USB number, without serial numbers |
| `python3 -m v4.devices.inside` | Linux: the memory modules, by maker and part number. Linux reads them, and serial numbers are left out |
| `python3 -m v4.devices.products` | Checks the lists of supported products |
