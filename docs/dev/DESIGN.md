# The window

How the window (`v4/window`) is meant to work, and why. How the program is put together is in [ARCHITECTURE.md](ARCHITECTURE.md).

The aim: the control that people know from a single keyboard, over everything in the room that has a light.

![All gear, each lit as it is now](../images/screenshot-gear.jpg)

## Pages

| Page | What it answers |
|---|---|
| Gear | What do I have, and what does it show now? One click opens a device |
| Add lights | What is connected but not lit, and why? What can I add from the network, over Bluetooth or on a serial port? |
| A device | Its keys or lights one by one, and what is known about it |
| Key test | Does every key of this keyboard arrive, is one stuck or does it chatter, and does every light work? From the page of a keyboard |
| Desk | Where does everything lie? Seen from above, to scale |
| Room | The same in three dimensions, with furniture, lamps and walls |
| Studio | The profile, effect by effect |
| Profiles | Saved ones and ready-made ones |

The profile, the brightness of all lights and undo are at the top of every page.

Desk and Room have the same four tabs, and Desk one more. **Layout** moves things. **Mesh** sets the net of nodes and chooses some of them. **Regions** draws
parts that get an effect of their own. **Preview** shows nothing but the lights; a click there starts a wave if the profile answers clicks.
On the desk, **Pictures** lays pictures under the lights.

## Words

| Word | Meaning |
|---|---|
| Light | One thing that can have a color of its own: a key, a piece of a strip, or a whole mousepad |
| Layer | One effect, how strong it is, how it mixes with what is below it, and where it shows |
| Profile | A stack of layers with a name. In the code it is called a look |
| Signal | A number with a name that an effect can follow, from the computer or from a program |
| Region | A part of the desk or of the room. Which lights lie in it follows from where they are, so it stays right when they move |
| Mesh, node | A net over the desk or through the room, and its crossings |

## The mesh

![A mesh of 10 cm that the effects follow, and the light of its nodes](../images/screenshot-mesh.jpg)

Its distance is typed, chosen from four usual ones, or follows from the number of nodes across: 10 to 500 mm on the desk, 100 to 2000 mm in the room.

- **Each light** is the finest resolution: every light shows the effect exactly where it is, however wide the mesh is.
- **This mesh** makes the mesh the resolution. Each light shows the color of the node nearest to it, so lights near one node are alike, and
  the window says how many different places are left. The hardware sets the limit: keys are about 19 mm apart, pieces of a strip 50 mm.
- **Simulate** shows the color that every node has now, also where there is no light. The engine works it out together with the lights.
  The window never makes up a color, and says why if there is none.
- An empty node is normal. All numbers of nodes and lights are counted, never estimated.
- The engine takes 4096 points for lights and nodes together. For a finer mesh the window offers the finest one that can be shown. The
  lights follow the chosen one all the same.

## Regions and layers

![A region in the room with an effect of its own](../images/region.jpg)

- The order of the layers is their priority. There is no number beside it that could say something else.
- Effect, strength and mixing belong to the layer, not to the region. So one region can have several, and one effect several regions.
- A device with one light is in a region or not: at least half of its light has to lie there. The window names those that stay out.

## Pictures

- A picture is a layer like any effect: order, strength, mixing, regions and undo are the same. Only its place, size and movement have a tab of their own.
- It lies under the devices, in mm on the desk, and each light shows the mean of the part that it covers. There is no choice of ways to sample: of
  those that were compared, none was clearly better at telling pictures apart, and sharpened ones flicker more as they move.
- The window says what a keyboard can show, large shapes and colors, before the user has chosen a file, not after.
- A new picture layer shows an example, a sunset, so that no layer is ever empty. It says that it is one.
- What the page shows is the reduced picture that the lights get, not the file.

## Signals

- An effect follows one signal, as a bar, as its strength or as its color, and another one can decide whether it shows. Both are at the end of its settings.
- The list holds only what this computer tells now and what programs send now, and the one that is chosen already. Without a reading the effect does not
  show, and the window says so: a bar that stays where it was would be made up.
- A bar goes from the left end of the lights that its effect is on to their right end, across all devices.
- How an effect changes by itself is a list of moments for one value at a time, not a graph to draw in. A new one gets what the value is there anyway, so adding it changes nothing.
- When a profile comes by itself is set on the profile, and the panel says that another one has to be chosen for the rest of the time. The state of the lights says which one came.

## Gear

- The first page is a picture of the setup, not a wall of equal cards: everything that is lit, at its real size and place, as it shines now (Stage.qml). Monitors stand behind the
  desk and are seen from the front, as their strip lights the wall. Only what is used of the desk is in sight, so that a keyboard alone is large.
- Beside it one list, a row for each device, for what is done often: brightness, on or off, with the others or not. It says only what is not as usual. Seven rows fit without
  scrolling. Pointing at a row or at a thing in the picture shows which one belongs to it.
- One raised button, Add lights. What is needed seldom is quiet, below the list.

## The page of a device

- What is done daily is in sight at once: the picture with its live light, brightness, the parts of the profile, the effects and their settings. What is set
  once has a part of its own, in which the picture is larger. For a strip that is "Place and hardware", in two halves: where it lies, and its length, supply and controller.
  For others it is "Device settings": key test, supply, and what the device keeps itself. A device without any of that has no such part.
- "More settings" of an effect holds what few people use: mixing, signals, timing. Once one of them is used it is open, as it must be seen. In the Studio it always is.
- Where a mistake can be seen it is said: at the field, and on the first view as well, with one button that puts it right.
- No text lies on the glow of the lights. Over it words have a dark plate (Plate.qml), so that 4.5 to 1 holds also while everything is white.
- What an effect changes is said where it is picked: a switch above the tiles, "Only this device" or "All 7 devices", while a device shares its profile. Until the user chooses, it follows the
  tile that is pointed at: one made for strips is for this strip, any other for all. "Only this device" is "On its own" and the effect in one step.
- A small picture of an effect shows the device as it lies, also the frame of a strip.
- It is never black for long. It begins at the first moment that shows something, with a made-up beat and made-up keys on the device that one looks at, what was lit glows on while too little
  is, and what stays too dim is brightened. So it is a picture, not a measurement: the lights themselves stay as dark as the effect says, and a profile is never brightened.

## Studio

- The middle is the same picture of the setup as on the first page, as it is lit now. What the chosen effect is not on stands back, and a click on a device puts it there or takes it
  away. The list below the layers says the same in words and works by keyboard.
- At the left what the profile is made of, at the right how the chosen effect is set, below the picture what can be added. Small pictures have the shape of the device that shows them.

## Desk and Room

- The picture has most of the page. At the left what there is, and what can be added; at the right only what belongs to the choice, or to the desk or room itself while nothing is chosen.
- For a chosen device the panel begins with what is used often: test, on or off, its effects, brightness, profile. Then its place, and its size last.
- The list of devices has live small pictures, so that a name and a thing on the desk are found by what they show.
- What can be pulled in the picture has a mark of at least 24 pixels, stays under the pointer where it was taken, and says its length or angle meanwhile. Tab and the arrow keys do the same.
- The line below the picture says what can be done with what is chosen or held. Escape puts back what the mouse holds as if it had never been taken, so there is nothing to redo.

## Profiles

- A small picture shows the whole setup in that profile, with the same drawing as on the first page and never with the light of now. All of them share a time budget for each picture, so many of
  them move slower and don't cost more.
- What adds a profile is above the list, what changes the chosen one is beside it. An answer has a place kept for it under the name, so that nothing moves under the pointer.

## Adding lights

- One raised button, Search now. What was added is shown as it is lit, which is the proof that it works. The kinds that are added by their address are all in sight, and a form opens only for the chosen one.
- Looking at a device sends it nothing. A driver that nobody has tried on a real device starts only with the switch "Try it", which says so first,
  together with what the user has to know about this kind of device, "warn" in its family. "danger" there is for developers and is not shown. "Switch on" and "Try it" on a card only lead to that page.
- After some seconds the window asks if the colors can be seen. "No" switches it off again. "Yes" is kept on this computer only, and does not
  make the driver count as tested.
- What feeds a strip is asked on its page, in "Place and hardware", for the lights whose maker can't know it: volts and amperes of the supply, length, and whether
  the current goes through the small plug. Until then the strip is dim. Its card and the line under the bar say so, and one click on the line leads to the questions. The card leads to the page, which has a button for them.
  The texts say that it "helps", as the app measures nothing.
- Nobody has to know the watts of a strip, and a number that is too small would switch the protection off without a word. So `power.py` works them out: 60 mA in white for each LED at 5 V and for
  each chip at 12 or 24 V, 20 mA for each WS2815 whatever its color, and the most that is sold, 21 W a metre, for an unbroken line of light (from 300 LEDs a metre). What the user enters counts
  only if such strips can take so little. The limits are from [measurements by QuinLED](https://quinled.info/2020/03/12/digital-led-power-usage/) (5 m, full white, with what the supply itself takes): at 5 V 0.09 to 0.29 W
  for each LED; at 12 V WS2815 and alike 0.15 to 0.16 W, for red as much as for white, WS2811 0.19 to 0.25 W, RGBW 0.35 W; an unbroken line with 100 chips 12.3 W a metre, with 70 9.9 W. Sellers print
  [8 to 9.5 W](https://www.superlightingled.com/48w-highefficiency-12v-digital-cob-432chipsm-rgb-led-strip-p-7186.html) to
  [21 W](https://www.superlightingled.com/24v-ws2811-fcob-chip-on-board-rgb-led-strip-addressable-tape-light-10mm-width-p-6485.html) for such a line, so a chip that lights several LEDs takes 0.5 W or more.
  Amperes of more than 1.5 times what the strip takes count as 3 A until the user confirms them. That is asked, never refused.
- A strip is set up before it is lit (`plan.py`, `SetUp.qml`). Each question is one that changes something: the LED chip decides which supply would destroy the strip, and fills in how many
  LEDs one chip lights. What the controller tells is shown with its source, and is never filled in as if the user had said it. A draft of a strip of the network is in the runtime folder
  until "Add it"; the only light before that is a test that the user starts, once it is known what feeds the strip.
- It has three steps, each of which fits the window, and one "Add it" at the last. "Next" goes no farther than the first answer that is missing. What is wrong stands below its field as soon as that is
  left, and the keyboard goes to the first field of a step.
- "I don't know" is an answer (`guess` in the entry of a strip). It never gives more current than the numbers would: `power.careful()` takes 5 V where the volts are not known, 144 LEDs a metre or 21 W,
  each LED as a chip of its own, and the amperes that an unknown supply always had. Where each light is follows from 60 LEDs a metre then, and the page says so.
- A strip from an earlier version that runs below the desk is asked whether it is upright behind, as light on a wall depends on it. Card and page say why, and only a click changes it.
- One that may store each color says on its card that it gets one still picture.
- A device that must not get anything has its reason there and no switch.
- The network is asked only by "Search now", and a serial port is opened only by "Add it" at the end of the setup of its strip. A strip on a board without a serial number of its own stays dark after a restart until its port is chosen again: that is one step, from Gear, and the strip keeps its place and its profile.

## The key test

- Only presses that the system gives this window count, so what is typed in other windows or on a lock screen never does. Which keys and when is
  kept in memory until the page closes, and nowhere else.
- While it listens no key works the window. Holding Esc for 2 seconds or a click on "Stop" gives the keys back, and a short Esc is a test like any other.
- Which of several keyboards a key came from is only known on X11. Elsewhere the page says that the keys of all keyboards count. The desktop may
  keep some keys for itself: the page says so when only a few are missing.
- Its button is only there if it is known which light is which key, so not for every keyboard, and not on Windows, where nobody tried it.
- A color for the lights stands still until another is chosen, so nothing flashes. The service shows it on the tested keyboard only, within the same
  limits as any effect, and ends it by itself 1 second after the window stops asking. A light that wears out with changes has no such test.

## Rules

1. **What is on looks lit.** The window is dark metal, and whatever is switched on glows like a warm lamp. Every other color on the
   screen is the user's own light. The colors are in `qml/T.qml`.
2. **Everything works with the keyboard too**, and every control has a name for a screen reader. The checks find controls by that name only.
3. **No meaning by color alone.** There is always a word, a shape or a number with it.
4. **A drag is one step to undo.** While the mouse holds something only the picture follows; the lights follow when it lets go.
5. **Nothing is made up.** What is not known about a device is called unknown, and what can't be done is absent, not a dead button.
6. **Lengths are real.** They are kept in millimeters and shown in the unit of the user's choice.

## Changing it

- What a page can do is in a Python file, and the page gets it under one letter, for example `G` for the regions of the desk. All of them are in `app.py`.
- Settings are changed only through `Bridge._edit()`. That is what makes them one step to undo.
- `tests/window_check.py` clicks through the real window with simulated devices, down to the bytes these get. Write first what a new part must do, with a
  number worked out by hand, and add it there. The sections with "sizes" in their name look for cut-off texts and covered controls at three sizes.
- It does not show how the window looks on a real graphics card, how a screen reader sounds, or how it runs on Windows.
