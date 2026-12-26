"""Whether SteelSeries GG runs, and starting it when the user asks. On Windows the laptop's keyboard and rear lights are drawn through it."""
import json
import logging
import os
import re
import socket
import sys
import time
from pathlib import Path

GAME = "V4LIGHTING-STUDIO"  # what the app is called in GG
PATIENCE = 15  # seconds that GG may be away before the window offers to start it: it may still be starting with Windows
_away = None


def address():
    folder = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "SteelSeries"
    for name in ("SteelSeries Engine 3", "GG"):
        try:
            host, port = json.loads((folder / name / "coreProps.json").read_text(encoding="utf-8-sig"))["address"].rsplit(":", 1)
            if host in ("127.0.0.1", "localhost") and 0 < int(port) < 65536:
                return host, int(port)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    raise OSError("SteelSeries GG is not running")


def running():
    """coreProps.json stays behind when GG quits, so only an answer counts."""
    try:
        socket.create_connection(address(), .5).close()
    except OSError:
        return False
    return True


def revive(there):
    """Call at every look for the laptop's lights, with whether GG answered. A GG that stays closed is not started from here:
    it runs with administrator rights, and whether it gets them is for the user to say, see stopped()."""
    global _away
    if there:
        _away = None
    elif _away is None:
        _away = time.monotonic()
        logging.info("SteelSeries GG is closed, and the laptop's lights are drawn through it")


def stopped():
    """Whether the laptop's lights wait for a GG that stays closed."""
    return _away is not None and time.monotonic() - _away >= PATIENCE


def start():
    """Start GG with the command that Windows runs at sign-in. It needs administrator rights, which Windows may ask
    for. False if that can't be done."""
    if sys.platform != "win32":
        return False
    import ctypes
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run") as key:
            command = winreg.QueryValueEx(key, "SteelSeriesGG")[0]  # only an administrator can change it
    except OSError:
        return False
    found = re.match(r'\s*"([^"]+)"\s*(.*)', command)  # the program and what it is told
    if not found:
        return False
    shell = ctypes.windll.shell32.ShellExecuteW
    shell.restype = ctypes.c_void_p
    return (shell(None, "runas", found[1], found[2], None, 7) or 0) > 32  # 7: minimized, the app in front stays there
