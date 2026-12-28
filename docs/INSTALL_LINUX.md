# Install on Linux

There is a package for each of these, all for 64-bit Intel and AMD computers (x86_64). Others can run the app [from the source
archive](#other-distributions-from-the-source-archive).

| System | File | Tried |
|---|---|---|
| Ubuntu 22.04 | `v4-lighting_X.Y.Z-1_amd64.deb` | Used with real devices |
| Ubuntu 24.04, Debian 12 and 13 | the same file | Installed, checked and removed on a clean copy of the system, without devices |
| Fedora 45, openSUSE Tumbleweed | `v4-lighting-X.Y.Z-1.x86_64.rpm` | the same |
| Arch Linux | `v4-lighting-X.Y.Z-1-x86_64.pkg.tar.xz` | the same |

Newer versions of these systems should work as long as their Python is older than 3.16. If you use one of those without real devices behind it,
a [report](https://github.com/Armanasq/v4-lighting/issues/new/choose) helps, also a good one. Read the [disclaimer](SAFETY.md#disclaimer) first.

While no version is on the [releases](https://github.com/Armanasq/v4-lighting/releases) page, [run it from source](#other-distributions-from-the-source-archive).

## The package

1. From the [releases](https://github.com/Armanasq/v4-lighting/releases) page, download the file for your system and `SHA256SUMS`.
2. Check that the file is the one that was released, in the folder where you saved both:

   ```
   sha256sum -c --ignore-missing SHA256SUMS
   ```

3. Install it, with what it needs from your system. The `./` is needed:

   ```
   sudo apt install ./v4-lighting_X.Y.Z-1_amd64.deb                                  # Ubuntu, Debian
   sudo dnf install ./v4-lighting-X.Y.Z-1.x86_64.rpm                                 # Fedora
   sudo zypper install --allow-unsigned-rpm ./v4-lighting-X.Y.Z-1.x86_64.rpm         # openSUSE
   sudo pacman -U ./v4-lighting-X.Y.Z-1-x86_64.pkg.tar.xz                            # Arch
   ```

   The packages are not signed, which is why `zypper` has to be told to take it. The checksum of step 2 is what you have instead.

4. Open **V4 Lighting** from the menu of your applications, or run `v4-lighting`. A device that was plugged in already may need to be
   unplugged once.

The lights start at sign-in if you switch that on in **Settings**, or run `v4-lighting --install`, which on GNOME also sets the shortcuts.
The package itself starts nothing.

### What the package adds to your system

It asks for no password later for what it already brings. For **every user of the computer** it installs:

| What | What it allows |
|---|---|
| A rule in `/usr/lib/udev/rules.d` | The person at the computer can set the lights of the devices that the app knows |
| `/usr/libexec/v4-lighting/mouse-light` | Read and set the light of the MSI M99 Pro mouse, at most 6 changes in a minute, 50 in a day and 1000 in a year |
| `/usr/libexec/v4-lighting/light-link` | Ask for shorter pauses in the Bluetooth connection to a light, at most 6 times in a minute |
| `/usr/libexec/v4-lighting/key-light` | Set the colors of the lights that share a part with the keys, and of some that Linux makes no device file for. It can't read what is typed |

[Safety, permissions and privacy](SAFETY.md) says exactly what each of these opens. Keyboards with QMK, VIA or Vial firmware are not part
of it: for one of those the app still asks, and says first what that allows.

The app itself is in `/usr/lib/v4-lighting`, with its own copy of Qt, as not every one of these systems has a PySide6 that is new enough. That
copy is updated only with V4 Lighting.

## Other distributions: from the source archive

You need Python 3.10 or newer. Download `v4-lighting-X.Y.Z.tar.gz` from the [releases](https://github.com/Armanasq/v4-lighting/releases)
page, unpack it into a folder of yours and start it there:

```
tar -xzf v4-lighting-X.Y.Z.tar.gz
cd v4-lighting-X.Y.Z
python3 v4lighting.py
```

It says what is missing (a C compiler, NumPy, Qt, the PulseAudio tools, access to the lights) and asks before it installs or downloads
anything. It knows the package names of Debian, Ubuntu, Fedora, Arch and openSUSE. Keep the folder where it is: the menu entry and the start
at sign-in point into it.

Where the system has no new enough PySide6, the app downloads its own copy of Qt (about 85 MB). That copy has no 3D, so the **Room** page is
not available with it. The packages have it.

## What each device needs

| Device | What it needs |
|---|---|
| USB keyboards, mice, mousepads, controllers and more | Access to the lights, which the package brings. [Supported devices](DEVICES.md) says which were tried on real hardware; most were not, and stay dark until you switch them on |
| Razer devices without a driver in the app | [OpenRazer](https://openrazer.github.io), installed as its project says |
| MSI M99 Pro mouse | The small program above, and your switching the light on if V4 Lighting never lit it |
| Keyboards with QMK, VIA or Vial firmware | Your switching it on, and your password once |
| Strips on a serial port | Your user in the group that the app names, then sign out and in again |
| Network and Bluetooth lights | **Gear → Add lights → Network and Bluetooth**. Close any phone app that already has the strip open |
| Keyboard, mouse and app profiles | Rings around the keys you press, a light that follows the mouse and a profile for the app in front need an X11 session. Wayland does not tell apps about these |
| Music effects | `parec`, from the package `pulseaudio-utils`. It reads what the computer plays, never a microphone |
| Icon in the notification area | KDE shows it, as does GNOME with the AppIndicator extension, which Ubuntu has switched on. It has not been tried on a real Linux desktop yet |

## Update

Download the newer package and install it the same way, over the old one. Then run `v4-lighting --quit` and open it again. There is no
package repository, so an update of your system does not find new versions, and the app does not check for them.

With the source archive, unpack the newer one over the old folder:

```
python3 v4lighting.py --quit
tar -xzf v4-lighting-X.Y.Z.tar.gz --strip-components=1 -C /path/to/your/folder
```

## Where your things are

| Installed from | Profiles, history, backups and log | Keys of network lights |
|---|---|---|
| The package | `~/.config/v4-lighting` | `~/.config/v4-lighting` |
| The source archive | In the folder of the app | `~/.config/v4-lighting` |

**Settings → Backup → Open folder** opens it. To move from a folder of the source to the package, first run `python3 v4lighting.py --uninstall`
in that folder, install the package, and before you open it copy what is there of these files:

```
mkdir -p ~/.config/v4-lighting
cp -n looks.json history.json style.txt profiles.json ~/.config/v4-lighting/
cp -rn pictures ~/.config/v4-lighting/
```

## Remove it

Each user who used it first takes back what is theirs (menu entry, start at sign-in, shortcuts, the rule for a QMK keyboard):

```
v4-lighting --uninstall
```

Then remove the package:

```
sudo apt remove v4-lighting        # Ubuntu, Debian
sudo dnf remove v4-lighting        # Fedora
sudo zypper remove v4-lighting     # openSUSE
sudo pacman -R v4-lighting         # Arch
```

This removes the app, the rule and both programs, also those that a copy run from the source had installed: such a copy would ask again.
Two things stay, and `apt purge` or `pacman -Rn` does not delete them either:

- Your profiles in `~/.config/v4-lighting`. Delete the folder to remove them.
- `/var/lib/v4-lighting`, which counts how often the MSI mouse was written, so that the limit still holds after a new install.

With the source archive: run `python3 v4lighting.py --quit` and `python3 v4lighting.py --uninstall`, then delete the folder. Your profiles are
in it, in `looks.json`.

## If something is wrong

See [questions and troubleshooting](FAQ.md). `v4-lighting --selftest` says whether the program is complete, and `v4-lighting --diagnose` prints
what a [problem report](https://github.com/Armanasq/v4-lighting/issues/new/choose) needs. From the source, use `python3 v4lighting.py` in place
of `v4-lighting`: with the app's own copy of Qt, the self-test reports the missing 3D part. With the package, `man v4-lighting` lists every
option.

If `apt` says that a package is missing or broken, `sudo apt update` and then `sudo apt install ./v4-lighting_X.Y.Z-1_amd64.deb` again.
