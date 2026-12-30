# Build, check and package

## What you need

| | Windows 10 or 11, 64-bit | Linux (used on Ubuntu 22.04) |
|---|---|---|
| Python | 3.13 | 3.10 or newer, the system's |
| Packages | `py -3.13 -m pip install --require-hashes -r requirements-windows.lock` | `python3 v4lighting.py --setup` installs what is missing |
| Compiler | none to run it: the libraries are in `v4/native/prebuilt` | gcc, the engine and drivers are compiled on first use |

Then `python v4lighting.py` starts it from the folder.

## Checks

```
python tests/run_checks.py            # everything this system can run
python tests/run_checks.py gaps wear  # only some
ruff check .
```

The checks run on a copy of the app, with made-up devices, and never touch a real one. A check run by itself needs `V4_INSTANCE` and `V4_DATA`
set, or it may write into your real settings: use the runner.

`--part 2/14` runs the second of 14 parts that take about as long as each other: that is how CI shares the checks out over many computers. It
takes the longest checks apart, and `python tests/run_checks.py window_check.py:3/6` runs one such piece. Three checks compare with the sources of other projects and are left out unless `OPENRAZER_SRC` and `OPENRGB_SRC` name a checkout of
them; `.github/workflows/ci.yml` says which commit. Limits of speed are judged only on a computer with eight cores or more.

Two are worth knowing by name. `python tests/structure_check.py` checks in a second which part uses which. `python tests/window_check.py`
(Linux) uses the window like a person would, on a screen of its own and with simulated devices; it needs Xvfb, xdotool, `dbus-run-session` and
a C compiler, and takes several minutes.

## Generated files

| File | Made by |
|---|---|
| `docs/DEVICES.md` | `python packaging/device_list.py`, after a change of the lists in `v4/devices`. `tests/device_list_check.py` fails until you do |
| The screenshots and icons | `python packaging/screenshots.py`, see its first lines |

## The libraries for Windows

After a change of `v4/native/engine.c`, `engine.h`, `storm.h`, `games.h`, `scenes.h`, `music.c`, `music.h`, `pointer.h`, `strips.h`, `room_light.c` or a USB driver, build the libraries for Windows anew and commit them.
`tests/prebuilt_check.py` fails until you do.

```
python -m pip install --require-hashes -r tests/requirements-windows-checks.lock
python tests/prebuilt_check.py --build
```

## Packages

```
# Windows: the program, a portable zip and, with Inno Setup, the installer
python -m pip install --require-hashes -r requirements-windows.lock -r packaging/windows/requirements-build.lock
python packaging/windows/build.py
```

The build runs the built program's self-test and starts it once, so a package with a part missing fails to build.

```
# Linux, on Ubuntu 22.04: the .deb, the .rpm, the package for Arch and the source archive, into dist/
/usr/bin/python3 packaging/linux/build.py
# Install, check and remove what fits a system, on a clean copy of it
docker run --rm -v "$PWD/dist:/dist:ro" -v "$PWD/packaging/linux:/try:ro" fedora:latest sh /try/try_package.sh
```

All three packages are made from one folder with the same files, so there is one build to look after. It is done on Ubuntu 22.04 because a
program built there also runs on newer systems, and not the other way round.

## Versions

The version is `__version__` in `v4/__init__.py` and nowhere else. Two other numbers in `v4/core/ipc.py` are not versions of the app: raise
`VERSION` when the fields of the frame that the window and the service share change, and `RELEASE` with every release, so that a newer copy
takes the lights over from an older one.

## Locked packages

The `.lock` files name the exact files that are installed, by their hashes. To move to newer versions, change the `.txt` file, then with
[uv](https://docs.astral.sh/uv/):

```
uv pip compile requirements-windows.txt --generate-hashes --python-platform windows --python-version 3.13 -o requirements-windows.lock
uv pip compile packaging/windows/requirements-build.txt -c requirements-windows.lock --generate-hashes --python-platform windows --python-version 3.13 -o packaging/windows/requirements-build.lock
```

`requirements-linux.lock` is updated by hand, as its first lines say. Run the checks and build the packages after that. Actions in `.github/workflows` are pinned by commit, and Dependabot proposes new ones.
