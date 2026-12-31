# Architecture

V4 Lighting is two processes. The **window** edits settings and shows live frames. The **service** owns the
devices and draws every frame, so the lights go on when the window is closed. They share a settings file, the
newest frame in memory, and small request files. How the window is meant to work, and why, is in [DESIGN.md](DESIGN.md).

```
v4lighting.py        launcher and command line
v4/
  core/              settings, colors, key and desk geometry, messages between processes. signals.py: numbers that effects follow. timelines.py: effects that change by themselves or when something happens. switching.py: profiles that come by themselves
                     keepsakes.py: the one private file of what the wonders remember
                     pictures.py: a picture on the desk, its file and what each light sees of it
                     kept.py: what two patterns remember of the days, off until chosen. sun.py: when and where the sun rises, without the network
    savers/          the screen savers: one world in mm over keys, picture, wall and floor, a function of its seed and the time, so that the service and the picture need send each other nothing.
                     stage.py: where everything is, and what a light sees. One module for each. __init__.py says how to add one
  engine/            settings + time + keys + sound -> colors for every light. inputs.py: keys and what the computer plays.
                     made.py: patterns that Python works out for the whole place: sea.py, drummer.py, unsent.py,
                     silence.py, elsewhere.py, sealed.py, being.py: the small being of light, dream.py: the desk dreams of the day.
                     day.py: the day of Ambient Focus and its clock, which the player has, so that it goes on while another profile covers it
                     music.py: the drums, beat, notes and sides in it, found by native/music.c
                     samples.py: the ready-made profiles. kinds.py: those for ambient light, see KINDS.md. Their sliders are in core/dials.py. spatial.py: see SPATIAL_MUSIC.md
  devices/           base.py: the interface of every light. detect.py: finds hardware, sends nothing
                     products/: the list of lights and their drivers. catalog.py: names whatever is plugged in with it
                     untried.py: which of them stay dark until the user asks, or
                     while another program runs that can light it (products/programs.json).
                     wear.py: counts the changes of lights that wear out with each one, 40 in a day that really passed, whatever the clock says
                     power.py: how bright a strip may be on the supply that its user described
                     hub.py: runs all lights at once. shapes.py: where lights are if no source says it
    backends/        USB lights and other programs: one module per family. lamparray.py: every maker that follows the
                     HID LampArray standard. serial.py: strips that the user has named on a serial port. kernel.py: lights that Linux drives itself
    network/         lights on the local network and over Bluetooth: one module per family
  service/           the background process. loop.py: what it does all the time, see Resting. sleep.py: the lights are given back before the computer sleeps
                     programs.py: the interface for other programs. diary.py: a row of 13 colors a minute, if the user chose that
                     saving.py: when a screen saver comes, and that the lights show it. system/awake.py says what speaks against it
  window/            app.py: opens the window. bridge.py: the only part that knows the data, `D` in QML
                     saver.py: the picture of a screen saver, a process of its own. showing.py: what its shader is told. savers.py: the page Screen saver, `X` in QML
                     testing.py: the key test, from the presses that this window gets
                     laying.py: the pictures on the desk, `W` in QML. decoding.py: reads a file that the user chose, in a process of its own
                     strips.py: where the chosen strip runs, `Y` in QML. placing.py: the ready-made places as cards and fields, also for a strip that is not there yet:
                     PlaceCards.qml, PlaceForm.qml and StripFront.qml show them
                     inside.py: what a mouse keeps itself, `I` in QML
                     wonders.py: the kept songs and the sealed letter, `Q` in QML; and what each wonder waits for, which Profiles says.
                     session.py: the minutes left of Ambient Focus, `U` in QML
                     keycaps.py: devices as pictures, from their list of lights. light.py: glow and previews. kinds.py: a small made-up desk for the list of ambient light
                     bodies.py: the outline, surface and shadow of each kind of device. models.py: the furniture of the room in detail
    qml/             what is seen, one file per part. T.qml: colors. textures and shaders draw the devices
    shaders/         after a change:  qsb --glsl "300 es,150" --hlsl 50 --msl 12 -o x.frag.qsb x.frag
  system/            installing what is missing, menu entry, shortcuts, login startup, the app in front.
                     former.py: takes away what earlier versions installed for OpenRGB. battery.py: whether a laptop runs on its battery.
                     sensors.py: load, temperatures and the like, read twice a second while an effect that shows follows them, and every
                     temperature, fan and pump of hwmon, also for the page Cooling
                     pointer.py: where the mouse pointer is, and nothing else, read before each picture while an effect that shows follows it
                     screen.py: a small picture of each monitor, only while an effect that shows needs it. One for all: how to use it is said there
  tools/             what looks at the whole program: the self-test of a copy and the report for a problem
  native/            C: device drivers and the rendering engine: engine.c, with pointer.h for what follows the mouse
  assets/
tests/
  smoke_test.py      the drivers, the service, setup and the command line against simulated devices, down to the bytes. No window
  window_check.py    the window, clicked, down to the bytes that simulated devices get
  surface_check.py   the pictures of the devices: the quick way draws the same as the plain one, and damaged files in the cache are drawn anew
  tester_check.py    the key test and the presses made on screen, with real key events on a screen of its own
  razer_settings_check.py  resolution, polling rate, sleep and so on, byte for byte as OpenRazer's own code builds them
  desk_check.py      where devices stand on the desk, and what is kept of a damaged file
  laying_check.py    strips on several sides of the desk, behind a monitor and in segments: where each light is and shines, worked out by hand
  laying_places_check.py  the ready-made places in the room, and those of the user: where each light is, worked out by hand
  laying_window_check.py  the pages for these, with real clicks, drags and keys
  overview_check.py  Gear, Studio, Desk, Room, Add lights and Profiles, measured as the page of one device: contrast on white light, overlaps, clicks with a real mouse, nothing lost
  device_page_check.py  the page of one device, read back from its picture: contrast on white light, overlaps, clicks for what is done most, nothing lost
  random_edit_check.py    a user who does anything in any order on the pages Desk and Room, drawn from a seed: what must hold after every action, and what once went wrong
  looks_check.py     looks: conversion, layers, undo, several processes at once, being killed while saving
  outputs_check.py   the hub and its backends against simulated devices and servers
  random_use_check.py  a user who does anything in any order, everywhere but on Desk and Room: rules that always hold, and the shortest lists of actions that once broke one
  cooling_check.py   temperatures and speeds of fans and pumps, from folders like those of hwmon to the page and the lights
  wear_check.py      the count of changes a day, with a clock that jumps and with two programs that count at once
  two_programs_check.py  another program that lights a device too: one that nobody has tried waits, a tried one stays lit and warns
  signals_check.py   effects that follow the computer and other programs, from /proc down to the bytes, and programs that misbehave
  timeline_check.py  timelines, conditions, events and profiles that switch on by themselves, with colors at moments worked out by hand, down to the bytes
  pointer_check.py   effects that follow the mouse, from a screen of their own to the bytes, their delay, and that nothing is read without need
  being_check.py     the small being: leaps and ways by hand, what it notices, who it belongs to, and that it remembers only what it may
  dream_check.py     what is kept of a day and what the lights make of it at night: files, times, the sun, brightness and waking
  screen_check.py    light from the screen: from the pixels to a light, with colors worked out by hand, delay and cost. SCREEN.md says what was compared
  saver_check.py     the screen savers: that a thing is at the key, the pixel and the piece of wall where it must be when it is seen there, when they come and what ends them, load, flashes, and the page
  focus_check.py     the profile Ambient Focus: its beginning, its clock, how much light it gives, where its sun is, how slowly it changes, the wave of a key by true distances, and that a film that fills the screen covers it
  kinds_check.py     the kinds of ambient light: how fast, how strong, how colorful, in which places, and how far one is from the next. KINDS.md says why
  kinds_window_check.py  their list on the page Profiles, from the first press to one of the user's own
  echo_check.py      What the Music Leaves, Somewhere Else and The Sealed Letter: what they do and what they leave alone, with answers worked out by hand
  echo_window_check.py  their settings in the window: the kept songs and the letter
  power_check.py     no strip gets more than its supply can give, with numbers worked out by hand
  service_check.py   the running service: lights that come, go, hang or are two alike; start, stop and being killed
  sleep_check.py     sleep, shutdown and battery, with a bus and a logind of its own
  structure_check.py the rules below
  steelseries_check.py  the laptop's keyboard and rear lights, against simulated ones
  mouse_check.py     the M99 Pro mouse from the look down to the bytes, against a simulated one
  sea_check.py       the sea on the wall: its waves, how it drains and what 13 areas show of it, against numbers worked out by hand
  drummer_check.py   the drums in the wall: whether the light strikes with drums whose moments are known, and is silent where no beat can be foreseen
  unsent_check.py    the color nobody sent: what the lamps send in that minute, what a model of the eye makes of it, and its page
  fields_check.py    the simulated swell, chemical waves and marbles against published results and conservation laws
  calibration_check.py  what was measured on a device: the tapping, the file, the delay and the brightness
  following_check.py    all lights keep to the rainbow that the mouse runs by itself, over an hour and after a restart
  lamparray_check.py LampArray, against Microsoft's own example of such a device
  serial_check.py    strips on a serial port, against receivers written from the firmware of such strips
  kernel_check.py    lights that Linux drives itself, against folders like those of its drivers
  families_check.py  every driver on native/hid_light.h, against simulated devices that families/ describes from the sources
  qmk_check.py       the drivers for QMK keyboards against the keyboards' own firmware, compiled into the test
  network_lamps_check.py  WiZ, Magic Home, BanlanX SP63xE and ELK-BLEDOM: lamps that get few colors, simulated in a network of their own
  music_check.py     drums, tempo, notes and sides in sounds made by the check, how late and at what cost
  turning_check.py   turning a device by its handle and by keys, with real mouse and key events on the window off screen
  setup_strip_check.py  a strip is described before it is lit, in three steps: what each asks and how it goes on by keyboard, what counts for "I don't know", the tests of its colors and of its last LED, and what is saved
  twins_check.py     two strips with the same controller, each with its own name, profile and colors
  strips_check.py    the effects for strips and the way along a device: moments, places and blocks worked out by hand, and at most 13 runs of color
  strips_window_check.py  the same effects in the window, and which of their settings show when
  first_use_check.py what somebody meets first: adding and removing strips, a device that goes away, no Bluetooth, no sound, numbers that make no sense
  strip_fitted_check.py  the pieces of a strip from C are those from Python, for thousands of pictures
  calm_check.py      the service rests when nothing moves, wakes at once, and no light is told too late
  strip_same_check.py  a BanlanX SP548E gets the same messages at the same moments as before
  strip_day_check.py   and stores at most 40 colors, effects and hand-backs a day
  light_link_check.py  the Bluetooth connection to a light that is made faster: once for each connection, and never again if it broke off
  key_light_check.py   the program for root that lights what shares a part with the keys: what it opens, its rights, and that the light comes back
  start_check.py     from a fresh download to working lights: setup, building, first start, saving, in namespaces without network or devices
  network_*_check.py lights on the network, against pretended ones; searches/ holds every question that a search may send
  catalog_check.py   the catalog of lighting devices, counted again from the sources it was made from
  pictures_check.py  pictures from the file to the lights, with numbers worked out by hand, damaged and hostile files, and the page in the window
  capture_check.py   the reader of USB recordings, against recordings built by hand
  native/            attacks the C code with sanitizers and random input
  hardware/          checks on the real devices, run by hand
  support/           simulated devices
```

## Rules

`tests/structure_check.py` enforces the first three.

1. `core` imports nothing from the app. `engine` and `system` import only `core`. `devices` imports `core` and `system`.
2. `service` puts them together. `window` may use `core`, `system` and the few modules of `devices` and `engine` that are named there, but never
   drives a device: for the test of the lights it asks the service, which shows the color like any effect. `tools` may use everything and
   nothing uses it but `v4lighting.py`.
3. No loose modules in `v4/`.
4. Every light implements `devices/base.py`. Adding a family means adding one module, not changing others.
5. Positions are millimetres on the desk (`core/scene.py`). An effect never asks what device it is drawing on.
   Effects that run along a strip get the way along it besides, in millimetres too, whether it is a ring, and where it lies double (`core/paths.py`, `native/strips.h`).
6. Python decides, C does the work that repeats for every frame or needs an exact byte layout.

## Looks

What the lights show is data: a **look** is a stack of layers. `core/looks.py` defines the format, checks it and
says what each device shows. `core/store.py` keeps `looks.json` and the undo history, for all processes.
`core/changes.py` finds and reverses the difference between two versions. `core/convert.py` makes looks from
`profiles.json`, the file of the first versions, once, and leaves it alone. `core/settings.py` reads that file.

## Pictures

A layer with the pattern `picture` names a file in `pictures/` beside `looks.json`, by the hash of what is in it. That file holds the picture reduced to at most
160 pixels, 96 for an animation, in sRGB. `looks.json` is written at every step of a drag and kept 200 steps back, so it only holds the name. An exported
profile carries the files as text under `pictures`, which earlier versions leave out. They keep a picture layer as it is and show nothing for it.
`engine/native.py` gives the C engine one color and one share of cover for each light and picture, `v4e_picture()`, and all else is as for any effect: mixing, fades and the limit for flashing.

Patterns that must know what a light is and where it shines are worked out in Python, `engine/made.py`: the wonders `sea.py`, `drummer.py`, `unsent.py`, `silence.py`, `elsewhere.py` and `sealed.py`, and the day of Ambient Focus, `day.py`. They use the same `v4e_picture()`. A module is loaded when its pattern first shows, and its state is gone when it does not. The service listens to the lock of the screen only while one of them asks for it (`locks`), and passes on what the page of an effect asks for (the note `wonder`). `tests/support/chair.py` draws what a person behind the desk would see of any profile, with the limits of the real strips.

## Signals

A signal is a named number, `core/signals.py`. The service gives all readings to the player with each picture: those of the computer from
`system/sensors.py` (each temperature and speed of hwmon has a name that begins with `hw.`, made of its chip and where the chip sits, so that
`looks.json` finds it again after a restart), those of programs from `service/programs.py`. The player turns a layer that follows one into a plain layer for the engine:
fewer lights, less strength or one color. The engine knows nothing of it, and fades each change over .4 s as it does for another look. During such a
fade everything it draws comes a little late, so a change waits .5 s after the last one, and 2 s while keys are pressed.

What programs color is a layer over all others for the engine, so all that holds for effects holds for it: flashing, brightness, supplies, untried devices.
`lasting()` never sees it, so a light that wears out does not either.

## Timelines

`core/timelines.py` has the format and what plays when, without a clock. The player calls it with each picture and gives the engine a plain layer for each play,
with a `play` number: such a layer changes, comes and goes at once, where everything else fades in for .4 s. The engine's protection against flashing
sees the finished picture, so it holds for these too. A look without a timeline takes the same way as before. At most 4 plays of a layer are there at the same time, and
never more layers than the engine has: the oldest copies go first. Lights that respond late are drawn ahead by the engine only for its patterns, not for what a timeline changes.

`lasting()` leaves out every layer with a timeline as long as there is another one, and then takes only what the settings say, so events and conditions never reach a light that wears out.

`core/switching.py` says which profile comes by itself, for a condition or for keys, again without a clock and without reading anything. The service gives its name as `by` to
`looks.shown()`, where it stands in for the look that the user chose, after the rule for an app. For keys the service leaves that rule out. `lasting()` never gets `by`, so a light that
wears out keeps what the user chose. The keys that are down are read only while a profile has some, and not while another user is at the computer.

## How sure a light is

Every `Light` says how it was proven, and `Hub.lights()` passes it on as `proof`, for the window to show: on a real
device, with another project's own program, or only written from its standard. A simulated device that was written here
proves nothing but consistency, so it counts as the last. In the same way `map` says who gave the places of the LEDs.

## The catalog

`devices/products/` is the list of all lights: families (how a device talks, and which driver does), makers with their
products, what OpenRGB and OpenRazer list, and which other programs light what. Its README says how to add one. `catalog.py` matches what is plugged in against it.
`others.json` is written by `tests/support/make_catalog.py` from the sources of both projects; run that again when they
have a new version, then `catalog_check.py`.

## Resting

What nobody needs is not done, and nobody may notice that it is not:

- The service draws a picture as often as the lights take one. After 2 s of the same picture it looks 20 times a second, and after 10 s it rests for 0.2 s between two
  steps. While it rests it only asks 20 times a second whether there is news (`Service.news()`: a file left for it, an edited `looks.json`, a key, a window, another picture on the screen while an effect follows it). What a step
  has to look at by itself, as held keys and the interfaces for programs and games, keeps it at 20 steps a second (`Service.calm()`).
- A light is told again what it shows before it would forget it or store it. So `REST` and the once a second of the strip stay well below its 2 s.
- The view for the window is written once a second, unless a window has read it within the last second (`ipc.Live.watched()`).
- A window that is minimized or hidden looks once in 1.5 s, draws nothing and does not count as watching (`app.beat()`).
- `native/strip.c` finds the few pieces that a strip gets instead of its picture. `banlanx._fitted()` is the same in Python: the reference, and used without a compiler.

`calm_check.py`, `pages_check.py` and `strip_fitted_check.py` hold all of this to numbers.

## Safety of devices

1. No firmware commands and no writes to a device's permanent memory, with two exceptions, rules 9 and 11. Lights that may store what they show: rules 8 and 10.
2. A driver sends only reports on its allow-list, which checks every byte. The list comes from a published source
   that is named in the code.
3. A model is supported only if a source documents exactly that model. Nothing is guessed on real hardware.
   One that nobody has tried gets nothing until the user switches it on, and then never from two programs.
4. The app has nothing to do with OpenRGB: it never gets, starts or connects to it. Nor with the other programs that light
   devices (`products/programs.json`): it only looks whether one runs. While one does, the products that it can light and that nobody has
   tried stay dark or are given back, and the window says why. Those that were tried stay lit, and their cards warn.
5. The interface that lights a QMK keyboard also sets it up, and can tell which keys are pressed. So it has its own job, `qmk-access`, that
   says so, opens only the keyboards that the user switched on, by USB number, and is never part of `access`.
6. Serial numbers and network keys are private. A family may look for a fixed mark in one (`match`), inside one function. They are never logged, exported or put in `looks.json`.
7. Where the user's own strips hang on a plug of a device, `native/hid_light.h` dims every frame until each plug stands it: at most 80% of what its
   maker allows (`amps` in `products/families/`), or of 3 A where nobody says. It is an estimate from the colors, not a measurement.
   A strip with a supply of its own, on the network, over Bluetooth or on a serial port, is dimmed the same way in `devices/power.py`, through
   `Light.give()`, from what its user says about the supply. Until they do it stays dark enough for the smallest one. Nobody else calls `Light.draw()`.
8. A light that may store each color (`keeps` of its family is true, or "unknown" as nobody has data) gets one still picture, once it has stood still, and at most 40
   changes a day (`devices/wear.py`, through `Light.give()`). Where it is unknown its user can let one light show moving pictures.
9. What a mouse or keyboard keeps itself (`KEPT` in `devices/controls.py`: resolution and its stages, polling rate, sleep, low battery warning, wheel) may be stored
   for good. The source sends resolution, stages and wheel with the byte that says "store" and never without, although its function takes that byte as an
   argument and drops it; the other three have no such byte. Nobody has shown that another form works, so all count as stored:
   - nothing is sent before the user has read that and agreed for this one device: `"lights": {"stores": {"on": [its id]}}`, checked by the service, not only by the window;
   - only after a finished change: Enter, a choice from a list or a click. Never while something is dragged, and the arrow keys do not step;
   - the driver reads the old value first and sends nothing if it is the same. Afterwards it reads again, and another value is an error that the window says;
   - at most 40 changes a day for each device, counted before they are sent (`devices/wear.py`), and at least a second from one to the next;
   - the driver refuses what the model can't take, by a table that `tests/support/make_razer.py` writes from the source. A resolution is never below 100. What is left out
     stands with its reason under `settings` in `docs/research/coverage/razer.json`;
   - nothing is put back when the lights go off, as it belongs to the device and not to a profile. The battery is asked every five minutes, between two pictures.
   A device with settings and no lights (`unlit` in the product list, `Light.unlit`) goes the same way. It has 0 rows in the driver's table, so nothing but its
   version and these settings can be sent to it, and the hub draws it an empty frame so that its messages are still taken. It is not in `Hub.devices`.
10. Chips on a memory bus or on a graphics card's own bus say nothing of who they are, and next to them hang chips that the computer needs to start. So no
   rule ever opens `/dev/i2c-*`, and only `native/bus_light.c` does, a small program that runs as root and is installed by its own job, `bus`, when the user
   has switched such a light on. Nobody can give it a bus, an address or a register. It takes only the cards in `native/bus_cards.h`, by all four PCI numbers,
   on that card's own bus, and DDR4 modules that Linux itself says are Corsair's "CMR". It stops where a driver has the address, never forces one, never looks
   around, and writes nothing before it has read the chip's sign in the same run. Every transfer is one byte on its list; what stores is not in the program.
   It notes on disk that it asks a light, so a computer that stops on that does not stop at every start. It reads back what it wrote, and counts at most 6 changes a minute, 50 a day and 1000 a year in a file that only root can change.
11. The light that a device shows without this app is stored only where a published source stores it for exactly that model, as one of the device's own effects, and only when
   the user presses the button for it (`Controls.store` in `devices/controls.py`, `v4_store_effect` in `native/v4hid.c`):
   - agreed to for this device, counted and limited as in rule 9, and at most 1000 a year;
   - one report, never repeated, whatever the answer. The gate lets the byte that says "store" through only while that one call runs, and never with a frame;
   - the same effect is not stored twice while the device is open. It can't tell what it holds, so `light-<id>.json` in the private folder remembers it;
   - at the end the device gets that effect back without storing it again. Trying one stores nothing;
   - never what shares a command with firmware, key maps or macros, nor the reports `09` and `0b` of SteelSeries' laptop keyboards, see [HARDWARE.md](../HARDWARE.md).
12. A device that is slow to answer may have done what it was told. So the driver waits up to a quarter of a second, reads the value back, and never sends a stored change again by itself.
