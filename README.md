# V4 Lighting

One place for the lights of a whole desk and room. V4 Lighting treats the keys, the mousepad, the mouse and the light strips as points of
one picture: it knows where each light is, in millimeters, and an effect moves across all of them at its real speed.

![The desk seen from above, with a mesh of points over it. Each point shows the color of the effect at its place, and the points that have a light have a ring.](docs/images/mesh.jpg)

*The mesh page: what the effect does at every point of the desk, also where there is no light.*

- **Gear**: every device that was found, and whether it is lit. If it is not, the page says why. The page of a keyboard can test its keys and lights.
- **Desk**: put the devices where they really are, and give parts of the desk an effect of their own.
- **Room**: the same in 3D, with walls, furniture and strips that go around corners.
- **Looks**: rainbow, waves, embers, one steady color, rings around the keys you press, or the music that is playing. Change them in
  layers and save your own.

The project is young. It is built and used on one computer, with Linux and Windows.

## Start it on Linux

You need Python 3.10 or newer. In the folder of the app:

```
python3 v4lighting.py
```

The app says what is missing and asks before it installs or downloads anything. The largest part is Qt, which draws the window: about 85 MB, or up to 350 MB
where the system has its own package. It knows the packages of Debian, Ubuntu, Fedora, Arch and openSUSE, but it is used only on Ubuntu 22.04.

| Command | What it does |
|---|---|
| `python3 v4lighting.py --select NAME` | Show a look by its name. Also `next`, `previous-profile`, and `off` to release the lights |
| `python3 v4lighting.py --quit` | Close the window and the lights. If you only close the window, the lights go on |
| `python3 v4lighting.py --install` | On GNOME: app menu, start at login and shortcuts. Stops without a change if a shortcut is taken |
| `python3 v4lighting.py --setup` | Install what is still missing |

The shortcuts are Ctrl+Alt+Shift and 1 to 7 for the first looks, Ctrl+Alt+Shift+0 to release the lights and Ctrl+Menu for the next look.

Music follows what the computer plays, never a microphone. Rings around keys and a look for the app in front need an X11 session: Wayland
does not tell apps about keys and windows. Going dark when the computer is not used works on X11, and on Wayland with GNOME.

### When it asks for your password

Only for these, and it says which one before:

- **Access to the lights**: one system rule for the light controls of the devices it knows. It gives no access to what you type. The lights
  of a Razer mouse share a part with its movement, so with such a mouse other programs of yours can read that too.
- **The light of the MSI M99 Pro mouse**: a small program that can only read this light and set its color and effect. Every program
  that you run can start it, so it makes at most 6 changes in a minute, 50 in a day and 1000 in a year: the mouse may
  keep them in a memory that wears out.
- **Faster Bluetooth lights**: a small program that asks for shorter pauses in the connection to a light, so that moving patterns run in
  smaller steps. Linux lets only the administrator do that. Every program that you run can start it, but it does nothing to devices that
  are paired and works at most 6 times in a minute. The lights work without it too.
- **Packages of your system** that are missing: a C compiler, NumPy, Qt or the PulseAudio tools.

All that runs with these rights is in one file that you can read first: [setup-root.sh](v4/system/setup-root.sh).

### Remove it

```
python3 v4lighting.py --quit
python3 v4lighting.py --uninstall
```

This removes the menu entry, the shortcuts, the system rule, the programs for the mouse and for Bluetooth and the app's own copy of Qt. Then delete the folder
of the app: your looks are in it, in `looks.json`. Keys of network lights are in `~/.config/v4-lighting`. Packages of your system stay.

## Windows

You need Windows 10 or 11 and 64-bit Python 3.13. No compiler is needed: the lighting engine comes ready-built, in
[v4/native/prebuilt](v4/native/prebuilt). In the folder of the app:

```powershell
py -3.13 -m pip install -r requirements-windows.txt
py -3.13 v4lighting.py
```

To get exactly the versions of all parts that are listed for it, each checked by its hash, install with
`py -3.13 -m pip install --require-hashes -r requirements-windows.lock` instead.

| Device | How it is lit | What it needs |
|---|---|---|
| Razer keyboard, mousepad and other Razer devices | Razer's Chroma service | Razer Synapse running, and V4 Lighting switched on in Chroma > Connect |
| Keyboard of the MSI Titan GT77HX | SteelSeries GG (GameSense) | SteelSeries GG running. The lights at the back stay dark: GG accepts colors for them and none arrives |
| MSI M99 Pro mouse | its own HID interface | Your switching it on, if V4 Lighting never lit it |
| Devices with the HID LampArray standard | V4 Lighting's own driver | Never tried on a real one. Switch off Windows' Dynamic Lighting for the device |
| Network and Bluetooth lights, such as the SP548E | directly | **Gear → Add lights → Network and Bluetooth**. Close any phone app that already has the strip open |

The mouse keeps its settings in its own memory, so the app sends a change only after the controls settle and limits how many it makes. Switched
off, the mouse gets back what it showed before, if it let the app read that.

If another lighting program runs that can reach a lit device, such as SignalRGB or OpenRGB, the card of the device says so.

### Every day

- **Gear → Settings → Light everything when I sign in** starts the lights with Windows (or `py -3.13 v4lighting.py --install`). If the lighting
  service crashes, it is started again.
- Closing the window leaves the lights on. **Quit V4 Lighting** in Settings ends both (or `--quit`).
- Ctrl+Alt+Shift with 1 to 7 shows the first looks, with 8 MSI Aurora and with 0 releases the lights; Ctrl+Menu goes to the next look. Settings
  can switch these shortcuts off.
- Your looks, their history and the log are in `%LOCALAPPDATA%\V4 Lighting`. Looks that an earlier version kept beside the program are copied
  there once.

To remove it, run `py -3.13 v4lighting.py --uninstall`: it closes the app, and removes its start at sign-in and its entry in SteelSeries GG. Then
delete the folder of the app, and the folder in `%LOCALAPPDATA%` if you don't want to keep your looks.

### Bring in earlier looks

To bring in a copy of the earlier V4 Lighting settings, pass the folder that contains its `profiles.json` and optional
`steelseries_profiles.json` to `--import-legacy`. Imported looks appear alongside your existing Studio looks in **Profiles**.

### Vendor lighting profiles

In **Profiles → Yours**, use **Refresh vendor profiles**: it brings in what is found on this computer. The command-line equivalent is
`py -3.13 v4lighting.py --import-vendors`. Open an exported Razer `.ChromaEffects` file through **Load from a file**
or `py -3.13 v4lighting.py --import-chroma PATH`. Refreshing a vendor profile preserves Studio layers that you have edited.

| Source | What Studio uses |
| --- | --- |
| [SteelSeries Engine](https://github.com/SteelSeries/gamesense-sdk/blob/master/doc/api/json-handlers-full-keyboard-lighting.md) | The saved keyboard and rear-light color stops, timing, and assignments. |
| SteelSeries Prism | Visible global effects imported as reusable Desk and Room looks. The saved per-device layouts target other models. |
| [Razer Chroma](https://dl.razerzone.com/master-guides/RazerSynapse3/CHROMASTUDIO-en.pdf#page=6) | Supported layers in exported Chroma Studio files. Studio uses the saved gradient stops and compatible key assignments, and groups nearby phases if a wave exceeds the layer limit. |
| [MSI Mystic Light](https://us.msi.com/support/technical_details/DT_SW_Mystic_Light) | The M99 Pro's built-in lighting modes through the existing HID backend. Color and brightness updates still use the mouse's write limits. |

Studio approximates vendor wave geometry and resamples gradient stops.

**MSI Aurora - all devices** is there on the Titan, and where SteelSeries GG has an Aurora profile. It uses the laptop keyboard's radial palette on the
BlackWidow and the laptop chassis palette on the mousepad, mouse and desk strip. A whole-desk look takes priority over each device's own look and
application rules. Choose another look to return to those. The M99 Pro uses its built-in Wave with the available Aurora colors.

Under **Gear → Settings → Lights**, **Razer lighting control** switches the Razer devices between V4 Lighting and Synapse / Chroma Studio. The other
devices keep running. **Use SteelSeries GG for the laptop during Aurora** shows the laptop's active GG profiles while other devices follow Aurora in
Studio. Select Aurora for both laptop entries in GG for the original keyboard and rear effects. V4 Lighting takes the laptop's lights back when you
choose a different look.

## Devices

These were lit on real ones:

- Razer BlackWidow V4, keyboard
- Razer Goliathus Extended Chroma, mousepad
- The keyboard of the MSI Titan GT77HX laptop
- MSI M99 Pro, mouse
- BanlanX SP548E, controller for light strips, over Bluetooth

**All other drivers were only tested on simulated devices.** They follow what other open projects found out, but nobody has seen them light
a real one yet. If you try one, please tell us what you saw.

- `python3 -m v4.devices.catalog` lists what is plugged into your computer and how it could be lit. It sends nothing to any device.
- The models with a driver, by maker, are in [products/makers](v4/devices/products/makers), and those that were lit on a real one say
  `tested`. `python3 -m v4.devices.products` checks these lists.

**Add lights** on the Gear page shows what is connected but not lit, and why. It also searches for lights on the network and over Bluetooth, and
sets up strips on a serial port. This page is new: it was only tried with simulated devices.

The lights at the back of the MSI Titan stay off, whatever you choose: nobody has lit them with single colors yet.

## Safety

- The app's own drivers for USB devices check every byte before it goes out and send only what is on their list. Each list comes from a
  published source that is named in the driver.
- Never on a list: new firmware, new meanings for keys and buttons, and settings of a mouse's sensor.
- Nothing is meant to stay in a device, but some store what they get, or nobody knows whether they do. Devices that may store each color get
  one still picture, and the app says so on their card. The MSI M99 Pro mouse runs an effect of its own, and the app counts and limits the
  changes. The SP548E keeps the last steady color.
- A light strip with a supply of its own stays dim until you say on its page what feeds it: the app then dims it to what that supply can give. That
  helps, but it is an estimate from the colors. A supply with a fuse or one that switches itself off is still needed.
- A device that the app does not know gets nothing.
- Serial numbers and network keys are never logged or exported.

This lowers the risk but can't rule it out: no maker has checked this work.

## Build on it

- [ARCHITECTURE.md](docs/ARCHITECTURE.md): the parts and the rules between them.
- [DESIGN.md](docs/DESIGN.md): how the window is meant to work, and why.
- [HARDWARE.md](docs/HARDWARE.md): what is known about the devices, with sources.
- [The product list](v4/devices/products/README.md): how to add a device.

`python3 tests/run_checks.py` runs the checks on Linux or Windows, on a copy of the app and without touching a real device, and says which it
left out and why. After a change of `v4/native/engine.c`, `engine.h` or `room_light.c`, build the libraries for Windows anew with
`python3 tests/prebuilt_check.py --build` (it needs `pip install ziglang`).

`python3 tests/structure_check.py` checks the rules in a second. `python3 tests/window_check.py` uses the window like a person would, on a
screen of its own and with simulated devices. It needs Xvfb, xdotool,
`dbus-run-session` and a C compiler, and takes several minutes.

## License

Copyright (C) 2026 Arman Asgharpoor Golroudbari

V4 Lighting is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License
as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version
(`GPL-3.0-or-later`). It comes without any warranty. The full text is in [LICENSE](LICENSE).

It learned from other open projects, above all OpenRazer, OpenRGB and liquidctl. The sources are named in the files that owe them
something: the drivers in `v4/native/` and the product families in `v4/devices/products/families/`. The notices of those under the MIT
License that the smart lights owe something are in [NOTICES](v4/devices/network/NOTICES). The font (SIL Open Font
License) and the icons in `v4/window/` keep their own licenses, which lie next to them.
