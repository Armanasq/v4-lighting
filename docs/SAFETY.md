# Safety, permissions and privacy

What V4 Lighting sends to your devices, what it asks your password for, what it keeps, and how to take all of it off again.

## Disclaimer

**You use V4 Lighting at your own risk.**

- **Your hardware.** The app sends messages to devices whose makers have not checked, approved or documented them. A wrong message can damage
  a device for good, and some devices wear out from being written to. A maker may refuse warranty for a device that was used this way.
- **What was tried.** Five devices, on one computer ([which](../README.md#supported-hardware)). Every other driver was written from published
  sources and has only met simulated devices. That a device is on the list does not mean that it is safe or that it works.
- **Flashing light.** The app holds flashes of a larger area to three a second. That was measured on what it sends, not on what every light
  shows, and it can't rule out a seizure. If you or somebody near you is sensitive to light, use a still color.
- **Electricity.** The limits for light strips are estimates. They take the place neither of a fuse nor of a supply that is large enough.
- **No warranty, no liability.** The app is given "as is", as sections 15 and 16 of its [license](../LICENSE) say, as far as the law where you
  live allows that.
- **No connection to the makers.** The names of products and makers belong to their owners and only say which devices are meant. None of them
  made, supports or endorses this app: please don't ask them for help with it.

**Before you switch an untried driver on:** close the maker's program, note how the light was set, try one device at a time, and pull its plug
if it does something odd. If a device matters to you and nobody has reported it as working, wait.

## What goes to a device

- The app's own drivers for USB devices check every byte before it goes out and send only what is on their list. Each list comes from a
  published source that is named in the driver.
- Never on a list: new firmware, pairing of receivers, and new meanings for keys and buttons.
- Of a mouse's sensor only the resolution and the polling rate can be set, only by you, and only to values that a published source gives for that model.
- Some keyboards and mice, up to now of Corsair, light up only while a program is in charge of them. Typing, clicks and the wheel go on: a
  device that would stop them is first told to go on doing by itself what each key and button does, and if it refuses, it gets no light. The app never asks a
  keyboard to report what is typed. A few special ones may do nothing in that time: brightness, profiles and pointer speed, and on newer keyboards Fn, media
  keys and the volume wheel. The window names them before you switch the device on. None of this is stored: when the app gives the light back,
  or when you replug the device, all is as before.
- A device that the app does not know gets nothing.
- Lights on graphics cards and memory modules get one still color, or an effect of the card's own, and only on Linux after you switched them on. The color
  stays when the app ends. A card gets back what it showed before when you switch it off; memory can't say what it showed, so it keeps the last color.
- A USB driver that nobody has seen light a real device stays off until you switch the device on. Close its maker's program first.

This lowers the risk but can't rule it out.

### Devices that store what they get

Nothing is meant to stay in a device unless you ask for it, but some store what they get, or nobody knows whether they do.

- A device that may store each color gets one still picture, and the app says so on its card.
- The MSI M99 Pro mouse runs an effect of its own. The app sends a change only after the controls settle, counts the changes and limits them.
  Switched off, the mouse gets back what it showed before, if it let the app read that.
- What you change under **Kept in the device** (resolution, polling rate, sleep and so on) is probably stored for good, also without this app, and that memory
  wears a little each time. So the app asks you first, for each device, sends only finished changes, and at most 40 a day. Nobody has tried this on a
  real mouse yet. Note the old values before you change them.
- **Its light without this app** (up to now the BlackWidow V4 and the Goliathus Extended Chroma) is stored only when you press **Keep in the device**: one message,
  once, and never by moving pictures, by a profile or by a control that you drag. **Try it** stores nothing. Pressing again without a change sends nothing. It counts to the
  same 40 changes a day, and to at most 1000 a year. OpenRazer, a well-known open source driver, stores each effect of these two models the same way, on every
  change. How many changes their memory bears is not published.
- The SP548E strip controller keeps the last steady color, and also the last picture when its connection breaks. Each of these counts as a change. Once
  the day's 40 are used up, the app reaches it again only every 10 minutes.

### Lights on a part that also reports keys

*Decided on 28 December 2026. Until then the app left all of these dark.*

About 100 keyboards, laptops, mice and microphones take their colors on the same part (USB interface) that reports keys, or on one for which
Linux makes no device file. Two things can go wrong there: a program that may **read** such a part sees what you type, and one that may
**send** it anything can change or stop the keys. Other lighting programs open these parts for every program of yours, or take them away from
Linux for a while. This app does neither. On Linux:

- **Your account gets no right to such a part, not even to write.** Only a small program that runs as root opens it (`native/key_light.c`). You
  install it with your password, once a device of yours needs it and you have switched that device on.
- **What crosses the border is colors, never a message.** The app gives the program three numbers for each light. The driver that turns them
  into messages is inside the program, with the same list of allowed messages as every other driver. Nobody can hand it a message.
- **It can't hear keys.** It opens the part for writing only, and Linux then refuses every attempt to read what is typed. It may ask for a
  setting (a feature report), such as the version. Those carry no keys.
- **It only knows its list**: the maker's number, the product, the part, all read from the device itself. Not from its name, and not from the app.
- **It never takes a part from Linux.** Where there is no device file it uses the part only if Linux has no driver on it and it has no way to
  report anything. It first gives up all rights to the other parts of the device.
- **It gives up root** as soon as the device is open, and can open nothing afterwards. Any program of yours can start it, as with the other two
  programs of this kind: such a program can then change these colors, and nothing else.
- **Moving pictures** are possible since the program stays open for as long as the light is on, and gets one picture after the other. The
  shortest pause between two messages and two pictures is kept inside it, so nobody can go faster. When the app ends or crashes, the
  program sees that its line is closed, gives the device its own light back and ends.
- **What stores its colors is not lit this way**, until the count of changes is inside the program too, as it is for the MSI M99 Pro.
  The program and the limits for that mouse stay exactly as they are.

A family is left out if its owners reported harm that these rules don't prevent.

On Windows no such program is needed. Windows splits such a part by what it is for, keeps the keyboard for itself, and lets an ordinary
program send colors to the rest, or a feature report without the right to read. These drivers are for Linux first; Windows follows one by one.

### Power for light strips

A light strip with a supply of its own stays dim until you say, on its page, what feeds it: the app then dims it to what that supply can
give. That helps, but it is an estimate from the colors. A supply with a fuse, or one that switches itself off, is still needed.

## What Linux asks your password for

Only for these, and it says which one before:

| What | What it does, and what it opens |
|---|---|
| Access to the lights | One system rule for the light controls of the devices the app knows (for some Razer mice only their settings, which go the same way; never an interface that types), and of those that follow the open LampArray standard. In some of these the maker's own commands go the same way, so your programs could send them too. Every program on the computer may then also set the color of PlayStation controllers and of the Logitech G13 and G510. It gives no access to what you type. The lights and settings of a Razer mouse share a part with its movement, so with such a mouse other programs of yours can read that too. |
| A keyboard with QMK, VIA or Vial firmware | One rule for the keyboard you switched on, and every keyboard with the same USB number. The app only sets its light, but the same connection sets up the keyboard: **every program you run can then change what its keys do, for good and on every computer**, read and write its macros, which may hold passwords, and with most of these keyboards see which keys are pressed. With some firmware it can also erase all settings, or make the keyboard wait for new firmware. |
| The light of the MSI M99 Pro mouse | A small program that can only read this light and set its color and effect. Every program you run can start it, so it makes at most 6 changes in a minute, 50 in a day and 1000 in a year: the mouse may keep them in a memory that wears out. |
| Lights on a part that also reports keys | A small program that can only set the colors of the devices on its list. It can't read what you type, and it accepts colors and no messages. Every program you run can start it, and could then change these colors. |
| Faster Bluetooth lights (optional) | A small program that asks for shorter pauses in the Bluetooth connection to a light, so that moving patterns run in smaller steps. Linux lets only the administrator do that. Every program you run can start it, but it leaves paired devices alone and works at most 6 times in a minute. Your lights work without it. |
| Lights on a graphics card or on Corsair memory (optional) | A small program that sets the color of such a light, and Linux' module for that bus (`i2c-dev`). The bus itself stays closed to your programs, as other chips on it hold what the computer needs to start. The program takes only the cards and modules on its list, reads a sign of the light first and writes nothing if it differs. Every program you run can start it, so it makes at most 6 changes in a minute, 50 in a day and 1000 in a year: nobody knows whether these lights keep a color in a memory that wears out. **Nobody here has tried it on a real card or module.** |
| Missing system packages | A C compiler, NumPy, Qt or the PulseAudio tools, from your distribution. |

All that runs as root is in one file that you can read first: [setup-root.sh](../v4/system/setup-root.sh).

On Windows the app needs no administrator rights, and it refuses to run as administrator.

## Privacy

- The app has no account, sends no usage data and does not check for updates.
- The only download from the internet is on Linux, after you agree: Qt, which draws the window, or packages of your distribution.
- Searching for network lights stays on your own network. Razer Chroma and SteelSeries GG are talked to on your own computer. A Home
  Assistant is reached at the address you give.
- Music effects follow what the computer plays. They never open a microphone.
- The app reads which keys are pressed only for effects that react to typing or to a key, for keys that bring a profile, and on the pages that test keys and measure a
  device. It never writes them to a file or a log and never sends them anywhere.
- Effects that follow the mouse pointer read one thing: its place on the screen. No clicks, no wheel, and not which window is under it. It is read
  only while such an effect shows, and never kept, logged or sent. A device gets colors, as always.
- The effect **Screen** and others that follow the screen read what is on it, many times a second: as a small picture of at most 240 x 240 dots for each monitor, in which small text can't be
  read. It is read only while such an effect shows, not while the lights are off or the system says that the screen is locked. It stays in the memory of the computer until the next one, and is never
  kept, logged or sent. The lights get their colors, so somebody who sees them sees those.
- **What the Music Leaves** keeps nothing unless you switch *Keep the last songs* on: then eleven levels and colors for each of the last 24 songs, no title, no time, no sound. **The Sealed Letter** keeps
  the name of what it follows, its day and two counts. Both are in `wonders.json`, which only your user can read, and never in an exported profile. A button deletes each of them.
- The lights can remember your days, for **The Desk Dreams** and **Someone Small**, only if you switch it on in **Settings → Apps**. It is off at first. Then the app looks at that small
  picture of the screen for a moment once a minute, also while another effect shows, and keeps 13 colors of it, how many keys were pressed, not which, and whether music played while an
  effect listens to it. Files older than 14 days are deleted. What the small being lived through is a second file. Somebody who can read your files could tell from them when you were at the
  computer. They are readable by your user only, are in no exported file, and **Forget all of it** deletes them. While the screen is locked or nobody is there nothing is written.
- **Someone Small** looks at the same small picture for a moment about every two minutes, for one color.
- Serial numbers and network keys are never logged or exported.
- Other programs can set lights and signals only while you allow it in **Settings → Apps**. It is off at first, open to your own user only, and never
  reachable from the network.
- Counter-Strike 2 and Dota 2 send their numbers only while you allow it in **Settings → Apps**, off at first. The app then listens on this computer
  alone (`127.0.0.1`) and takes only messages that carry its key. It writes one file into a game's folder, after you press the button and have seen
  the path and the text, never over a file that is not its own. Nothing is read from the game.
- A [problem report](FAQ.md#make-a-problem-report) has no serial numbers, no addresses and not your user name. Read it before you send it.

## Where your things are

| | Profiles, history, backups and log | Keys of network lights, and what the lights remember |
|---|---|---|
| Windows | `%LOCALAPPDATA%\V4 Lighting` | the same folder |
| Linux | beside the app if that folder can be written, else `~/.config/v4-lighting` | `~/.config/v4-lighting` |

**Settings → Backup → Open folder** opens it.

A settings file that you import replaces your profiles, but not what you have agreed to for your own hardware: it can't switch on a driver
that you have not switched on.

## Remove it

**Windows, installed:** *Settings → Apps → V4 Lighting → Uninstall*. **Portable:** run `v4lighting-cli.exe --uninstall`, then delete the
folder. **From source:** run `py -3.13 v4lighting.py --uninstall`, then delete the folder of the app.

This closes the app and removes its start at sign-in and its entry in SteelSeries GG. Your profiles stay: delete
`%LOCALAPPDATA%\V4 Lighting` to remove them too.

**Linux, from source:**

```
python3 v4lighting.py --quit
python3 v4lighting.py --uninstall
```

This removes the menu entry, the shortcuts, the system rule, the programs for the mouse and for Bluetooth, and the app's own copy of Qt.
Then delete the folder of the app: your looks are in it, in `looks.json`. Keys of network lights and what the lights remember are in `~/.config/v4-lighting`. Packages of
your system stay. For the Linux package, see [Install on Linux](INSTALL_LINUX.md).

## Report a security problem

See [SECURITY.md](../SECURITY.md).
