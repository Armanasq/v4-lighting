# Roadmap

What is planned, without dates: this is a project of one person. What is done is in the [changelog](CHANGELOG.md).

## The first release, 0.1.0

- A Windows installer and portable zip, and for Linux a `.deb`, an `.rpm`, a package for Arch and the source archive. The Windows files and the
  `.deb` are tried on real hardware before they are published ([how](docs/dev/RELEASING.md)).

## Hardware

- **Real-hardware testing of the drivers.** Most have only met simulated devices, and the app's own USB drivers have never lit a real device
  under Windows. The same is true of the HID LampArray standard on both. [Reports](https://github.com/Armanasq/v4-lighting/issues/new/choose)
  from owners are how this gets done.
- **The rear lights of the MSI Titan GT77HX.** This needs a recording of what SteelSeries GG sends, see
  [Recording what GG sends](docs/REAR_LIGHTS_CAPTURE.md).

## The app

- **Translations.** The window is in English only.
- **The tray icon on Linux** still has to be tried on real desktops.

## Distribution

- **Signed Windows packages.** Free signing for open-source projects asks for a public project that has released and is in use, so this
  comes after 1.0. A `winget` manifest can follow then.
- **Package repositories** for Linux (AUR, COPR, Flathub), so that updates come with those of the system. They ask for a public project that has
  released. Flathub's sandbox also has to let the app reach USB devices.
- **ARM computers** are not covered: the ready-built engine for Windows is for 64-bit x86.

## Want one of these?

Say so in an [issue](https://github.com/Armanasq/v4-lighting/issues/new/choose), or read [CONTRIBUTING.md](CONTRIBUTING.md) and send it.
