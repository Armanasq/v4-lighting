"""The icon in the notification area: while no window is open, the lights are still in reach there. Its menu opens the window, chooses a
profile (a look of looks.json), turns the lights off and on, and ends V4 Lighting. It shows no messages. "tray" in "app" of looks.json
switches it off, also while the service runs.

What the menu says and does is here. Showing it is left to tray_windows.py (Shell_NotifyIcon) and tray_linux.py (StatusNotifierItem over
D-Bus), which call the system directly: the service stays without Qt, and nothing has to be installed.
"""
import contextlib
import logging
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import NamedTuple

from ..core import ipc, looks
from ..core.store import Store
from ..system import awake

NAME = "V4 Lighting"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
AGAIN = 2  # seconds in which a second wish for the window is the same one: a double click also says "click" twice


class State(NamedTuple):
    looks: tuple  # ((name, favorite), ...) in the order of the window
    current: str
    off: bool


class Item(NamedTuple):
    """One line of the menu. Without a label it is a line between two parts."""
    label: str = ""
    command: str = ""  # for run(). "" for a line that only holds others
    checked: bool = None  # True or False: one of which one is chosen
    default: bool = False  # what a click on the icon does
    items: tuple = ()


LINE = Item()


def state(data):
    """What the menu shows of looks.json. Looks of single devices only while one of them shows on all."""
    single = looks.singles(data).keys() - {data["showing"]["look"]}
    return State(tuple((look["name"], look["favorite"]) for look in looks.in_order(data) if look["name"] not in single), data["showing"]["look"], data["showing"]["off"])


def menu(state):
    parts = [tuple(Item(name, f"show:{name}", checked=not state.off and name == state.current) for name, favorite in state.looks if favorite is wanted)
             for wanted in (True, False)]
    profiles = parts[0] + ((LINE,) if all(parts) else ()) + parts[1]
    return (Item(f"Open {NAME}", "open", default=True), LINE, Item("Profile", items=profiles),
            Item("Turn the lights on", "on") if state.off else Item("Turn the lights off", "off"), Item("Start the screen saver", "saver"), LINE, Item(f"Quit {NAME}", "quit"))


def tooltip(state):
    return f"{NAME}: {'lights off' if state.off else state.current}"


def window_command():
    """Starts the window. It raises the one that is open already, see window/app.py."""
    return [str(ipc.program())] if ipc.FROZEN else ipc.command()


def run(command, open_window):
    """Carry out a line of the menu, on the thread of the icon. The service sees the change in looks.json or in the notes, as from the window."""
    try:
        if command == "open":
            open_window()
        elif command == "quit":
            ipc.send("close")  # the window first, else it starts the service again
            ipc.send("quit", "Quit was chosen in the menu of the icon")
        elif command == "saver":
            awake.begin()
        elif command == "off":
            Store().choose("off")
        elif command == "on":
            store = Store()
            store.show(store.data["showing"]["look"])
        elif command.startswith("show:"):
            Store().show(command.removeprefix("show:"))  # not choose(): a look may be called like one of its words
    except (ValueError, OSError) as error:  # gone meanwhile, a full disk, or another process that holds the file
        logging.warning("The menu of the icon: %s", error)


def _icon(tray):
    """What shows the icon here, or None."""
    if sys.platform == "win32":
        from .tray_windows import Icon
    elif sys.platform.startswith("linux"):
        from .tray_linux import Icon
    else:
        return None
    return Icon(tray)


class Tray:
    """The service tells it what is in looks.json; the icon asks it what to show, from a thread of its own."""
    def __init__(self, icon=_icon):
        self.make, self.icon = icon, None
        self.data, self.state, self.visible = None, State((), "", False), False
        self.window, self.opened = None, -math.inf

    def follow(self, data):
        """Called with every step of the service, so it does nothing unless looks.json changed."""
        if data is self.data:
            return
        self.data = data
        before = self.state, self.visible
        self.state, self.visible = state(data), data["app"].get("tray", True) is not False
        if (self.state, self.visible) == before:
            return
        try:
            if self.icon is None and self.visible:
                self.icon = self.make(self) or False  # False: there is none here, and that does not change
            if self.icon:
                self.icon.update()
        except Exception as error:  # the lights matter, the icon is only a way to them
            logging.warning("No icon in the notification area: %s", error)
            self.icon = False

    def menu(self):
        return menu(self.state)

    def tooltip(self):
        return tooltip(self.state)

    def select(self, command):
        run(command, self.open_window)

    def open_window(self):
        if self.window:
            self.window.poll()  # one that was closed stays as a zombie on Linux until somebody asks
        if time.monotonic() - self.opened < AGAIN:
            return
        self.opened = time.monotonic()
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if ipc.WINDOWS else {"start_new_session": True}
        self.window = subprocess.Popen(window_command(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options)

    def close(self):
        if self.icon:
            with contextlib.suppress(Exception):
                self.icon.close()
        self.icon = None
