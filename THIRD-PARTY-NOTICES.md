# Third-party notices

V4 Lighting is GPL-3.0-or-later, see [LICENSE](LICENSE). It contains or is shipped with work of others, under their own licenses.

## In this repository

| What | From | License |
|---|---|---|
| Icons in `v4/window/icons` | [Lucide](https://lucide.dev), in parts Feather | ISC and MIT, [text](v4/window/icons/LICENSE) |
| Font in `v4/window/fonts` | [Barlow](https://github.com/jpt/barlow), Copyright 2017 The Barlow Project Authors | SIL Open Font License 1.1, [text](v4/window/fonts/OFL.txt) |
| Messages and tables of some network lights | pywizlight, UniLED, elkbledom, xled | MIT, [notices](v4/devices/network/NOTICES) |
| Parts of recorded game messages in `tests/games_check.py` | [Gegenschlag](https://github.com/k0valik/Gegenschlag), Copyright (c) 2026 k0valik, and [dota2-gsi](https://github.com/MrBean355/dota2-gsi), Michael Johnston | MIT and [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) |

The USB drivers in `v4/native` were written from what other projects found out, above all [OpenRGB](https://openrgb.org),
[OpenRazer](https://openrazer.github.io), [liquidctl](https://github.com/liquidctl/liquidctl) and the Linux kernel. Each file names its
sources at its top, with their authors and licenses.

## In the ready-built packages

The Windows packages also contain the following. Their license texts are in the folder `licenses` of the package.

| What | License |
|---|---|
| [Python](https://www.python.org) | Python Software Foundation License |
| [Qt](https://www.qt.io) through [PySide6 and Shiboken](https://wiki.qt.io/Qt_for_Python) | LGPL-3.0, which GPL-3.0 includes |
| [NumPy](https://numpy.org) | BSD-3-Clause |
| [hidapi](https://github.com/trezor/cython-hidapi) | BSD-style, one of the three it offers |
| [Bleak](https://github.com/hbldh/bleak) and [PyWinRT](https://github.com/pywinrt/pywinrt) | MIT |
| [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch) with PortAudio | MIT |
| [PyInstaller](https://pyinstaller.org)'s start program | GPL-2.0-or-later with an exception that allows any license |

The Linux package (`.deb`) contains Qt through PySide6 and Shiboken, with the copy of ICU that comes with Qt
([Unicode license](https://github.com/unicode-org/icu/blob/main/LICENSE)). The rest it takes from the system. Its license texts are in
`/usr/share/doc/v4-lighting/copyright`.

Qt and PySide6 are separate library files in the folder of the program and may be replaced by other builds of the same version. Their source
is at [download.qt.io](https://download.qt.io/official_releases/).

## Names

Razer, SteelSeries, MSI, Logitech, Corsair, ASUS and other names are trademarks of their owners. V4 Lighting is not made, checked or
endorsed by any of them. They are used only to say which devices and programs it works with.
