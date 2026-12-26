# Changelog

All changes that someone who uses V4 Lighting would notice. The format follows [Keep a Changelog](https://keepachangelog.com), and the
version numbers [Semantic Versioning](https://semver.org). Before 1.0, a new middle number may change behavior or saved settings.

## [Unreleased]

## [0.1.0] - unreleased

The first release.

### Added

- One picture over a keyboard, mousepad, mouse and light strips, placed on a drawn desk or in a 3D room.
- Effects that can be layered, per-key colors, profiles per app, and keyboard shortcuts.
- Windows: Razer devices through Synapse, the MSI Titan GT77HX keyboard through SteelSeries GG, the MSI M99 Pro mouse, devices with the HID
  LampArray standard, network and Bluetooth lights.
- Linux: USB drivers of its own for many keyboards, mice and controllers, and OpenRazer where it is installed.
- Ready-built packages: an installer and a portable zip for Windows, a `.deb` and a source archive for Linux.
- `--version`, `--selftest` and `--diagnose`, the last for problem reports.

### Known limits

- Most drivers were only tried on simulated devices. The README lists the hardware that was lit for real.
- The rear light of the MSI Titan stays dark.
- The window is in English only.
- The packages are not signed, so Windows SmartScreen warns before the installer runs.
