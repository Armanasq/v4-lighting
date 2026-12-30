# Questions and troubleshooting

Start with the card of the device on **Gear**: a device that is not lit says why there, and **Gear → Add lights** shows what is connected.

- [Which devices work?](#which-devices-work)
- [A device stays dark](#a-device-stays-dark)
- [Another lighting program](#another-lighting-program)
- [Razer on Windows](#razer-on-windows)
- [SteelSeries GG and the MSI Titan](#steelseries-gg-and-the-msi-titan)
- [The MSI M99 Pro mouse changes late](#the-msi-m99-pro-mouse-changes-late)
- [Bluetooth and network lights](#bluetooth-and-network-lights)
- [Linux permissions](#linux-permissions)
- [Wayland](#wayland)
- [The lights stay on, or go off](#the-lights-stay-on-or-go-off)
- [The app does not start](#the-app-does-not-start)
- [My profiles are gone or changed](#my-profiles-are-gone-or-changed)
- [Windows warns about the installer](#windows-warns-about-the-installer)
- [Make a problem report](#make-a-problem-report)

## Which devices work?

See [the list](DEVICES.md). It says which devices someone has tried on real hardware. Most have only been tried on simulated ones.

## A device stays dark

- **It is new to the app's list.** A USB driver that nobody has tried on a real device stays off until you press **Switch on** or **Try it**.
  Close the maker's program first.
- **The app does not know it.** It gets nothing. On Linux, `python3 -m v4.devices.catalog --report 1234:5678` prints what a developer needs,
  for a [device report](https://github.com/Armanasq/v4-lighting/issues/new/choose).
- **It follows the LampArray standard (Windows).** Switch off Windows' *Dynamic Lighting* for the device.
- **It is a strip with its own power supply.** It stays dim until you say on its page what feeds it.
- **The app says it is lit, but it is not.** Say so in a report: what you see on the device is what counts.

## Another lighting program

Two programs that light one device undo each other's colors.

- A device that nobody has tried waits while its maker's program or another lighting program runs, and its card says which to close.
- A tried device stays lit, and its card warns you if another lighting program runs that can reach it.
- **Another copy of V4 Lighting runs the lights:** choose **Use this one** to take over.

## Razer on Windows

Razer devices are lit through Razer's Chroma service.

- **"Razer Synapse and Chroma are not running":** start Razer Synapse.
- **"V4 Lighting is switched off in Razer Chroma":** open the Razer Chroma app, go to **Connect** and switch V4 Lighting on.
- **"Chroma Apps are disabled":** turn them on in Razer Chroma → Connect.
- Chroma lights all devices of a kind alike: two Razer mice show the same.
- The Goliathus can be lit through Chroma Link, and other Chroma Link devices then show its color too. Switch that in **Settings → Lights**.
- To use your Chroma Studio effects instead, set **Settings → Lights → Razer lighting control** to *Synapse / Chroma Studio*.

## SteelSeries GG and the MSI Titan

- The keyboard of the MSI Titan GT77HX needs SteelSeries GG running. If it is closed, the app offers **Start SteelSeries GG**; Windows may ask
  for your permission.
- **The lights at the back stay dark.** SteelSeries GG accepts colors for them and none arrives, so the app leaves them alone.
- **Settings → Lights → Use SteelSeries GG for the laptop during Aurora** shows GG's own profile on the laptop while the other devices go on.
  Choose Aurora for both laptop entries in GG to get its own keyboard and rear effects. The app takes the laptop's lights back when you
  choose another profile.

## The MSI M99 Pro mouse changes late

That is on purpose. The mouse keeps its settings in a memory that wears out, so the app sends a change only after your choice has stood still
for 2 seconds (10 if the last change was just before), and makes at most 6 changes a minute, 50 a day and 1000 a year. Music, typing and the
app in front change nothing on it.

## Bluetooth and network lights

- Switch Bluetooth on, and close any phone app that is connected to the strip: most strips take one connection.
- **Search now** only looks on your own network. A light in another network can be added by its address.
- A light that wants a token or pairing says so when you add it.
- Some Bluetooth controllers (ELK and SP63x) are Linux only. The [device list](DEVICES.md) says where each works.
- **Moving patterns are jerky on Linux:** the app offers **Make them faster**, see [Safety](SAFETY.md#what-linux-asks-your-password-for).

## Linux permissions

- The app asks for your password only for the things in [this table](SAFETY.md#what-linux-asks-your-password-for), and says first what it
  opens.
- **No password dialog appears:** the message then shows the command to run in a terminal instead.
- **A device still waits after you allowed access:** unplug it and plug it in again, or restart the computer.
- **A strip on a serial port:** your user needs the group that the message names. Add it, then sign out and in again.
- **"This Linux distribution is not known":** the app knows the packages of Debian, Ubuntu, Fedora, Arch and openSUSE. Install the named
  packages yourself.

## Wayland

Wayland does not tell apps about keys, windows and where the mouse pointer is. So under Wayland there are no rings around the keys you press, no light that
follows the mouse or the screen, and no profile for the app in front. Going dark when nobody uses the computer works on X11, and on Wayland with GNOME.

## The lights stay on, or go off

- **Closing the window leaves the lights on.** Quit from **Settings → General** or the icon's menu, or with `--quit`.
- **They go off by themselves:** look at **Settings → Lights → When the lights go off**, including the settings for batteries.
- **They do not come back after a restart:** turn on **Settings → General → Light everything when I sign in**.
- **No icon in the notification area:** on Windows, look behind the arrow of the taskbar. GNOME needs the AppIndicator extension. The icon has not been tried on a real Linux
  desktop yet: say what you see.
- **Music effects do not move:** they follow what the computer plays, never a microphone.

## The app does not start

- **Windows: do not open it as administrator.** It refuses to, as your normal programs could then not reach it.
- `--selftest` says whether this copy is complete (see the [command line](COMMAND_LINE.md)).
- The log is `status.log`, and `service-errors.log` if the service crashed, in the [data folder](SAFETY.md#where-your-things-are).
- On Windows a service that crashes is started again, up to 4 crashes in 10 minutes. On Linux the window starts it again.

## My profiles are gone or changed

- **Settings → Backup** restores one of the last 20 backups that the app made. Restoring can be undone.
- **"These presets were saved by a newer V4 Lighting":** update this copy to change them.
- To move to another computer, use **Export** and **Import** there. Keys of network lights are not in the file.

## Windows warns about the installer

The files are not signed yet, so Windows may show *Windows protected your PC*. See [Install on Windows](INSTALL_WINDOWS.md) for how to check the
file and run it.

## Make a problem report

**Settings → About → Copy report**, or `--diagnose`. It names the version, the system, the USB devices by model number and the last lines of
the log, without serial numbers, addresses or your user name. Read it, then paste it into a
[new issue](https://github.com/Armanasq/v4-lighting/issues/new/choose) and say what you saw on the real lights.

For a security problem, do not open an issue: see [SECURITY.md](../SECURITY.md).
