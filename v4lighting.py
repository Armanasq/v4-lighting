#!/usr/bin/env python3
"""V4 Lighting. Run without options to open the window."""
import argparse
import os
import sys
from pathlib import Path

SYSTEM_PYTHON = "/usr/bin/python3"
if sys.platform != "win32" and sys.prefix != sys.base_prefix and os.path.exists(SYSTEM_PYTHON):
    # Distributions install OpenRazer for the system Python, which a virtual environment can't see.
    os.execv(SYSTEM_PYTHON, [SYSTEM_PYTHON, str(Path(__file__).resolve()), *sys.argv[1:]])


def main():
    parser = argparse.ArgumentParser(prog="v4lighting.py", description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--select", metavar="STYLE",
                       help="sync, aurora, ember, ice, drop, music, next, or off to release the lights")
    group.add_argument("--service", action="store_true", help="run the lights without a window")
    group.add_argument("--quit", action="store_true", help="close V4 Lighting completely, window and lights")
    if sys.platform != "win32":
        group.add_argument("--install", action="store_true",
                           help="add V4 Lighting to the app menu, GNOME shortcuts and login")
        group.add_argument("--uninstall", action="store_true", help="undo --install")
    args = parser.parse_args()

    from v4 import ipc, settings
    if args.select:
        if args.select not in (*settings.STYLES, "next", "off"):
            parser.error(f"unknown style {args.select!r}")
        print(settings.select(args.select))
        if args.select != "off":
            ipc.start_service()
    elif args.quit:
        ipc.send("quit")
        ipc.send("close")
    elif getattr(args, "install", False) or getattr(args, "uninstall", False):
        from v4 import desktop
        try:
            desktop.install() if args.install else desktop.uninstall()
        except desktop.InstallError as error:
            sys.exit(str(error))
        print("Installed. Open V4 Lighting from the app menu." if args.install else "Removed.")
    elif args.service:
        from v4 import service
        service.run()
    else:
        from v4 import gui
        gui.run()


if __name__ == "__main__":
    try:
        main()
    except ModuleNotFoundError as error:
        if error.name not in ("numpy", "tkinter"):
            raise
        sys.exit(f"Python is missing {error.name}. On Ubuntu: sudo apt install python3-numpy python3-tk\n"
                 "On Windows: py -3.13 -m pip install -r requirements-windows.txt")
