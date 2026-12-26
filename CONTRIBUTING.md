# Contributing

Reports from real hardware are the most useful thing you can give: most drivers have never seen the device they are for.

## Report a problem or a device

Use the [issue forms](https://github.com/Armanasq/v4-lighting/issues/new/choose). Attach the output of `--diagnose` (read it first; it
leaves out serial numbers, addresses and your user name). Say what you saw on the real lights, not only what the app said.

## Set up

```
git clone https://github.com/Armanasq/v4-lighting
cd v4-lighting
python v4lighting.py
```

[docs/dev/BUILDING.md](docs/dev/BUILDING.md) says what to install on each system, how to run the checks and how to build the packages.

## Before you send a change

- `python tests/run_checks.py` passes. It runs what your system can, on a copy of the app, and names what it left out.
- `ruff check .` passes.
- A change of behavior has a check that fails without it, and a line under *Unreleased* in [CHANGELOG.md](CHANGELOG.md).
- [ARCHITECTURE.md](docs/dev/ARCHITECTURE.md) says which part may use which; `tests/structure_check.py` holds you to it.

## Rules that are not negotiable

A wrong message can damage hardware for good: one has killed the backlight of laptops.

- A driver sends only messages that are on its list, and each list comes from a published source that is named at the top of the file.
- Never a message for new firmware, for the meaning of keys or buttons, or for the settings of a mouse's sensor.
- Never try unknown messages on a device to see what happens. Recordings of the maker's own program are the way to learn them.
- A driver that nobody has seen light a real device stays switched off until its user switches it on.
- Lights that store each color get one still picture, and changes to them are counted and limited.
- Checks never open, search for or light a real device.

## Style

Write like the code around you. Comments say why, not what. Lines are at most 160 characters. Commit subjects are a sentence that says
what is now different. Keep changes small and separate.

## License

V4 Lighting is GPL-3.0-or-later, and your contribution is under the same license. If you take anything from another project, name it with
its license at the top of the file, and check that the license allows it.
