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
packaged with Ubuntu 22.04 (3.2.0) is too old, so use OpenRazer's own packages, then restart.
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

From a terminal: `python3 v4lighting.py --select aurora` (or `next`, `off`, or the name of a profile).

## Profiles and apps

A **profile** is a style with all its settings under a name of your own. Applying one replaces the live settings of
its style; Undo on the Profiles page brings back what was there, also after you stepped through several.
`--select next-profile` and `--select previous-profile` step through your favorites, or through all if there are none.
Use them as the command of a shortcut in your system's keyboard settings.

On the **Apps** page an app gets its own lights while its window is in front. When you leave it, the lights go back
to what you chose. A style you choose yourself stays until you switch to another app. This needs an Xorg session on
Linux; Wayland does not tell apps which window is in front.

## Your settings

Everything is in `profiles.json` in this folder, so copying the folder moves your settings. Do not open it with a
version from before profiles: that one drops them the next time it saves. A damaged file is
kept as `profiles.broken.json`. Problems are logged in `status.log`.

## How it is built

The window and the lights are separate processes. The window edits `profiles.json` and `style.txt`; the
service watches both, renders, sends frames to the devices and shares each frame back for the preview.

| File in `v4/` | Job |
|---|---|
| `color.py`, `effects.py` | Settings and time in, one frame of colors out. No devices or files |
| `inputs.py` | Key presses, idle time and playback |
| `devices/` | One module per family of lights, and `hub.py` that runs them all |
| `service.py` | The loop: watch settings, render, draw, reconnect |
| `gui.py`, `layout.py` | The window, and the one table of keys, LEDs and key codes |
| `settings.py`, `ipc.py`, `desktop.py` | Validated settings, process communication, Linux menu and shortcuts |

To add a style: describe it in `STYLES` and `DEFAULTS` (`settings.py`) and render it in `effects.py`.
Run `smoke_test.py` after any change; its first lines say how.

## License

Copyright (C) 2026 Arman Asgharpoor Golroudbari

V4 Lighting is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License
as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version
(`GPL-3.0-or-later`). It comes without any warranty. The full text is in [LICENSE](LICENSE).

It learned from other open projects, above all OpenRazer, OpenRGB and liquidctl. The sources are named in the files that owe them
something: the drivers in `v4/native/` and the product families in `v4/devices/products/families/`. The notices of those under the MIT
License that the smart lights owe something are in [NOTICES](v4/devices/network/NOTICES). The font (SIL Open Font
License) and the icons in `v4/window/` keep their own licenses, which lie next to them.
