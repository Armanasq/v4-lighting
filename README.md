# V4 Lighting

Lighting for the Razer BlackWidow V4 keyboard and Goliathus Chroma mousepad, on Linux and Windows.

## Open the app

Linux:

```sh
python3 v4lighting.py
```

Windows (64-bit Python 3.13 with Tcl/Tk, Razer Synapse and Chroma running):

```powershell
py -3.13 -m pip install -r requirements-windows.txt
pyw -3.13 v4lighting.py
```

Closing the window leaves the lights on. `--quit` stops everything.

## Set up the lights on Linux

The app needs [OpenRazer](https://openrazer.github.io/#download) with BlackWidow V4 support. The version
packaged with Ubuntu 22.04 (3.2.0) is too old, so use OpenRazer's own packages, then log out and in.
Until then the app opens and shows a preview only.

To add V4 Lighting to the app menu, start it at login and register the shortcuts in GNOME:

```sh
python3 v4lighting.py --install
```

`--uninstall` undoes this. Both use the app where it is, so run `--install` again if you move the folder.

## Styles and shortcuts

| Shortcut | Style | |
|---|---|---|
| Ctrl+Alt+Shift+1 | Synced Rainbow | |
| Ctrl+Alt+Shift+2 | Per-Key Aurora | Drift, Cycle, Steps or Fixed; the mousepad can follow a key |
| Ctrl+Alt+Shift+3 | Ember | |
| Ctrl+Alt+Shift+4 | Ice Blue | |
| Ctrl+Alt+Shift+6 | Water Drop | On Linux it needs an Xorg session, not Wayland |
| Ctrl+Alt+Shift+7 | Music Spectrum | Follows system playback, never a microphone. Reselect it after changing outputs |
| Ctrl+Menu | Next style | Gaming Mode (Fn+F10) blocks the Menu key |
| Ctrl+Alt+Shift+0 | Release the lights | Synapse, OpenRazer or the keyboard takes over |

From a terminal: `python3 v4lighting.py --select aurora` (or `next`, `off`).

## Your settings

Everything is in `profiles.json` in this folder, so copying the folder moves your settings. A damaged file is
kept as `profiles.broken.json`. Problems are logged in `status.log`.

## How it is built

The window and the lights are separate processes. The window edits `profiles.json` and `style.txt`; the
service watches both, renders, sends frames to the devices and shares each frame back for the preview.

| File in `v4/` | Job |
|---|---|
| `color.py`, `effects.py` | Settings and time in, one frame of colors out. No devices or files |
| `inputs.py` | Key presses, idle time and playback |
| `outputs.py` | OpenRazer and Razer Chroma. A new device is one class here |
| `service.py` | The loop: watch settings, render, draw, reconnect |
| `gui.py`, `layout.py` | The window, and the one table of keys, LEDs and key codes |
| `settings.py`, `ipc.py`, `desktop.py` | Validated settings, process communication, Linux menu and shortcuts |

To add a style: describe it in `STYLES` and `DEFAULTS` (`settings.py`) and render it in `effects.py`.
Run `smoke_test.py` after any change; its first lines say how.
