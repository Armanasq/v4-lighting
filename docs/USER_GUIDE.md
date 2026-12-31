# User guide

What every page of V4 Lighting is for. To install it, see [Windows](INSTALL_WINDOWS.md) or [Linux](INSTALL_LINUX.md).

The pictures show a made-up desk of six devices, lit by the app's own engine.

- [How it works](#how-it-works)
- [First steps](#first-steps)
- [The top bar](#the-top-bar)
- [Gear](#gear)
- [A device](#a-device)
- [Test the keys](#test-the-keys)
- [Add lights](#add-lights)
- [Desk](#desk)
- [Room](#room)
- [Screen saver](#screen-saver)
- [Profiles](#profiles)
- [Studio](#studio)
- [Calibration](#calibration)
- [Settings](#settings)
- [The icon in the notification area](#the-icon-in-the-notification-area)
- [Keyboard shortcuts](#keyboard-shortcuts)

## How it works

The app is two parts. A **background service** lights your devices, and the **window** is where you change things. Closing the window leaves
the lights on. **Quit V4 Lighting**, in Settings or in the menu of the icon, ends both. The window comes back with the size and at the place
you left it.

Every light has a place on your desk, in millimeters. An effect is drawn over that picture, so a wave reaches the keyboard, the mouse and a
strip at the moment its place says, at the same speed everywhere. A **profile** is a set of effects, such as a rainbow or the music that is
playing.

## First steps

1. Open V4 Lighting. **Gear** shows what was found, and which of it is lit.
2. A device that waits says why on its card. A button there does what is needed, where the app can do it.
3. Open **Desk** and drag each device to where it really is.
4. Choose a profile in the top bar.
5. In **Settings → General**, turn on **Light everything when I sign in**.

## The top bar

It stays on every page:

- **Gear**, **Desk**, **Room** and **Screen saver** (**Saver** in a small window), and a lamp that says whether the lights are on.
- The profile that shows now, with the previous and next one beside it, and a button for [all profiles](#profiles).
- Undo and redo, the brightness of all lights, [Settings](#settings), and the switch for all lights.

## Gear

![The Gear page: all devices with their lights, and a list to set each.](images/screenshot-gear.jpg)

The picture shows your setup as it is lit now: the desk from above with everything on it, behind it each monitor that has a strip, and strips elsewhere in the room beside them.
Point at a device to see which one it is, here and in the list. A click opens it. Where a device stands is set on the page [Desk](#desk).

The list has a row for each device. There you can set its brightness, switch it off, and give it a profile of its own with the button at the end of the row; then **With the
others again** brings it back. The pencil beside a name renames the device. What is not as usual is said in the row.

A device that is connected and not lit is further down in the list, with the reason, and what helps: **Switch on**, **Try it**, **Choose its port**, or
what to do in another program. The information button shows what is known about the device; **Copy without serial number** copies it for a
report.

**Add lights** is above the list. Below it are **Cooling**, **Calibration** and **Search again**, which looks for devices once more.

## A device

Click a device in the picture or in the list.

- **Keys and lights**: click or drag to select them (Ctrl adds or removes one, Shift a range, Ctrl+A all), then pick a color.
- **Roles**: what it shows as its **base**, **when you type**, and **when idle** for 1, 5, 15 or 30 minutes.
- **This device**: whether it follows the desk, mirrors it or runs on its own, and its brightness. On its own it can have any profile. It gets a copy, so
  what you change there changes nothing on the other devices.
- **Only this device** or **All 7 devices**, above the effects while others show the same profile: whom the next effect you click is for. An effect made for strips is for this strip
  only, any other for all, until you choose. **Only this device** puts it on its own. One undo takes that back.
- **A strip** is shown large, as it lies: along the desk, or behind a monitor seen from the front. Click or drag on it to choose lights, or go through them with the arrow keys.
  Pull its **Start** and **End**. What you set once is in **Place and hardware**, below its name:
  - **Where it lies**: along the desk, behind a monitor or in segments, see [Where a strip runs](#where-a-strip-runs).
  - **Strip and supply**: its length, the volts and amperes on the label of its supply, and what its controller can do. The app works out what the strip takes, keeps to what the
    supply can give, and says how far white is dimmed. The watts for one metre help if the shop's description has them. A number that can't be right is asked again. If the length can't be right for
    so many lights, the page says so and offers the one that is most likely.
- **Built-in effect**, for lights whose controller has effects: let it run one of them with its speed and brightness, or let it follow the profile.
- **Device settings**, below the name of a device that has any: the key test, its power supply, and the next three.
- **Moving pictures**: for a device where nobody knows whether it stores what it gets. Off, it gets still pictures only.
- **Kept in the device** (on Linux), for many Razer mice and some keyboards: resolution (DPI) and its stages, how often the
  device reports, when it sleeps, when it warns of a low battery, and how the wheel turns. A device shows only what it has. **Allow changes** first: the
  device may store them for good. Type a resolution as `800`, or `800 x 600` for across and along, and press Enter. At most 40 changes a day.
  Switched off or on, the lights change none of it. The battery is on the card of the device too, read every five minutes.
  Some Razer mice have settings and no lights that the app can set. Such a mouse says **Settings only**: switch it on under **Add lights**,
  then **Open** its card. It gets no colors and no place on the desk. Some older ones hold the resolution in coarse steps and show the nearest one.
- **Its light without this app** (on Linux; up to now the Razer BlackWidow V4 and Goliathus Extended Chroma): what the device shows by itself when the app
  is closed or the computer is still starting. The app suggests what comes nearest to your profile. Choose an effect and its colors, press **Try it** to see it
  for a few seconds, which stores nothing, and then **Keep in the device**. That needs **Allow changes** too, and counts to the same 40 changes a day.
  The device holds one such light, and not your whole profile. It can't tell what it holds, so the app shows what it stored last.
- **Effects**, in groups such as *Movement*, *Made for strips*, *Made for keys*, *Nature*, *Scenes*, *From sound*, *From the mouse* and *Your keys start them*. What is made for this
  light comes first. Each has its colors and settings, a
  strength, and under **More settings** a way to blend with what is under it, what it follows and how it changes by itself. **Search** looks through all groups.

**Back to how it was** undoes what you changed on this page, and **Reset to default** returns to the first settings: a profile that came
with the app is again as it came, and one of your own is as it was before its first change.

## Test the keys

On a keyboard's page, in **Device settings**. Press each key once: the picture shows which were seen, which never came, which fired twice within 30 ms (chatter) and
which are stuck. You can light all keys red, green, blue or white to find a dead light. Hold Esc for two seconds to stop.

## Add lights

**Gear → Add lights** shows what is connected but not lit, and who could light it. **Try it** asks you afterwards whether you saw the colors.

- **Network and Bluetooth**: **Search now** looks on your own network and over Bluetooth, and nothing goes to the internet. A light can also
  be added by its address: choose its kind under **Add by its address**. Some want a token, and strips can be driven by DDP, E1.31 or Art-Net. Close any phone app that
  holds a Bluetooth strip. The first strip shows the profile of the desk, as your other devices do. A second one starts with a profile of its own, so that each can be
  set by itself; **With the others again** on its card ends that. A light that you removed there can be put back with **Put it back**, until you leave the page.
- **Serial port** (Linux): strips on an Adalight, AWA, Skydimo or BlinkyTape controller. You say the speed and the number of lights. Only
  choose a port that you know has a light controller on it: a 3D printer is also a serial port.

A lamp is added with one click. A strip is set up first, in three short steps, and is not lit before you press **Add it**, but for some seconds if you start a test. All you enter stays on this
computer: nothing in the controller is changed. What is wrong or missing stands below its field, and **Back** keeps what you entered.

1. **Where it lies**: behind a monitor, under the desk and upright behind, under its edge, around it, elsewhere, or later. **More places** has the ceiling, a wall,
   a door, a shelf and all others with their pictures, and your own. Choose the corner where it
   starts and which way it runs. For a strip that lights a wall, behind a monitor, upright behind the desk or on a wall, you also say how far the wall is from the strip, and its color. Up to
   80 mm the distance changes nothing. Both can be changed later on the page of the strip.
2. **Its length and LEDs**: the length, the LED chip and how many LEDs it has. Behind a monitor the length is worked out from the size of the monitor. What the controller tells stands there with
   its source.
3. **Its power supply**: the volts and amperes on the label of the supply. A strip for 5 V on 12 or 24 V is destroyed, so it is not lit while the
   two do not fit. The app works out the watts from the LEDs, and says how far white is dimmed, and why. Here you can also try two things. **Show the three colors**: some strips take red, green and
   blue in another order, so choose what you see. **Light the last LED**: if an LED before the end lights up, enter more LEDs, and if none does, fewer.

If you don't know the LEDs, the chip, the volts or the amperes, press **I don't know**. The app then counts the most that such a strip takes, so it may be darker than it has to be, and says what it
counts. Enter the numbers later with **Set up**.

**Set up** beside a strip that was added shows all of it again. A strip that you added before the app asked for this has **Set up** on its card and on its page too. If it runs below the desk, both ask
whether a part of it is **upright behind**: the light on the wall needs to know that. One click answers it, and nothing moves before.

Once a strip is set up behind a monitor, the app offers to switch on **Beyond the Screen** for it. Only this strip changes then.

These pages are new, and were tried with simulated devices.

## Desk

![The Desk page: a keyboard, mouse, mat and strips placed on a drawn desk, with the colors of the effect around them.](images/screenshot-desk.jpg)

The desk seen from above. The list at the left shows each device as it is lit now; what you choose there or in the picture has its switch, brightness, place and profile at the right. Drag a device to where it is, turn it with its handle, and pull the ends of a strip. **Simulate** shows the effect
on the whole surface. A click on an empty place starts a wave there.

- **Layout** places the devices.
- **Mesh** shows what the effect does at every point of the desk, also where there is no light. Its points measure the desk, give devices
  places to snap to, and can be chosen to make a region.

  ![The mesh: a grid of points over the desk, each in the color of the effect at its place.](images/screenshot-mesh.jpg)

- **Regions** are rectangles, ellipses or shapes of your own that get effects of their own.
- **Pictures** lays a PNG, JPEG, SVG or GIF under the lights, see below.
- **Preview** shows the result alone.

**Turning.** The round handle above the chosen device turns it around its middle. The angle stands beside it, and also in **Turned**, where you can type one.
With **Snap** on it turns in steps of 15°, and any angle with Alt held. With Snap off it turns by any angle, and in steps of 15° with Shift held. Reach the handle with
Tab and the arrow keys turn by 1°, with Shift by 15°. Esc while dragging puts it back. With several devices chosen they turn around the last one.
A strip that lies along an edge has no handle: pull it away from the edge first.

**Bending a strip.** Choose the strip and pull a numbered corner. The parts beside it say how long they are; the end takes up the rest of the length. **Add a corner** in the side panel
makes a new one. If the strip runs around the desk, pulling a corner takes it off the edge, and a click on a corner lets the strip start there. Esc while dragging puts it back, and
with Snap on, Alt held moves it without snapping.

The side panel holds the **arrangements** (keep one for each way your desk is set up: copy, rename, delete), the size of the desk, the
distances of lights to the walls, the units (cm, mm or inches), snapping, and groups of devices. **With the walls** takes the walls behind the
desk into the picture.

### Where a strip runs

Choose the strip on the Desk page or in **Your strips** on the Room page, or open its own page and choose **Place and hardware**. Under **Where it runs**, **Change** shows all places as pictures. A click lays the strip there:

- **Under the edge of the desk** and **Around the desk**: one piece that goes around the corners by itself. Pull its start and its end. For a strip under the
  edge, **Behind**, **Right**, **Front** and **Left** put that side on the upright edge of the desk top instead. **Under the desk, upright behind** does that for the side behind.
- **Behind a monitor**: around its back, to light the wall. Take a monitor of your room or type a size, then say how far the strip is from the edge of the monitor, in which corner it starts
  and which way it goes. All of this is as **seen from the front**, from where you sit. The length follows from the size. Say how far the wall is and which color it has too: effects that
  bring the screen to the wall can use that.
- **In segments**: straight or bent parts one by one, in the order of the data line, with cable between them. Each has its own side of the desk, direction of the light, length and height. Its lights
  are shared out by length, unless you say how many it has. Drag a corner in the picture, or the number to move all of a segment. The eye lets it blink, to see which one it is.
  By keyboard: Tab goes to the corners, arrow keys move them by 10 mm, with Shift by 100. In the list Up and Down change the order.

- **Room and furniture**: around the ceiling or the room, along a wall, around a door, window, mirror or picture, on shelves, under a bed or behind its head, in a cabinet, on stairs, a line or a
  shape. Then say how large it is, where the strip starts and which way it goes; a click on a corner in the picture does that too. If your room has a door, window, shelf, bed or cabinet, it is
  taken from there, and the strip moves with it. Without a room the app assumes a usual one, until you type yours on the page Room.
- **Your own**: **Save as my own place** keeps how a strip lies under a name, to lay another one the same way. In the pictures you can rename and delete it.

A strip keeps its length and its number of lights wherever you lay it, and the app says if the place needs more or less. Each place remembers what you said about it, for when the strip
comes back there: how far it is from the wall and from the edge of the monitor, where it starts, and so on.

The app says how much strip a place needs. A strip that is shorter ends before the end of the way; what is longer is at its end. **Use** takes the way as the length.
**Change its segments** turns a place into segments that you can move one by one.

Segments stay where they are when the size of the desk changes, and those in the room also when the desk moves.

### Pictures on the lights

**Desk → Pictures** asks for a picture and lays it on the keyboard. **The whole desk** spreads it over all lights. Drag it to move it, a side or corner to
size it, and the round handle to turn it. **Fill** covers the frame and cuts off what is too much, **Whole** shows all of the picture, and **Stretch** pulls it to the
frame. It can lie still, sway, zoom or scroll, and an animated GIF plays on the lights.

A keyboard has only about six rows of lights. A heart, a simple flag or a sunset can be recognized; writing, thin lines and detailed photos can't. A device
with one light shows the mean color of its part.

The app keeps a small copy, so you may move or delete the file. Version 0.1.0 keeps a profile with a picture, but shows nothing for it.

**From a picture** under the colors of any effect gives it the main colors of one. To take a single color, open a color and choose **Take from the window**.

### Keys on the Desk page

| Keys | |
|---|---|
| Arrows | Move by 1 mm, with Shift by 10 mm |
| `[` `]`, `R` | Turn by 1°, turn by 90° |
| Arrows on the round handle | Turn by 1°, with Shift by 15° |
| Arrows on an end or a corner of a strip | Move it by 10 mm, with Shift by 100 mm |
| Delete on a corner of a strip | Remove it |
| Ctrl+A | Select all |
| Enter | Start a wave |
| `+` `-` `0` | Zoom in, out, fit |

## Room

![The Room page: a 3D room with a desk, monitor, shelf and chair, lit by the lights of the desk.](images/screenshot-room.jpg)

The same lights in 3D. Add furniture, windows, doors and lamps from the list, set the size of the room, the wall paint and the floor, and say
which of your lights a lamp is. **Color a wall with your lights** makes a profile that brings that wall as near to a color as your lights can.
**Work light** brightens the picture only, so that you see what is dark. **Points and waves** shows the effect in the room, and a double click
on the desk opens the Desk page.

| Keys | |
|---|---|
| `1` to `4`, `0` | Perspective, top, front and side views, reset |
| Arrows | Move by 1 cm, with Shift by 10 cm |
| PageUp, PageDown | Higher, lower |
| `[` `]`, `R` | Turn by 5°, by 90° |
| Delete, Ctrl+D | Remove, copy |

The handles of a chosen thing change its size and its angle and show the value; with the keyboard, Tab goes to them and the arrow keys move them. Hold Alt to move without snapping.
Drag the empty room to look around; the right button shifts the view. The page needs Qt Quick 3D, and is left out where that is missing.

## Screen saver

One world lies over all your devices at their true places. Something moves in it: over the keys, through the picture on your monitor with every detail, and past its edge as a glow on the wall. Then it drops
behind the desk, runs along the light on the floor and comes back up through the keys. Where nothing can show it, it goes on unseen for as long as the way is.

The large picture shows the chosen one in your place, with your devices. **Try it now** plays it for real, until you press a key, click or move the mouse.

| | |
|---|---|
| **The marble** | Rolls over the keys, runs through a machine on the monitor, is shot out over its edge and comes down on the wall |
| **Fireflies** | Come out of a moonlit wood into your room, now and then fall into step, and one walks over your keys from where your hand lay last |
| **The whale** | Is longer than your monitor. The rest of her glows on the wall, and she comes back under your keys |
| **The night train** | Runs over your keys and through a city whose sky, moon, clock and windows are those of now. Below the desk the underground runs |
| **Snow** | Heaps up on the lower edge of the monitor, slides off, melts on the wall and drips through your keys |
| **The river that runs upward** | Falls up through the monitor. Its mist drifts over the wall, now and then with a rainbow |
| **The lighthouse** | Its beam leaves the picture and goes round: over your wall, below the desk and through your keys |
| **The seed** | Sprouts at the key that you pressed last, spreads its roots over the keys and blossoms on the wall. Each day on which it plays it comes back a little bigger, for 14 days |
| **The lanterns** | Rise from a lake, float out over the edge and stay on your wall, one after the other, until the room is full. You set in how many minutes. The lake and your keys mirror them |
| **Dominoes** | Your last key tips the first one. The fall runs over the keys, through the monitor and over the wall, and the last one is your key again |
| **Your own** | You choose what moves, its way, its colors, its pace and how many there are |

**Surprise me** takes another one each time. For each you can choose the colors, the pace and how much there is.

- **Comes by itself** is off at first. Then it comes after so many minutes without a key or the mouse. It does not come while a program asks the system to stay awake, as films and calls do, while a window fills
  the screen, or while a program uses the microphone. **Also on battery** is off at first, too.
- If your system puts the screen off earlier than that, the page says so.
- Any key, a click or a move of the mouse ends it at once. A mouse that only trembles does not. The key goes nowhere else, so it does not land in what you were writing. **Wake me softly** sends a wave of
  light through the place first.
- **It is not a lock.** Your system's own lock, screen off and sleep stay as they are and come first. **Lights go on when the screen goes off** lets the lights play alone then.
- The lights are told each color as much earlier as they need to show it, so the picture and the wall move together. If your eye says otherwise, set **Lights early or late**.
- With several monitors each is a window into the same world, or only the main one shows it.
- With fewer devices less happens where nothing can show it. A laptop alone is enough.
- The same as profiles, for the lights alone: **Profiles → Ready-made → Screen savers**.
- A weak graphics chip draws the picture coarser on a large monitor, so that it still moves smoothly.

It needs an X11 session or Windows. It has not been tried on [Wayland](FAQ.md#wayland), where the app knows how long nobody used the computer only on GNOME, and never that a window fills the screen.
Your keys are never saved: The seed and Fireflies only know where the last one was, while an effect on your keyboard follows your keys, and forget it when the app ends.

## Profiles

![The Profiles page: profiles with a strip of their colors.](images/screenshot-looks.jpg)

Each small picture shows your whole setup as that profile lights it. **Yours** are the profiles on this computer, **Ready-made** are more to choose from, with a search and groups such as
Calm, Nature, Typing, Music, Pointer and Screen.

For each you can change its effects in the Studio, mark it as a favorite, reorder it, set its tempo (25 to 400 %), copy it, reset or delete
it, and save it to a `.json` file. Above your profiles, **New, with one color** starts from scratch, and **Load from a file** reads such a
file, or a Razer `.ChromaEffects` export. A profile that was copied for a single device comes last,
with the name of that device. The list at the top and its arrows leave it out, unless it is a favorite.

Some ready-made profiles are made for the whole place, and the panel at the right says **Uses all your lights**. They also take a light that is on its own. Nothing of that light is lost: it has its own profile
back as soon as you choose another one.

### Ambient light for what you do

**Ambient**, the second list on the page Profiles, has a light for each occasion. Point at a picture to see it move, and click to put it on. **Back to** and the name of your last profile brings that back.
Each of them uses all your lights, also one that is on its own.

| | What the lights do | Behind the monitor | Round the desk | Keyboard | In the room |
|---|---|---|---|---|---|
| **Cinema** | dim neutral white that never changes, about a tenth of what the lights can give | yes | dark | dark | dark |
| **Movie** | follow the screen softly; a cut comes softly, within about a quarter of a second; dark scenes stay dark | yes | less | dark | less |
| **Game** | follow the screen at once, in stronger colors | yes | yes | yes | yes |
| **Competitive** | follow the screen slowly, dim and pale; W A S D, Space, left Shift and Ctrl are white | yes | dark | those keys | dark |
| **Sport** | follow the screen, wide and even; stay a little lit when it is black | yes | yes | less | less |
| **Office** | white that follows the clock: 5000 K by day, warmer and dimmer in the evening | yes | less | less | yes |
| **Ambient Focus** | your working time is one day, see [Ambient Focus](#ambient-focus) | yes | yes | yes | yes |
| **Coding at Night** | a little warm white, 2200 K | yes | dark | yes | dark |
| **Reading** | all the light there is, warm white, 3000 K | yes | yes | less | yes |
| **Music and Picture** | the colors of the screen, and rings with the bass of what plays | yes | yes | yes | yes |
| **Spatial Music** | every light follows a sound that plays now, and nothing moves by itself | low notes below, high ones above | how full the song is | columns, low notes left | how full the song is |
| **Party** | strong colors, and rings with the bass | yes | yes | yes | yes |
| **Relax** | the colors of a sunset, once round in a minute | yes | less | less | less |
| **Video Call** | bright neutral white from the lights in front of you | yes | dark | less | lamps in front |

- **Ambient light**, at the right of the page Profiles, has the sliders for the one that shows. **Brightness**: at 50 % the lights are as bright as the picture, and at 100 % dark
  parts get up to four times as much light. What is darker in the picture stays darker, and black stays dark. **Speed**: at 100 % nothing is held back. That is the quickest and also the most restless. **How much each place gets**: the light
  behind the monitor, round the desk, of the keyboard and in the room. **Reset** brings back how it was.
- Tell the app where your lights are, on the pages **Desk** and **Room**. Without a strip behind a monitor, the one round the desk takes its part, and without any strip the keyboard does.
- **Make it your own** makes a copy, such as "My Movie", in the same list and opens it in the Studio. The ready-made one stays as it is. There the layers called *Darker* say how much less light a
  place gets: move their *Strength*. The name is changed at the right of the page Profiles.
- **Show it with an app** opens **Settings → Apps**, where you can say that Game shows while a game is in front.
- **Spatial Music** (Music Mirror) shows the sound that plays. Behind the monitor low notes are below and high ones above, left and right as you hear them, and each range keeps its color. The other strips are
  lit as far out as the song is full at this moment, and the keyboard shows columns, low notes on the left. It measures each range against the last eight seconds of the song, so a soft voice moves the light as
  much as a drum, and the notes that a song uses get most of the wall. Drums of a steady beat are foreseen, so that they are on time also on a slow strip. When the music stops, it is dark within half a second.
- **Living Score**, in the two lists below, is the opposite: no exact picture of the sound but a piece of light made from it. Each note is born behind the monitor and flows on, and a chorus brings its own picture back.
- **Music in the Room**, in the list *Music on the whole desk*, is another one: there each sound shines where you hear it. Music in stereo says left and right, so in front and high up is the pitch.
  In the Studio you set how strong **Drums** and **Voices and tunes** are, how far apart **Left and right** are, and how fast the waves run. Songs with nearly the same sound on both sides stay in the middle.
- For music on a strip behind a monitor there are two lists of ready-made profiles. **Music behind the monitor** plays round the screen and runs on over the other strips, and **Music on the whole
  desk** goes on over the keyboard, mouse and all else. Both have the sliders **Brightness** and **Speed**. In the Studio, **What it shows** changes the picture and **Plays on** where it goes.
- For films, set Cinema by eye: the app does not know how bright your screen and your lights are. White on the wall should be much dimmer than white on the screen, about a tenth of it.
- Office knows the time and not when the sun sets where you live.

### Profiles that come by themselves

At the end of the panel beside the profiles you say when the one that shows now comes by itself. Then choose the profile for all other times.

- **Comes by itself while** a signal is above or below a value, for example while the processor is hotter than 85 °C. It counts once that has been so
  for a second, and ends when it has not been so for a second.
- **By the keys** such as Ctrl+Alt+P, two to four of them, or one like F9 that types nothing. **On and off**: one press brings the profile and the next one takes it away.
  **While held**: it is there as long as you hold them. The keys still reach the program in front, so take some that it does not use.
- For an app: **Settings → Apps**.

Keys come first, then the app in front, then a signal. If you choose a profile yourself, that ends what keys brought, and a signal brings its profile
again only after its condition was over. Lights that you switched off stay off, unless you press the keys. A device that wears out with changes stays
with the profile that you chose. A copy of a profile, and one from a file, never comes by itself until you say so.

On Linux the keys need an X11 session. On Wayland give a shortcut of your desktop the command `v4-lighting --select "Name"` instead.

### Profiles of other programs

**Bring in those of other programs**, above your profiles, reads the lighting profiles that they keep on this computer, and keeps the layers you have edited.
`--import-vendors` and `--import-chroma PATH` do the same from the [command line](COMMAND_LINE.md).

| Source | What becomes a profile |
|---|---|
| [SteelSeries Engine](https://github.com/SteelSeries/gamesense-sdk/blob/master/doc/api/json-handlers-full-keyboard-lighting.md) | The saved keyboard and rear-light color stops, timing and assignments |
| SteelSeries Prism | Its global effects, as profiles for the desk and room. Its per-device layouts are for other models |
| [Razer Chroma](https://dl.razerzone.com/master-guides/RazerSynapse3/CHROMASTUDIO-en.pdf#page=6) | Supported layers of exported Chroma Studio files, with their gradient stops and matching keys. Nearby phases are grouped when a wave has more layers than the app allows |
| [MSI Mystic Light](https://us.msi.com/support/technical_details/DT_SW_Mystic_Light) | The built-in modes of the M99 Pro mouse |

The shape of a vendor's wave is approximated, and its color stops are resampled.

**MSI Aurora - all devices** is there on the MSI Titan, and where SteelSeries GG has an Aurora profile. It uses the radial colors of the
laptop keyboard on a BlackWidow and the chassis colors on the mousepad, mouse and desk strip. It goes before the own profile of each device and
the rules for apps, until you choose another. The M99 Pro uses its built-in wave with the nearest colors.

To bring in the settings of an earlier V4 Lighting, pass the folder with its `profiles.json` to `--import-legacy`.

## Studio

Reached by **Change its effects**. A profile is a stack of layers, the top one first. Reorder them (also with Shift+Up and Shift+Down), copy,
hide or remove them, and say for each which devices it is for (click them in the picture of your setup, or use the list below the layers), what kind it is (by itself, from sound, from your typing, from the mouse) and when it shows:
always, when idle for 1 to 30 minutes, or when you type.

### Effects for strips

The group **Made for strips** has two kinds of effects. Where your strips are and how they run is what you set on the Desk or Room page, so do that first.

**A line in the room.** *Moving Line*, *Turning Line* and *Rising Level* go by where each light really is, also how high. All that the line touches lights up at the same moment, on every
device. **Moves** says where it goes: left to right, bottom to top, back to front, or **Turned**, with an angle over the desk and one upward. **Way** lets it go there and back, or adds
a second line. Lights that all lie flat have no bottom and top, so there a line that climbs goes from the front to the back.

**Along the strip.** The others run along each strip by its length in millimeters, so it does not matter how close its lights are or where its corners are. A strip that comes back to its start
is a ring: the light goes around it without a gap, clockwise, from the middle of the near or lower side. On a keyboard they run along the rows, one after the other. In the mesh they do not show, as a point
in the air is on no strip.

**Built by Typing** moves a block of light one notch with every key you press. *Keys until it is full* sets how many it takes. A full strip glows up, and the next one begins. It only counts them,
and what you type is kept nowhere.

The **Timer** is a full ring that empties in 1 to 120 minutes, then breathes for half a minute. It starts when you choose it, and anew when the lighting service restarts. It makes no sound.

Some strip controllers can show only about 13 pieces of different color at a time. These effects are drawn for that. With many lights at once the tails get shorter or go away. A strip that is longer than once around lies
double at its end, and both layers show the same.

### Scenes and games

**Scenes** are small worlds that go on by themselves: a car trip, a city, a jungle and a street. *Seen from* changes the point of view, and the time of day, the weather, the
speed and how much goes on can be set or left to change. Every start is another one. The **games** play themselves, by their real rules, and a strip or mousepad beside
the keyboard keeps the score or cheers.

### Music

Some effects show how loud each range of notes is. The **pictures of music** hear more: the drums, the beat, the notes, the two sides and how a song builds up. Each of
them moves something else, and all rest calmly in silence. Only what the computer plays is heard, never a microphone, and nothing is stored.

### Simulated effects

Some effects are simulated: the computer works out how water, a glowing chemical reaction or marbles would move, and only their colors and glow are drawn.
In **Swell**, *Openings in the wall* sets how many ways in the waves have (0: no wall), and *Slower under devices* makes them bend at your keyboards. In
**Chemical Waves**, *Amount* 0 leaves only the rings from your typing. In **Marbles**, *Weight* lets them roll to the front of the desk.

**Lightning Generator** grows each bolt anew on the way that the electric field gives it. Choose the kind (or a mix), the time between bolts, the branches and
the thickness, and whether bolts come by themselves, where you press, or both. How bright the branches are and how fast a bolt comes down are
drawn, much slower than in nature.

### Effects that follow the mouse

**Cursor** is a light that moves as the pointer moves on the screen. All your screens together are the whole desk, or with **Each device** the whole of
every keyboard. Set its size in millimeters, its colors, how soft its edge is, how long a trail it leaves, and how bright it stays while the mouse rests. Its
background is black, or what lies under it.

Three more effects follow the pointer. **Embers** fly off it, farther from a fast hand. **Frost** melts where the pointer was and slowly grows back; as a layer over
another effect it uncovers that. **Paint** leaves a line whose color changes along the way and fades within half a minute.

Keyboards and strips show them best. A mousepad of one light only says that the pointer is there, and lights that can't take moving pictures don't follow it. A
keyboard can take about 30 pictures a second, so the light is a little behind the pointer. Only the place of the pointer is read, and only while such an effect
shows: see [Privacy](SAFETY.md#privacy).

### Wonders

In these the whole place plays one piece: the wall behind the desk, the light around the monitor, the floor and the keys. They look best with a strip on the rear edge of the desk and one
behind the monitor, in a dark room. They run with a keyboard alone too. First tell the app on the Desk page where your strips are.

Some are dark or stand still at first, because they wait for something. When you choose one on the page **Profiles**, the right side says what: to play music, to stop typing for a moment, or to begin.

**Sea on the Wall.** The sea rises behind the desk until your monitor stands in it. A great wave runs along the desk, the keys lie in the shallows, and the floor is the deep.

- Each press throws up a wave at its key. It runs under the monitor and comes back from the end of the desk. Fast typing makes a storm, with breakers over the keys. When you stop, the sea calms down in two minutes and becomes a mirror.
- Lock the computer and the sea runs off the desk and is gone. Unlock it and it rises again. On Linux this needs a desktop that tells the system about the lock, as GNOME and KDE do.
- *Sky*: as outside by the clock of the computer, or sunrise, day, sunset or moonlight. By moonlight the water glows where you touch it. *Height of the swell* and *Press strength* say how rough it is.
- The colors are, in this order, the deep water, the shallow water, the foam and the glow at night.

**Drums in the Wall.** The kick swells out over a third of the wall. The snare answers on the other side and jumps up to the monitor. The hats are sparks over the keys and the monitor,
and a held bass note lies on the floor. Every eight bars kick and snare change sides, and between the beats the wall is dark. A strip shows a color about a tenth of a second late, so
the app learns the pattern of the drums and sends the light before the drum falls. That works for music with a steady beat whose drums come back bar after bar, such as much of house, techno and pop,
from about the third bar on. It does not work for music that speeds up and slows down, for free playing and for speech: then the drums only glow softly, after they were heard.
Use loudspeakers; Bluetooth headphones are late themselves. *Background* is the color between the beats.
The colors are, in this order, the kick, the snare, the hats and the bass.

**The Color Nobody Sent.** A piece of one minute that your eyes play. Press **Begin the minute**, on the page **Profiles** or in the settings of the effect: a dark page opens on your largest screen. Look at the dot and at nothing
else. The page tells you afterwards what was really sent. The light changes slowly and does not flash, and Escape ends it at any time.

- If you saw nothing, change *Brightness of the gray* a little. It works only if the gray is as bright as the violet, and that differs between strips.
- Not everybody sees it, and people who see colors differently may see something else.

**What the Music Leaves** takes the light away while a song plays. The longer it plays, the darker the room. When the song ends or you press pause, all is dark for a breath. Then the song comes back
as its own negative: from left to right as it went, brightest where it was loudest, in the colors of the notes that were missing. It sinks into its loudest moment and goes out.
- The same song looks nearly the same each time. Quiet or loud makes no difference.
- It shows songs of at least 40 seconds, about a second and a half after the last sound. Songs without a gap between them, or a stream without an end, are shown when you press pause.
- Speech does not count as music. A film with much music in it may still show one.
- *Duration*: how long the picture stays. *Brightness at rest*: the low light before the music takes it.
- *Keep the last songs* is off at first. When it is on, the last 24 are kept as rows of eleven colors on this computer, without title or time. Press one to see it again. **Forget them all** deletes them.

**Somewhere Else** is a place: a glacier, a deep forest, a desert at night, the ocean floor or a city from the air. It moves only while you type or use the mouse, so slowly that you should not notice, and
stands quite still 1.5 seconds after your hands rest. After about 15 minutes of work you are in the next place.
- Looking up often within a minute and a half makes it careful: it then stands for four minutes, and has a small surprise ready in the next place.
- The app has no camera and can't know where you look. It only takes your hands as a sign. Somebody who watches the wall while you type could see it move. A desktop that does
  not tell apps when nobody uses the computer, as some with Wayland, gives no such sign: there it always stands.
- *Set out from*: where the journey begins, at first in another place each day. *Speed*: 1 is as planned.

**The Sealed Letter** is a riddle and a game. A blue light on the wall follows one thing that your hands do. Which of six it is was drawn by chance and sealed, and nobody tells you. Now and then an
amber light calls: bring the blue one there, by whatever you do, and hold it for two seconds.
- The letter opens after 14 days, or on the day that you set. You guess first, then it says what it was, and how often the light came to the amber place and how often to a hidden one, so that you see
  whether it was skill or luck. **Tell me now** opens it at once.
- *How can I be sure that it was not changed?* shows a short code. Write it down: the open letter shows what the code was made from.
- What it can follow: how fast or how evenly you type, how long your hands have rested or been busy, how fast or how curved the pointer moves. All of this can be seen by anybody in the room anyway.
  Which key you press is never part of it.
- This is a game. Studies found that people learn to steer such a light without being told how, but nobody has tested this one, and it gives you no new sense.

**Someone Small** is a being of light that lives at your desk. Hammer on the keys and it hides under the desk. When it is quiet it comes out, leaps through the dark to the monitor and
sits down near your hands. It follows the pointer behind the monitor, drinks a color from your screen and wears it for a while, and sleeps when you leave. It needs nothing from you.

- *How it is with you*: as it grows, or always shy, curious or at home. *A second one*: when it comes by itself, never, or from the start.
- It looks at your screen for a moment about every two minutes, for one color, where the screen can be read (X11 or Windows).

**The Desk Dreams** shows your screen on the lights by day. In the evening, when nobody has used the computer for 10 minutes and it is dark outside, the lights dream for 8 minutes: the
colors of your day come back, backward, and run into the dark monitor; at the end the sun of tomorrow rises. Then the lights stay dark until you come back. A key wakes them softly.

- It dreams only while the computer is on. A locked screen or a screen that is off is fine; a computer that sleeps does not dream. While a film plays on the screen it waits.
  Some Linux desktops do not tell apps when nobody uses the computer; there it cannot dream.
- You can put the effect **Dream** above the effects of any profile of yours. By day it shows nothing.
- When the sun rises is worked out from the time zone of your computer, so it can be some minutes wrong; on Windows an hour.

At first the lights remember nothing for these two: the small being is new each time, and the dream is of a made-up day. *Remember my days*, beside The Desk Dreams on the page **Profiles**, changes that. It is the same switch as **Settings**, **Apps**, *Let the lights remember your days*. Then once a
minute 13 colors of your screen are kept, with how many keys you pressed and whether music played while an effect listens to it, for 14 days and less than 1 MB, and what the small being
lived through. No text, no picture and no name is kept, and nothing leaves this computer. **Forget all of it** deletes everything.

### Lights that go on where the screen ends

**Screen** lets your lights show what is at the edge of your screen. A strip behind the monitor lights the wall in the colors of the picture next to it, and lights farther away
glow in the colors of the nearest part. To begin, take the ready-made profile **Beyond the Screen**. It uses all your lights.

- Place your lights on the **Desk** page, and say there that a strip is behind a monitor. Without that the app takes the monitors to be side by side at the back of the desk.
- To try it, open a picture that is red on the left and blue on the right: seen from the front, the wall must be red on the left too, and the colors must meet at the middle.
- *Which screen*: with several monitors each light follows the one that it stands at, or all follow the one that you choose.
- *Depth of the edge*: how far into the picture the lights look. *Calm*: small changes come softer; a cut still comes at once. *Time for a sudden change*: more than 0 makes a cut softer too, up to 1.2 s; a small number does very little. *Strength of the colors*: 0 is gray, 2 is stronger than on the screen.
- *Light when the screen is black*: 0 keeps the lights dark, more gives a soft white glow.
- The nearer the strip is to the wall, the clearer the picture goes on. That is about where it really is: the distance that you type only makes the light a little softer, and only above 80 mm.
  The color of the wall matters more, as the lights make up for it as far as they can. Both can be set for a strip behind a monitor, upright behind the desk or on a wall.
- Black bars of a film are left out after a second.

It needs an X11 session or Windows. [Wayland](FAQ.md#wayland) shows no app the screen: the lights stay dark, and the window says why. Your screen is read only while such an effect shows, and never saved or sent: see
[Privacy](SAFETY.md#privacy). Some protected films are black for other apps, and so for the lights.

### Ambient Focus

The ready-made profile **Ambient Focus** makes one stage of the strip behind the monitor, the strip around the desk and the keyboard: your working time is one day.

- *The beginning*: the whole day flies by in ten seconds, from sunrise to the moon, so that you see what is coming. Then the light of the first morning rolls over the desk from the left, and your time runs.
- *The day*: the sun goes from the left end of the desk over the monitor to the right end. The keys are the sea, on which its light glitters, and the floor is the deep. You do not see it move.
- *The end*: just before the sun is gone it turns green, as people see it over a real sea now and then. Then the moon comes up over the monitor and stars lie on the keys: your time is over. Nothing
  flashes and there is no sound. The night stays until you begin again.
- *How much is left* stands at the right of the page **Profiles** and on the page of each device: "Focus, 42 min left". There you can **Pause**, **Start again** and choose how long it takes, from 5 minutes to
  2 hours. In the **Studio** the setting *Time* of the effect **One Day** goes on to 4 hours.
- The time goes on while an app in front shows another profile or the lights are off. It begins anew when you choose another profile and then this one again, and when the computer or the app starts anew.
- *A film or a game* that fills the screen takes over: the wall and the room get the light of the picture, at half strength. To change that, choose the effect **Screen** and set its *Strength*. The
  day goes on unseen, and is back when you leave the full screen. A film in a window changes nothing.
- *Your keys* send a soft wave over the desk and up the wall. Switch off the effect **Water** if you want no wave.

It needs the places of your lights, see [Desk](#desk). On Wayland no app sees whether a window fills the screen, so the day stays there; take **Beyond the Screen** for films.

### Effects that follow the computer

At the end of an effect's settings, **Follows** ties it to a number that changes, a signal:

- **As a bar** lights only part of its lights, from the left end toward the right one, over all devices that the effect is on. So a layer on the F keys
  alone is a small meter, and one on everything goes over the whole desk.
- **Strength** makes it stronger as the number grows.
- **Color** gives it one color between the first of its colors and the last, for example from green to red.

- **A value** ties one number or color of the effect to it, such as its speed or its first color, with what it is at the first number and at the second.

The two fields below say at which number it is empty and at which it is full. **Shows only while** hides an effect until a signal is above or below a
value: a red layer over everything while the processor is hotter than 90 °C, for example.

| Signal | Linux | Windows |
|---|---|---|
| Processor load, memory use, network rate, battery level | yes | yes |
| Time of day, in steps of five minutes | yes | yes |
| Processor temperature | yes | no: Windows has no documented way to ask for it |
| A window fills the screen: 1, else 0 | on X11 | yes |
| Graphics load | cards with the `amdgpu` driver | yes |
| Graphics temperature | cards whose driver tells Linux, such as `amdgpu`; not NVIDIA's own driver | no |
| Each temperature, fan and pump on the [Cooling](#cooling) page | yes | no |

The list holds only what your computer tells. Nothing is read unless an effect that shows, or a profile that comes by itself, needs it. The numbers are read twice a second, and each change
fades in over 0.4 seconds. During such a fade other effects come a little late too. So while you type, signals change only every 2 seconds. A
device that wears out with changes shows one steady color and follows nothing.

The Windows part was written from Microsoft's documentation and has not been tried on a real computer yet.

Your own programs can send signals too, see [Command line](COMMAND_LINE.md#signals-and-colors-from-your-own-programs).

### Effects that change by themselves

**Changes by itself**, at the very end of an effect's settings (on the page of a device under **More settings**), says when:

| | |
|---|---|
| **Over and over** | As long as it shows. With **Shows only while** above it runs while that holds, and you choose whether it then finishes its round or ends at once |
| **Once** | When it begins to show |
| **When a key is pressed** | One key, or any. The next press can start it over, play one more on top (4 at most), change nothing, or switch it off |
| **When a program says so** | A program on this computer sends the name, see [Command line](COMMAND_LINE.md#signals-and-colors-from-your-own-programs) |

It has a **Beginning**, a part that **repeats** and an **End**, each as long as you say, also 0. Under **What changes** choose the strength, a color or another value
of the effect. The buttons with seconds are its moments: at each one the value is what you give it, and between two it goes from one to the other, in
a straight line, softly, or at once. The plus adds one in the longest gap.

The small pictures in the window show such an effect standing still. Every small picture of an effect begins at a moment that shows something, moves to a made-up beat and made-up
keys, and is brighter than the lights where the effect is very dim. Your lights do none of that. The protection against flashing holds here too.

## Cooling

**Cooling** on the Gear page lists every temperature and every speed of a fan or pump that Linux tells, by device, and reads them once a second while
the page is open. What is known, such as the processor or an SSD, is
named in words, with the name of the driver beside it. A sensor that is gone, that says it is at fault or that gives a number that can't be true shows
**no reading**. Speeds are only read, never set. An effect can follow each of these values, under **Follows**. `python3 v4lighting.py --sensors`
prints them. Coolers that Linux has no driver for are not listed. On Windows this isn't available yet.

### Effects that follow a game

Counter-Strike 2 and Dota 2 can send their own numbers, through Valve's Game State Integration. Nothing is read from the game, and nothing in it
is changed: the game only needs a small file in its folder that says where to send.

1. Switch on **Settings → Apps → Effects can follow Counter-Strike 2 and Dota 2**.
2. For each game you play, look at the path and the text that the app shows, then press **Write the file**. If the game is not found, save the text
   yourself in the game's folder, under the name that the app gives.
3. Start the game again, and pick one of these under **Follows**:

| Game | Signals |
|---|---|
| Counter-Strike 2 | health, armor, share of the ammunition left in the weapon you hold, bomb planted (0 or 1), round (1 buy time, 2 live, 3 over), flash |
| Dota 2 | health and mana in percent, hero alive (0 or 1) |

A red layer over everything that **shows only while** the bomb planted signal is above 0.5 turns the desk red while the bomb is planted. A signal is
there only while the game sends it. While you are dead and watch another player, his health is not shown as yours. The game talks to this computer only, and
each of its messages has to carry the key that is in the file. **Remove the file** takes it away again, as does removing the app with
`--uninstall`. No real game has been tried with this yet.

## Calibration

**Gear → Calibration** makes the lights of different devices agree. It measures how late each one shows a picture (by a tap test, by eye, or
with a slider), takes the numbers of its light where you know them, and can link a strip to the desk. Each measurement says whether it is still
good. **The other lights keep to it** makes one device the measure for the others.

## Settings

![The Settings page: sections at the left, the General section open.](images/screenshot-settings.jpg)

| Section | What is in it |
|---|---|
| **General** | Start at sign-in, the icon in the notification area, the units of the desk and room, and Quit |
| **Lights** | When the lights go off (nobody at the computer, a device or the computer on battery), how a change of profile spreads over the desk, and on Windows who controls Razer devices (V4 Lighting or Synapse), the Goliathus through Chroma Link, and SteelSeries GG for the laptop during Aurora |
| **Apps** | A profile for an app: it shows while that app is in front. And whether other programs on this computer may use the lights, and whether Counter-Strike 2 and Dota 2 send their numbers, both off at first. And whether the lights may remember your days, off at first too |
| **Shortcuts** | The keys that work in every app, which can be switched off on Windows, and those of this window |
| **Backup** | Export and import all profiles and settings in one file, restore one of the backups the app makes, restore the default settings, and open the data folder |
| **About** | Version, license and third-party notices, a problem report to copy, and links to the project |

Importing, restoring a backup and restoring defaults ask first, make a backup, and can be undone. Keys of network lights are not in an
exported file.

## The icon in the notification area

While the service runs, it shows an icon, also with no window open. A click opens the window. Its menu opens the window, chooses a profile
(favorites first), turns the lights off and on, starts the [screen saver](#screen-saver), and quits. It shows no messages. Switch it off in **Settings → General**.

On Linux it needs a desktop that shows such icons: KDE does, and GNOME with the AppIndicator extension, which Ubuntu has switched on. The
icon has not been tried on a real Linux desktop yet.

## Keyboard shortcuts

In every app (on Windows, or on GNOME after `--install`):

| Keys | |
|---|---|
| Ctrl+Alt+Shift+1 to 7 | Synced Rainbow, Per-Key Aurora, Ember, Ice Blue, Traveling Wave, Water Drop, Music Spectrum |
| Ctrl+Alt+Shift+8 | MSI Aurora, where it is there (Windows) |
| Ctrl+Menu | The next profile |
| Ctrl+Alt+Shift+9 | The [screen saver](#screen-saver) |
| Ctrl+Alt+Shift+0 | Lights off |

In the window: Ctrl+Z and Ctrl+Y (or your system's keys) undo and redo, Ctrl+Up and Ctrl+Down change the brightness, Ctrl+comma opens the
Settings, and Esc goes back. A list of effects or profiles is one stop for Tab: the arrow keys go from one to the next, and in the list of
effects a letter goes to the next name that begins with it.

On Linux, music, key and mouse effects and profiles for apps have limits under Wayland; see the [FAQ](FAQ.md#wayland).
