# What other lighting apps do, and what this one does

Audited on 24 December 2026. **Yes** means in the app and covered by a test here. **Partly** and **no** say what is
missing. **In progress** means someone is building it on another branch, so it is not a promise.
A cell with "?" means that no reliable source was found, not that the feature is missing. A number points to the source
that was read, below; a claim about another app without one was not checked for this audit.

Sources were read, not remembered. The limits of that:

- Razer's support articles about Chroma Studio ([13713](https://mysupport.razer.com/app/answers/detail/a_id/13713),
  [13870](https://mysupport.razer.com/app/answers/detail/a_id/13870)) could not be opened as text. What is said here about
  effect layers, Ambient Awareness and Audio Meter comes from excerpts in search results, marked (excerpt).
- None of the other apps was run with a real keyboard. OpenRGB's server was run with simulated devices.
- SignalRGB is closed source. Its column repeats what its maker says.

## Lighting

| Feature | OpenRazer | Razer Synapse 4 and Chroma | OpenRGB with plugins | SignalRGB | V4 Lighting |
|---|---|---|---|---|---|
| Built-in effects of the device | yes [1] | yes [2] | yes | ? | In progress: the driver has 12 effects, the window has no page for them |
| Any color on any key | yes, through its API; no editor of its own [1] | yes | yes | yes | Partly: per-key effects yes, painting single keys no |
| Effects over several devices as one picture | no | ? | yes, Visual Map plugin [4] | yes [6] | In progress: devices and places exist, the engine for it is not connected. Until then each device other than a keyboard shows one color |
| Desk layout editor with positions and turning | no | ? | grid, Visual Map plugin [4] | yes, layouts [7] | In progress |
| Several effects at once, per zone or in layers | no | yes, ordered layers (excerpt) | yes, per device or zone [3] | yes, in game effects [8] | **No** |
| Water, ripple and reactive effects | ripple and reactive [1] | ripple, reactive [2] | many | "Calm Water" and others [6] | Partly: rings from keys and clicks. Interference and reflection in progress |
| Follows music | no | Audio Meter (excerpt) | several, and in shaders [3] | yes [6] | Yes, one effect |
| Follows the screen | no | Ambient Awareness (excerpt) | yes, average or as a picture [3] | yes [6] | **No** |
| Effects written by the user | through its API | Chroma SDK [2] | GLSL shaders with an editor [3] | ? | **No** |
| Pictures and GIFs | no | ? | yes, GIF player [4] | ? | No |
| Shows temperatures and load | no | ? | yes, Hardware Sync plugin [4] | yes, monitoring [6] | No |
| Reacts to games | no | yes, games with Chroma [2] | through other programs | yes, partly by reading the screen [8] | No |
| Timetable | no | ? | yes, Scheduler plugin [4] | ? | Partly: dark after some idle minutes |

## Devices

| Feature | OpenRazer | Razer Synapse 4 and Chroma | OpenRGB with plugins | SignalRGB | V4 Lighting |
|---|---|---|---|---|---|
| Razer keyboards, mice, mousepads, headsets, keypads | yes | yes | many | yes | Yes. The BlackWidow V4 and Goliathus directly, and on Linux 111 more that nobody here has tried; others through OpenRazer or, on Windows, Chroma |
| Other brands | no | partners, such as Hue and Nanoleaf [2] | yes | yes, "6000+" [6] | Yes: every device that follows HID LampArray, and the products of other brands in `devices/products/`, with drivers of its own. Nobody has tried most of them on a real device, so they stay dark until the user switches them on |
| Lamps on the network | no | partners [2] | some | ? | In progress |
| Devices come and go while it runs | yes | yes | on request | ? | Yes |
| One broken device does not stop others | ? | "devices are compartmentalized" [5] | ? | ? | Yes, measured with simulated devices |
| Polling rate, brightness, Game Mode | yes [1] | yes | brightness | ? | In progress: brightness and the driver part are there |
| DPI, sensor and wheel settings of mice | yes | yes | no | ? | No. OpenRazer has the calls; the owner's mouse is not a Razer |
| Battery level | yes | yes | no | ? | No. Neither of the owner's devices has one |
| Firmware updates | no | yes | no | no | No, on purpose: a failed update can end a device |
| Profiles stored in the device | no: nothing for it in its driver or service [1] | yes [5] | saves modes | ? | No, see below |
| Light positions told by the device (HID LampArray) | no | ? | ? | ? | Yes, for any maker. Tested with Microsoft's own example of a device, not with a real one. [Windows uses this](https://learn.microsoft.com/en-us/windows-hardware/design/component-guidelines/dynamic-lighting-devices) |

## Everything else

| Feature | OpenRazer | Razer Synapse 4 and Chroma | OpenRGB with plugins | SignalRGB | V4 Lighting |
|---|---|---|---|---|---|
| Profiles, export and import | no, left to other apps | yes [5] | yes | yes | In progress; export and import work |
| Switches with the app in front | no | yes | through a plugin or script | yes [6] | In progress |
| Key remapping and macros | no | yes, also Hypershift and Snap Tap [5] | no | yes, limited in the free version [6] | No, see below |
| Interface for other programs | yes, D-Bus [1] | yes, Chroma SDK [2] | yes, its network protocol and HTTP hooks [4] | ? | Partly: command line and shortcuts |
| Key and light tester | no | ? | no | ? | Yes, on Linux |
| Works on Linux | yes | no: Windows, and a Mac preview [5] | yes | since recently, a beta for Arch and Debian families [9] | Yes |
| Works without a maker's software | yes | is that software | yes | yes | Yes |

## What to build next

Ranked for someone with a BlackWidow V4 and a Goliathus Extended on Linux. Effort is a guess.

1. **Effect layers.** Without them a water effect hides everything else. A base effect with reactions to keys on top
   covers most of it. Possible: it is only a matter of blending frames in the engine. Medium.
2. **Follow the screen.** Every other full app has it, and a mousepad with one large zone is the ideal lamp for it.
   Possible on X11 by reading a small copy of the screen, and on Wayland through the
   [ScreenCast portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.ScreenCast.html),
   which asks the user first. Medium; the cost for the processor must be measured first.
3. **Paint single keys**, saved in a profile: WASD in white, for example. Possible, the frames allow it already. Small.
4. **An interface for other programs.** One local socket that accepts "light these keys for so long" would let scripts
   show a finished build or a new message, and games could be added outside the app. Possible. It must listen on this
   computer only, for this user only, and check every size. Small.
5. **Shader effects.** Thousands exist and OpenRGB shows that they work well on keys. Possible with OpenGL off screen.
   Large, and it needs a graphics driver in the background service. After layers.
6. **Load and temperature of the computer** as a bar on the function keys. Possible, Linux has them as plain files. Small,
   once there are layers.
7. **Timetable.** Off at night, on in the morning. Possible. Small, but the idle timer and a script cover most of it.
8. **Key remapping and macros.** Possible without Razer: [input-remapper](https://github.com/sezanzeb/input-remapper)
   does it for every device, with X11 and Wayland. Doing the same here means reading every key press with raised rights,
   and an error can lock the user out of the keyboard. Advice: point to that program instead of copying it.
9. **Games.** Razer's integrations are Windows programs that look for Razer's service. Reading health bars from the screen
   as SignalRGB does means work for each game and each update. Possible for games that report their state themselves.
   Advice: only after 4, and outside the app.

## Not possible, or not wise, without Razer's software

- **Profiles in the keyboard's own memory.** Razer's web page can switch them [5], so the keyboard has the commands, but
  neither OpenRazer nor OpenRGB documents them for this model. Finding them means recording Synapse on Windows. It also breaks the rule in
  ARCHITECTURE.md that the app never writes to a device's permanent memory, because that wears out.
- **Snap Tap and similar features of the keyboard's firmware.** No published commands found.
- **More than one color on the Goliathus Extended.** The mousepad has one light zone (OpenRazer and OpenRGB: 1x1). No
  software can change that. Effects can only change its color over time.
- **Animations on mice without a frame**, such as the DeathAdder Essential. OpenRazer's driver stores each color
  of their lights in the mouse (`VARSTORE` in `razermouse_driver.c`). The app therefore shows only still colors there.

## Sources

1. OpenRazer's [source](https://github.com/openrazer/openrazer), read at `driver/razerkbd_driver.c`,
   `driver/razermouse_driver.c` and `daemon/openrazer_daemon/hardware/keyboards.py` (class `RazerBlackWidowV4`)
2. [razer.com/chroma](https://www.razer.com/chroma): effects, third-party partners, SDK, games
3. [OpenRGB Effects Plugin](https://openrgb.org/plugin_effects.html)
4. [OpenRGB plugins](https://openrgb.org/plugins.html): Visual Map, Hardware Sync, Scheduler, HTTP Hook, GIF player
5. [razer.com/synapse-4](https://www.razer.com/synapse-4): macros, Hypershift, Snap Tap, on-board profiles, platforms
6. [signalrgb.com](https://signalrgb.com/) and its [Pro features](https://docs.signalrgb.com/guides/account-billing/about-pro-features/)
7. [SignalRGB's list of guides](https://docs.signalrgb.com/llms.txt)
8. [SignalRGB game integrations](https://docs.signalrgb.com/guides/advanced-features/how-to-configure-game-integrations/)
9. [SignalRGB downloads](https://signalrgb.com/download/)
