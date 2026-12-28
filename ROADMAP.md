# Roadmap

What is planned, without dates: this is a project of one person. What is done is in the [changelog](CHANGELOG.md).

## The first release, 0.1.0

- A Windows installer and portable zip, and for Linux a `.deb`, an `.rpm`, a package for Arch and the source archive. The Windows files and the
  `.deb` are tried on real hardware before they are published ([how](docs/dev/RELEASING.md)).

## Everything for the desk in one program

Each part is built into the app itself, with its own code, in this order. The first ones send nothing new to any device.

1. **Lights that follow the computer, programs and games.** Load and temperature as an effect, a local interface through which any program can
   light keys or change a profile, and the games that report their state by themselves.
2. **Settings of mice and keyboards.** Resolution, polling rate, battery and sleep time, for the devices whose messages are known.
3. **Coolers, fans, pumps and power supplies.** First only their temperatures and speeds, then speeds by temperature. A pump never gets less
   than its safe minimum, and everything goes back to the device's own control when the app ends or fails.
4. **Memory modules and graphics cards.** They hang on a bus that also holds the settings of the memory and of the board, so a wrong message
   can do lasting harm. Only addresses and answers that are known for sure get a message, and nothing that is stored on purpose. The first cards
   and one kind of memory are in, on Linux and untried. Next: the newer ASUS cards, then EVGA, MSI and Kingston Fury.

What nobody has tried on a real device stays off until its owner switches it on.

## Hardware

- **Real-hardware testing of the drivers.** Most have only met simulated devices, and the app's own USB drivers have never lit a real device
  under Windows. The same is true of the HID LampArray standard on both. [Reports](https://github.com/Armanasq/v4-lighting/issues/new/choose)
  from owners are how this gets done.
- **The rear lights of the MSI Titan GT77HX.** This needs a recording of what SteelSeries GG sends, see
  [Recording what GG sends](docs/REAR_LIGHTS_CAPTURE.md).

## The app

- **Translations.** The window is in English only.
- **Games** that you play yourself with the keys. So far they play by themselves.
- **Scenes** that answer to key presses.
- **Effects that follow the mouse** do not work under Wayland, which tells no program where the pointer is. Under Windows they still have to be
  tried on a real computer.
- **The tray icon on Linux** still has to be tried on real desktops.

## Distribution

- **Signed Windows packages.** Free signing for open-source projects asks for a public project that has released and is in use, so this
  comes after 1.0. A `winget` manifest can follow then.
- **Package repositories** for Linux (AUR, COPR, Flathub), so that updates come with those of the system. They ask for a public project that has
  released. Flathub's sandbox also has to let the app reach USB devices.
- **ARM computers** are not covered: the ready-built engine for Windows is for 64-bit x86.

## Want one of these?

Say so in an [issue](https://github.com/Armanasq/v4-lighting/issues/new/choose), or read [CONTRIBUTING.md](CONTRIBUTING.md) and send it.
