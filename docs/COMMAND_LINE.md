# Command line

Everything the window does with profiles can be scripted. Run from source, the command is `python3 v4lighting.py` on Linux and
`py -3.13 v4lighting.py` on Windows. In the installed Windows app it is `v4lighting-cli.exe`, in
`%LOCALAPPDATA%\Programs\V4 Lighting` or in the folder of the portable zip. For the Linux package, see [Install on Linux](INSTALL_LINUX.md).

Without an option, the window opens. Only one of these options can be given at a time.

| Option | What it does |
|---|---|
| `--select NAME` | Show a profile, and start the service if it does not run. `NAME` is described below |
| `--saver [NAME]` | Start the [screen saver](USER_GUIDE.md#screen-saver), the chosen one or one of `marble`, `fireflies`, `whale`, `train`, `snow`, `river`, `lighthouse`, `seed`, `lanterns`, `dominoes` and `own` |
| `--signal NAME VALUE` | Set a signal that effects can follow, for 10 seconds. See [below](#signals-and-colors-from-your-own-programs) |
| `--sensors` | Print the temperatures and the speeds of fans and pumps, each with its name as a signal. Linux only. It only reads |
| `--event NAME` | Say that something happened, for effects that change when a program says so. See [below](#signals-and-colors-from-your-own-programs) |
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

On GNOME, `--install` sets Ctrl+Alt+Shift+1 to 7, Ctrl+Menu, Ctrl+Alt+Shift+9 and Ctrl+Alt+Shift+0, and stops without a change if one of them is taken. On
another desktop, give a command such as `python3 /path/to/v4lighting.py --select next` a shortcut in the keyboard settings of your system.

## Signals and colors from your own programs

Switch on **Settings → Apps → Let programs on this computer use the lights**, and keep the service running. Then

```
python3 v4lighting.py --signal build 40
```

sets the signal `build` to 40 for 10 seconds. While it is there, the Studio offers it under **Follows**. The command prints nothing and ends with
code 0, or says what is wrong and ends with another code.

A program that does this often, or needs more, talks to the service directly. It sends JSON objects, one on a line, and gets one line back for each:
`{"ok": true}`, or `{"ok": false, "why": "..."}`.

| | Where |
|---|---|
| Linux | The Unix socket `v4-lighting/interface.sock` in the folder that `$XDG_RUNTIME_DIR` names |
| Windows | `127.0.0.1`, on the port in `%LOCALAPPDATA%\V4 Lighting\interface.json`. First send `{"token": "..."}` with the token from that file. Both are new after each start |

| Message | What it does |
|---|---|
| `{"do": "signal", "name": "build", "value": 40}` | Sets a signal. Names have up to 40 of `a-z`, `0-9`, `_`, `-` and `.`. As you like also `low` and `high` (0 and 100, where a bar is empty and full), `label` and `unit` for the window, and `seconds` until it is forgotten (10, at most 3600) |
| `{"do": "event", "name": "goal"}` | Says that something happened. An effect of the profile that shows can wait for it, in the Studio under **Changes by itself** |
| `{"do": "color", "device": "1532:0287", "keys": {"W": "#FF8000"}}` | Colors keys. `"lights": {"0": "#FF8000"}` does the same by number, for any device, and `"color": "#FF8000"` colors all of it. It lasts `seconds`, 5 and at most 5: send it again before that to keep it |
| `{"do": "profile", "name": "Ice Blue"}` | Chooses a profile, as `--select` does, at most once a second |
| `{"do": "list"}` | Gives the devices with their ids and keys, the profiles, and the signals as they are now |

```python
import json, os, socket

with socket.socket(socket.AF_UNIX) as link:
    link.connect(os.environ["XDG_RUNTIME_DIR"] + "/v4-lighting/interface.sock")
    link.sendall(json.dumps({"do": "signal", "name": "build", "value": 40, "unit": "%"}).encode() + b"\n")
    print(link.recv(1000).decode())
```

What to expect:

- Colors and signals change the lights at most twice a second, and fade over 0.4 seconds. It is made for showing something, not for films. An event
  starts its effect at once.
- Brightness, the limits for supplies and the protection against flashing hold for these colors as for any effect. A device that wears out with
  changes takes none, and one that is switched off stays dark.
- A message has at most 32768 bytes, there are at most 64 signals, 8 programs at a time, and about 200 messages a second from each.
- The interface is for your own user only. But every program that you run can use it while it is switched on.

## What the app sees on your computer

These send nothing to any device.

| Command | What it prints |
|---|---|
| `python3 -m v4.devices.catalog` | Every device that is plugged in, and how it could be lit |
| `python3 -m v4.devices.catalog --report 1234:5678` | Linux: what a developer needs to add the device with that USB number, without serial numbers |
| `python3 -m v4.devices.inside` | Linux: the memory modules, by maker and part number. Linux reads them, and serial numbers are left out |
| `python3 -m v4.devices.products` | Checks the lists of supported products |
