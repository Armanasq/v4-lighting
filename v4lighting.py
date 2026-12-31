#!/usr/bin/env python3
"""V4 Lighting. Run without options to open the window."""
import argparse
import importlib.util
import os
import sys
from pathlib import Path

SYSTEM_PYTHON = "/usr/bin/python3"
if (sys.platform != "win32" and sys.prefix != sys.base_prefix and os.path.exists(SYSTEM_PYTHON)
        and not all(map(importlib.util.find_spec, ("PySide6", "numpy", "dbus", "gi")))):  # an environment that has them all is kept
    # Distributions install D-Bus and GTK for the system's Python, which a virtual environment sees only with --system-site-packages.
    os.execv(SYSTEM_PYTHON, [SYSTEM_PYTHON, str(Path(__file__).resolve()), *sys.argv[1:]])


def main():
    from v4 import __version__
    parser = argparse.ArgumentParser(prog="v4lighting.py", description=__doc__)
    parser.add_argument("--version", action="version", version=f"V4 Lighting {__version__}")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--select", metavar="NAME",
                       help="the name of a look, next, previous-profile, or off to release the lights")
    group.add_argument("--signal", nargs=2, metavar=("NAME", "VALUE"),
                       help="set a signal that effects can follow, for 10 seconds. Switch it on in Settings, Apps first")
    group.add_argument("--event", metavar="NAME", help="say that something happened, for effects that wait for it. Switch it on in Settings, Apps first")
    group.add_argument("--saver", nargs="?", const="", metavar="NAME", help="start the screen saver now, the chosen one or the one with this name")
    group.add_argument("--import-legacy", type=Path, metavar="FOLDER", help="add looks from the earlier app")
    group.add_argument("--import-vendors", action="store_true", help="refresh lighting looks from available vendor profiles")
    group.add_argument("--import-chroma", type=Path, metavar="FILE", help="import a Razer Studio .ChromaEffects export")
    group.add_argument("--service", action="store_true", help="run the lights without a window")
    group.add_argument("--sensors", action="store_true", help="print the temperatures and the speeds of fans and pumps, with their names as signals")
    group.add_argument("--selftest", action="store_true", help="check that this copy is complete, without touching a device")
    group.add_argument("--diagnose", action="store_true", help="print what a problem report needs, without serial numbers or addresses")
    group.add_argument("--helper", choices=["v4.devices.network", "v4.window.decoding"], help=argparse.SUPPRESS)  # see ipc.helper()
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)  # the service itself, started by its keeper
    group.add_argument("--quit", action="store_true", help="close V4 Lighting completely, window and lights")
    windows = sys.platform == "win32"
    group.add_argument("--install", action="store_true",
                       help="start the lights at sign-in" if windows else "add V4 Lighting to the app menu, GNOME shortcuts and login")
    group.add_argument("--uninstall", action="store_true", help="close it and undo --install" if windows else "undo --install and --setup")
    if not windows:
        group.add_argument("--setup", action="store_true", help="install anything that is still missing")
    args = parser.parse_args()
    if args.selftest:
        from v4.tools import selftest  # before anything of the app: it keeps to itself, see there
        sys.exit(selftest.run())
    if args.helper:
        import runpy
        runpy.run_module(args.helper, run_name="__main__")
        return

    from v4.core import ipc
    if args.signal or args.event is not None:
        message = {"do": "event", "name": args.event}
        if args.signal:
            try:
                message = {"do": "signal", "name": args.signal[0], "value": float(args.signal[1])}
            except ValueError:
                parser.error("VALUE has to be a number")
        try:
            said = ipc.tell(message)
        except (OSError, ValueError):  # ValueError: no answer in JSON, so whatever is there is not ours
            sys.exit("V4 Lighting does not listen to programs: it is not running, or this is switched off in Settings, Apps.")
        sys.exit(None if said.get("ok") else said.get("why"))
    if args.saver is not None:
        if sys.platform != "win32":
            from v4.system import qt
            qt.load()
        from v4.window import saver
        return saver.run("" if args.saver == "idle" else args.saver, args.saver)
    if args.sensors:
        from v4.system import sensors
        if sensors.WINDOWS:
            sys.exit("Temperatures and speeds of fans and pumps aren't available on Windows yet.")
        rows = sensors.hardware()
        device = None
        for row in rows:
            if row["device"] != device:
                device = row["device"]
                print(device)
            print(f"  {row['label']:<28} {sensors.shown(row):>14}  {row['name']}")
        if not rows:
            print("This computer gives no temperatures or speeds of fans and pumps.")
        return
    from v4.core.store import Store
    if args.import_vendors or args.import_chroma is not None:
        from v4.core import vendor_profiles
        store = Store()
        try:
            (added, updated, kept), notes = (vendor_profiles.import_chroma(store, args.import_chroma)
                                             if args.import_chroma is not None else vendor_profiles.import_local(store))
        except (OSError, ValueError, KeyError, TypeError) as error:
            parser.error(str(error))
        for name in added:
            print(f"Added {name}")
        print(f"Added {len(added)}, updated {len(updated)}, kept {len(kept)} edited profiles.")
        for note in notes:
            print(note)
    elif args.import_legacy is not None:
        from v4.core.legacy_lighting import add_from
        try:
            added, problems = add_from(Store(), args.import_legacy)
        except (OSError, ValueError, KeyError, TypeError) as error:
            parser.error(str(error))
        print(f"Imported {len(added)} looks.")
        if problems:
            print("Settings that needed defaults: " + ", ".join(problems))
    elif args.select is not None:
        try:
            name = Store().choose(args.select)
        except ValueError as error:
            parser.error(str(error))
        if name != "off":
            ipc.start_service()
        print(name)
    elif args.quit:
        end(ipc)
    elif args.diagnose:
        from v4.tools import diagnose
        print(diagnose.report())
    elif (args.install or args.uninstall) and sys.platform == "win32":
        from v4.core.settings import data
        from v4.system import desktop
        if args.uninstall:
            end(ipc)
        try:
            desktop.install() if args.install else desktop.uninstall()
        except (desktop.InstallError, OSError) as error:
            sys.exit(str(error))
        print("Installed: the lights start when you sign in." if args.install else
              f"Removed. Your presets are still in {data()}; delete that folder and this one to remove everything.")
    elif args.install or args.uninstall:
        from v4.system import desktop, setup
        worked, message = True, ""
        if args.uninstall:
            if setup.RULES.exists():
                print("Removing the system rule needs your password.")
            worked, message = setup.uninstall()
        try:
            print(desktop.install() if args.install else desktop.uninstall() or "", end="")
        except desktop.InstallError as error:
            sys.exit("\n".join(filter(None, (str(error), "" if worked else message))))
        if not worked:
            sys.exit(f"{message}\nWhat was installed with your password is not removed yet. The rest is.")
        print("Installed. Open V4 Lighting from the app menu." if args.install else "Removed.")
    elif getattr(args, "setup", False):
        from v4.system import setup
        jobs = setup.missing()
        print("Missing: " + (", ".join(jobs) or "nothing"))
        worked, message = setup.run(jobs)
        sys.exit(None if worked and not print(message) else message)
    elif args.service and sys.platform == "win32" and not args.worker:
        from v4.service import keeper  # starts it again if it crashes. On Linux the window does that
        keeper.main()
    elif args.service:
        from v4.service import loop
        loop.run()
    else:
        if sys.platform != "win32":
            from v4.system import qt
            qt.load()  # Linux must check its Qt platform libraries before creating a window.
        from v4.window import app
        app.run()


def end(ipc):
    """Close the window and the lights, and wait until they are given back: an installer or uninstaller replaces the files next."""
    ipc.send("quit", "an installer or the command to end asked for it")
    ipc.send("close")
    for name in "Controller", "Window":
        try:
            with ipc.held(name, seconds=20):
                pass
        except TimeoutError:
            sys.exit("V4 Lighting did not end. Close it, then try again.")


def stop(message):
    """End with a message that is also seen when the app was opened from the menu."""
    from v4.system import setup
    setup.notify(message)
    sys.exit(message)


if __name__ == "__main__":
    try:
        main()
    except ImportError as error:  # a half installed NumPy raises this without a name
        part = (error.name or ("numpy" if "numpy" in str(error).lower() else "")).split(".")[0]
        job = {"numpy": "numpy", "PySide6": "qt"}.get(part)
        if not job:
            raise
        if os.environ.get("V4_INSTALLED") == job:  # just now, and it still can't be used: asking again would never end
            stop(f"{part} is installed, but V4 Lighting can't use it: {error}")
        if sys.platform == "win32":
            sys.exit(f"Python is missing {part}. Run: py -3.13 -m pip install -r requirements-windows.txt")
        if "--service" in sys.argv or sys.argv[1:] == ["--saver", "idle"]:  # nobody is there to answer
            sys.exit(f"Python is missing {part}. Open V4 Lighting to install it.")
        from v4.system import setup
        worked, message = setup.offer(job)
        if not worked:
            sys.exit(message)
        os.environ["V4_INSTALLED"] = job
        os.execv(sys.executable, [sys.executable, *sys.argv])  # start again with the new part
    except OSError as error:
        from v4.core.settings import data
        if not str(error.filename).startswith(str(data())):
            raise
        stop(f"V4 Lighting can't save its settings in {data()}: {error.strerror}. See who owns that folder, then open it again.")
