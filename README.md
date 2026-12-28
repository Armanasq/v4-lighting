<div align="center">

<img src="docs/images/logo.svg" width="112" alt="">

# V4 Lighting

**One picture of light across your keyboard, mouse, mousepad and light strips.**

[![CI](https://github.com/Armanasq/v4-lighting/actions/workflows/ci.yml/badge.svg)](https://github.com/Armanasq/v4-lighting/actions/workflows/ci.yml)
![Status: early version](https://img.shields.io/badge/status-early%20version-orange)
![Windows and Linux](https://img.shields.io/badge/platforms-Windows%20%7C%20Linux-blue)
![Python 3.10 or newer](https://img.shields.io/badge/python-3.10%2B-blue)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-green)](LICENSE)

[Install](#install) · [Devices](#supported-hardware) · [User guide](docs/USER_GUIDE.md) · [Troubleshooting](docs/FAQ.md) · [Documentation](docs/README.md)

<img src="docs/images/screenshot-desk.jpg" width="900" alt="The Desk page: a keyboard, mouse, desk mat and light strips placed on a drawn desk, with one wave of color running across all of them.">

</div>

V4 Lighting knows where each of your lights is, in millimeters, and treats the keys, the mousepad, the mouse and the strips as points of one
picture. An effect moves across all of them at its real speed: a wave leaves the keyboard and arrives at the strip when it should.

It runs on your computer only: no account, no usage data, no update checks.

> [!WARNING]
> **Use it at your own risk.** V4 Lighting sends messages to your hardware that its makers have not checked, approved or documented. A wrong
> message can damage a device for good, and a maker may refuse warranty for it. Most drivers have only met simulated devices: see
> [which hardware was tried](#supported-hardware). It comes without any warranty. Read the [disclaimer](docs/SAFETY.md#disclaimer) first, also
> if flashing light is a danger to you or to somebody near you.

## Features

- **One effect over everything:** rainbow, waves, embers, a steady color, rings around the keys you press, or the music the computer plays.
- **A desk you can arrange:** put devices where they really are, see the effect at every point, and give regions an effect of their own.
- **A room in 3D:** walls, furniture, lamps and strips around corners.
- **Profiles in layers:** make your own in the Studio, set one per app, import vendor profiles, save and share them as files.
- **Per device:** key colors, what shows when you type or are away, a key and light test, and a power limit for strips.
- **Out of the way:** a background service, an icon in the notification area, shortcuts that work in every app (Windows and GNOME), and
  lights that go off when nobody is there.
- **Careful with hardware:** a driver sends only what is on its list, and one that nobody has tried stays off until you switch it on.

## Screenshots

| | |
|---|---|
| <img src="docs/images/screenshot-gear.jpg" alt="The Gear page with a card for each of six devices."> | <img src="docs/images/screenshot-room.jpg" alt="The Room page: a 3D room lit by the lights of the desk."> |
| **Gear**: what was found, and whether it is lit | **Room**: the same lights in 3D |
| <img src="docs/images/screenshot-mesh.jpg" alt="A grid of points over the desk, each in the color of the effect at its place."> | <img src="docs/images/screenshot-looks.jpg" alt="The Profiles page with a list of profiles and their colors."> |
| **Mesh**: the effect at every point of the desk | **Profiles**: yours and ready-made ones |
| <img src="docs/images/screenshot-settings.jpg" alt="The Settings page with its sections at the left."> | |
| **Settings** | |

The pictures show a made-up desk of six devices, drawn by the real app and its engine.

## Supported hardware

**Lit on real hardware**, all on one computer:

| Device | Linux | Windows |
|---|---|---|
| Razer BlackWidow V4 keyboard | own driver | through Razer Synapse |
| Razer Goliathus Extended Chroma mousepad | own driver | through Razer Synapse |
| Keyboard of the MSI Titan GT77HX laptop | own driver | through SteelSeries GG |
| MSI M99 Pro mouse | own driver | own driver |
| BanlanX SP548E strip controller | Bluetooth | Bluetooth |

They were tried under Linux first; the Windows ways are newer and less tried. The lights at the back of the MSI Titan stay dark.

**Everything else is untested on real hardware.** There are USB drivers for several hundred products of many makers, and ways to strips and
lamps over the network, Bluetooth and serial ports. They follow what other open projects found out, and were tested against simulated devices.
On Windows the app's own USB drivers are new, and none has been tried on a real device there.

The full list, per system: **[Supported devices](docs/DEVICES.md)**. If you try one, please
[tell us what you saw](https://github.com/Armanasq/v4-lighting/issues/new/choose): it is the most useful thing you can give.

## Install

> [!IMPORTANT]
> The files are on the [releases page](https://github.com/Armanasq/v4-lighting/releases). While no version is published there,
> [run the app from source](#from-source).

### Release files

| File | For |
|---|---|
| `v4-lighting-X.Y.Z-windows-x64-setup.exe` | Windows installer: for your user only, no administrator rights |
| `v4-lighting-X.Y.Z-windows-x64-portable.zip` | Windows without installing: unpack it and start `V4Lighting.exe` |
| `v4-lighting_X.Y.Z-1_amd64.deb` | Ubuntu 22.04 or newer, Debian 12 or newer |
| `v4-lighting-X.Y.Z-1.x86_64.rpm` | Fedora, openSUSE Tumbleweed |
| `v4-lighting-X.Y.Z-1-x86_64.pkg.tar.xz` | Arch Linux |
| `v4-lighting-X.Y.Z.tar.gz` | The source archive, for other Linux distributions |
| `v4-lighting-X.Y.Z-windows-x64.cdx.json` | The list of what is packed into the Windows program (CycloneDX); you don't need it to install |
| `SHA256SUMS` | The checksum of each of these files |

The Windows files need Windows 10 (1809 or newer) or 11, 64-bit, and nothing else. See
**[Install on Windows](docs/INSTALL_WINDOWS.md)** for what each device needs, updating and removing.

The Linux packages are for 64-bit Intel and AMD computers and bring their own copy of Qt. Each is installed, checked and removed on a clean
copy of these systems for every change, but only Ubuntu 22.04 was used with real devices. See
**[Install on Linux](docs/INSTALL_LINUX.md)**.

### Check your download

Download `SHA256SUMS` from the same release. On Linux, in the folder with both:

```
sha256sum --check --ignore-missing SHA256SUMS
```

On Windows, compare what this prints with the line of that file in `SHA256SUMS`:

```powershell
Get-FileHash .\v4-lighting-X.Y.Z-windows-x64-setup.exe -Algorithm SHA256
```

**The Windows files are not signed**, so SmartScreen may show *Windows protected your PC*; **More info → Run anyway** starts the installer.
A checksum shows that your file is the one in the release, not who built it. Download only from this repository, and leave your protection on.

### From source

```
git clone https://github.com/Armanasq/v4-lighting
cd v4-lighting
```

**Windows**, with 64-bit Python 3.13 (no compiler is needed):

```powershell
py -3.13 -m pip install -r requirements-windows.txt
py -3.13 v4lighting.py
```

**Linux**, with Python 3.10 or newer (used on Ubuntu 22.04):

```
python3 v4lighting.py
```

The app says what is missing and asks before it installs or downloads anything. The largest part is Qt, which draws the window: about 85 MB,
or up to 350 MB where the system has its own package. It asks for your password only for named things, and
[says what each one opens](docs/SAFETY.md#what-linux-asks-your-password-for).

## Quick start

1. Open the app. **Gear** shows your devices; one that is not lit says why.
2. On **Desk**, drag each device to where it really is.
3. Pick a profile in the top bar.
4. In **Settings → General**, turn on **Light everything when I sign in**.

Closing the window leaves the lights on; **Quit V4 Lighting** ends both. The [user guide](docs/USER_GUIDE.md) describes every page.

### From a terminal

Use `py -3.13` in place of `python3` on Windows.

| Command | What it does |
|---|---|
| `python3 v4lighting.py --select NAME` | Show a profile by its name. Also `next`, `previous-profile`, and `off` to turn the lights off |
| `python3 v4lighting.py --quit` | Close the window and the lights |
| `python3 v4lighting.py --install` | Start at sign-in. On Linux also the app menu entry and, on GNOME, shortcuts |
| `python3 v4lighting.py --uninstall` | Undo that |
| `python3 v4lighting.py --diagnose` | Print what a problem report needs, without serial numbers or addresses |

All options: [command line](docs/COMMAND_LINE.md).

## Safety

A wrong message can damage hardware for good, so the app is strict:

- Its USB drivers check every byte and send only what is on a list from a published source. Never firmware or key meanings. A mouse's resolution and
  polling rate change only when you change them.
- A device the app does not know gets nothing, and an untried one waits for you.
- Devices that may wear out from being written to get still pictures or counted, limited changes.
- A powered light strip stays dim until you say what feeds it. A fused supply is still needed.

This lowers the risk but can't rule it out: no maker has checked this work. Read [safety, permissions and privacy](docs/SAFETY.md), which also
has the [disclaimer](docs/SAFETY.md#disclaimer) and says how to remove the app completely.

## Is it for you?

V4 Lighting is for a desk whose lights should act as one. Other projects do other things better:

- **[OpenRGB](https://openrgb.org)** has drivers for far more devices, tried by many people, and also lights memory modules and graphics cards.
- **[OpenRazer](https://openrazer.github.io)** with a program such as Polychromatic also sets what else a Razer device can do, on Linux.
- **[liquidctl](https://github.com/liquidctl/liquidctl)** controls coolers and power supplies, not only their lights.
- **[Artemis](https://artemis-rgb.com)** shows what happens in games and apps, through plugins. Its license is for noncommercial use.

Never let two programs light the same device. The app tells you when it sees one that would.

## Help and contributing

- Something not working? [Questions and troubleshooting](docs/FAQ.md), then an [issue](https://github.com/Armanasq/v4-lighting/issues/new/choose).
- A security problem: [SECURITY.md](SECURITY.md), not an issue.
- To change something: [CONTRIBUTING.md](CONTRIBUTING.md), [building](docs/dev/BUILDING.md) and [architecture](docs/dev/ARCHITECTURE.md).
- What is planned: [roadmap](ROADMAP.md). What changed: [changelog](CHANGELOG.md).

## License

Copyright (C) 2026 Arman Asgharpoor Golroudbari

V4 Lighting is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License
as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version
(`GPL-3.0-or-later`). It comes without any warranty. The full text is in [LICENSE](LICENSE).

## Credits

V4 Lighting learned from other open projects, above all [OpenRazer](https://openrazer.github.io), [OpenRGB](https://openrgb.org) and
[liquidctl](https://github.com/liquidctl/liquidctl). The sources are named in the files that owe them something: the drivers in `v4/native/`
and the product families in `v4/devices/products/families/`. See [third-party notices](THIRD-PARTY-NOTICES.md), also for the licenses of the
font, the icons and the [notices](v4/devices/network/NOTICES) behind the smart lights.

Product names are trademarks of their owners and only say which devices are meant. This project is not affiliated with or endorsed by any of them.
