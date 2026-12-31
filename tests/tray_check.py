#!/usr/bin/env python3
"""Checks the icon in the notification area without one, and the place of the window:  python tests/tray_check.py

Everything is in a folder of its own: no device, no service, no icon and no window on the screen.

  menu      open (what a click does), the profiles with the favorites first and a line after them, the one that shows marked, lights off,
            quit; with the lights off none is marked and the line says "on"
  setting   "tray" false makes no icon; true makes one and tells it of each change and of no other step; false hides it again; a system where it
            can't be shown is asked once
  commands  a profile, off and on reach looks.json, one that is gone changes nothing; quit leaves the notes that end the window and the
            service; two clicks at once open one window
  bus       what D-Bus is told (Linux): the menu, its changes under the same numbers, a click, names with ' \\ and _; on Linux GLib reads it all
  windows   the menu of Windows says the same (Windows only)
  place     the window goes back to where it was, not off the screens, and a minimized one comes to the front
"""
import ctypes
import os
import sys
import tempfile
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="v4tray-")
os.environ["V4_INSTANCE"] = f"tray-check-{os.getpid()}"
for name in ("V4_DATA", "HOME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR", "XDG_CACHE_HOME", "LOCALAPPDATA"):
    os.environ[name] = str(Path(TMP.name) / name)
    Path(os.environ[name]).mkdir(mode=0o700)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from v4.core import ipc, looks  # noqa: E402
from v4.core.store import Store  # noqa: E402
from v4.service import tray, tray_linux  # noqa: E402

results = []
ODD = "Tom's_B\\W & co"


def check(name, good, detail=""):
    results.append(good)
    print(f"{'PASS' if good else 'FAIL'}  {name:9} {detail}", flush=True)


class Shown:
    """Stands for the icon of a system."""
    def __init__(self, owner):
        self.owner, self.told = owner, []

    def update(self):
        self.told.append((self.owner.visible, self.owner.state))

    def close(self):
        self.told.append("closed")


def flat(items):
    return [(item.label, item.checked, flat(item.items)) if item.items else (item.label, item.checked) for item in items]


store = Store()
with store.edit("Looks of the check") as data:
    for name, favorite in ("Red", False), (ODD, True):
        looks.add(data, name, [{"pattern": "sync", "colors": [0xFF0000]}])
        looks.find(data, name)["favorite"] = favorite
    del data["looks"][:-2]
    looks.show(data, "Red")

made = []
holder = tray.Tray(lambda owner: made.append(Shown(owner)) or made[-1])
holder.follow(store.data)
profiles = [(ODD, False), ("", None), ("Red", True)]
expected = [("Open V4 Lighting", None), ("", None), ("Profile", None, profiles), ("Turn the lights off", None), ("Start the screen saver", None), ("", None), ("Quit V4 Lighting", None)]
check("menu", flat(holder.menu()) == expected and holder.menu()[0].default and holder.tooltip() == "V4 Lighting: Red", f"{flat(holder.menu())}")
store.choose("off")
holder.follow(store.data)
check("menu", flat(holder.menu())[2][2] == [(ODD, False), ("", None), ("Red", False)] and holder.menu()[3].label == "Turn the lights on"
      and holder.tooltip() == "V4 Lighting: lights off", holder.tooltip())


def setting(on):
    with store.edit("The setting") as data:
        data["app"]["tray"] = on
    holder.follow(store.data)


store.show("Red")
made.clear()
holder = tray.Tray(holder.make)
setting(False)
none = not made
setting(True)
told = len(made[0].told)
for _ in range(3):
    holder.follow(store.data)
with store.edit("Brightness") as data:  # nothing that the menu shows
    data["app"]["brightness"] = 50
holder.follow(store.data)
quiet = len(made[0].told) == told
setting(False)
check("setting", none and told == 1 and quiet and len(made) == 1 and [shown for shown, _ in made[0].told] == [True, False], f"told {len(made[0].told)} times: shown, then hidden")


def nowhere(owner):
    made.append(None)
    raise OSError("there is no tray")


made.clear()
holder = tray.Tray(nowhere)
setting(True)
store.show(ODD)
holder.follow(store.data)
check("setting", made == [None] and holder.icon is False, f"asked {len(made)} time")

holder = tray.Tray(Shown)
holder.select("show:Red")
store.refresh()
chosen = store.data["showing"]["look"], store.data["showing"]["off"]
holder.select("off")
store.refresh()
off = store.data["showing"]["off"]
holder.select("on")
store.refresh()
on = store.data["showing"]["look"], store.data["showing"]["off"]
revision = store.data["revision"]
holder.select("show:Nobody")
store.refresh()
check("commands", chosen == ("Red", False) and off and on == ("Red", False) and store.data["revision"] == revision, f"{chosen} {off} {on}")
holder.select("quit")
check("commands", ipc.receive("close") and ipc.receive("quit"), "quit: close and quit")
started = []


class Started:
    def __init__(self, command, **options):
        started.append((command, options))

    def poll(self):
        return 0


real, tray.subprocess.Popen = tray.subprocess.Popen, Started
holder.select("open"), holder.select("open")
holder.opened -= tray.AGAIN
holder.select("open")
tray.subprocess.Popen = real
check("commands", len(started) == 2 and started[0][0] == tray.window_command() and "--service" not in started[0][0], f"{len(started)} windows")

# What D-Bus is told
holder = tray.Tray(Shown)
store.show("Red")
holder.follow(store.data)
item = tray_linux.Item(holder)
replies = [("(u(ia{sv}av))", item.answer("GetLayout", [0, -1, []])[0])]
number = {command: n for n, command in item.commands.items()}
shallow = item.answer("GetLayout", [0, 0, []])[0]
replies += [("(a(ia{sv}))", item.answer("GetGroupProperties", [[], []])[0]), ("(a(ia{sv}))", item.answer("GetGroupProperties", [[number[f"show:{ODD}"]], ["label"]])[0]),
            ("(v)", item.answer("GetProperty", [number["open"], "label"])[0]), ("(u(ia{sv}av))", shallow)]
check("bus", "Quit V4 Lighting" not in shallow and "Tom\\'s__B\\\\W & co" in replies[2][1] and item.revision == 1, replies[2][1])
clicked = item.answer("Event", [number["off"], "clicked", 0, 0])[1], item.answer("Event", [number["off"], "hovered", 0, 0])[1]
grouped = item.answer("EventGroup", [[[number[f"show:{ODD}"], "clicked", 0, 0], [999, "clicked", 0, 0]]])
replies += [("(ai)", grouped[0]), ("(b)", item.answer("AboutToShow", [0])[0]), ("(aiai)", item.answer("AboutToShowGroup", [[0]])[0])]
check("bus", clicked == (["off"], []) and grouped[1] == [f"show:{ODD}"] and item.answer("Activate", [0, 0])[1] == ["open"], f"{clicked} {grouped[1]}")
store.choose("off")
holder.follow(store.data)
changed, again = item.build(), item.build()
after = {command: n for n, command in item.commands.items()}
check("bus", changed and not again and item.revision == 2 and after["on"] not in number.values() and after["quit"] == number["quit"],
      f"revision {item.revision}")
replies.append(("(u(ia{sv}av))", item.answer("GetLayout", [0, -1, []])[0]))
for interface, kinds in (tray_linux.ITEM, {"Category": "s", "Id": "s", "Title": "s", "Status": "s", "WindowId": "i", "IconName": "s", "IconThemePath": "s",
                          "IconPixmap": "a(iiay)", "OverlayIconName": "s", "AttentionIconName": "s", "ToolTip": "(sa(iiay)ss)",
                          "ItemIsMenu": "b", "Menu": "o"}), (tray_linux.MENU, {"Version": "u", "TextDirection": "s", "Status": "s", "IconThemePath": "as"}):
    declared = tray_linux.INTERFACES.split(f'name="{interface}"')[1].split("</interface>")[0]
    missing = [name for name, kind in kinds.items() if item.property(interface, name) is None or f'name="{name}" type="{kind}"' not in declared]
    check("bus", not missing and declared.count("<property") == len(kinds), f"{interface}: {missing or 'every property'}")
    replies += [(kind, item.property(interface, name)) for name, kind in kinds.items()]
if sys.platform.startswith("linux"):
    glib = tray_linux._glib()
    unread = [f"{kind}: {text}" for kind, text in replies if not glib.g_variant_parse(kind.encode(), text.encode(), None, None, None)]
    check("bus", not unread, f"GLib reads {len(replies) - len(unread)} of {len(replies)}; not: {unread[:3]}")

if sys.platform == "win32":
    from v4.service import tray_windows
    icon = tray_windows.Icon.__new__(tray_windows.Icon)  # the menu only: no window, no icon
    icon.user = tray_windows._libraries()[0]
    user, commands = icon.user, {}
    user.GetMenuStringW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_uint]
    user.GetMenuItemCount.argtypes, user.GetSubMenu.argtypes = [ctypes.c_void_p], [ctypes.c_void_p, ctypes.c_int]
    user.GetSubMenu.restype = ctypes.c_void_p
    user.GetMenuState.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]
    store.show("Red")
    holder.follow(store.data)
    menu = icon._build(holder.menu(), commands)

    def lines(menu):
        found = []
        for place in range(user.GetMenuItemCount(menu)):
            text = ctypes.create_unicode_buffer(100)
            user.GetMenuStringW(menu, place, text, 100, 0x400)  # MF_BYPOSITION
            found.append((text.value, bool(user.GetMenuState(menu, place, 0x400) & 8)))  # MF_CHECKED
        return found
    top, inside = lines(menu), lines(user.GetSubMenu(menu, 2))
    check("windows", [text for text, _ in top] == ["Open V4 Lighting", "", "Profile", "Turn the lights off", "Start the screen saver", "", "Quit V4 Lighting"]
          and inside == [("Tom's_B\\W && co", False), ("", False), ("Red", True)] and sorted(commands.values()) == sorted(["open", "off", "saver", "quit", "show:Red", f"show:{ODD}"]),
          f"{inside}")
    user.DestroyMenu(menu)

# The window
from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402
from v4.window import app  # noqa: E402

screens = [(0, 0, 1920, 1040), (-1280, 0, 1280, 984)]


def at(x, y, width=1200, height=800):
    return app.placed({"x": x, "y": y, "width": width, "height": height}, screens)


cases = {(100, 100): (100, 100, 1200, 800), (-1200, 60, 900, 600): (-1200, 60, 900, 600),  # on either screen
         (1850, 100): None, (100, 1100): None, (3000, 100): None, (100, -200): None,  # nothing to take hold of
         (100, 0): (100, app.BAR, 1200, 800), (10, 40, 4000, 3000): (10, 40, 1920, 1040 - app.BAR), (10, 40, 5, 5): (10, 40, *app.SMALLEST),
         (10, 40, "wide"): None}
wrong = [f"{case} gave {at(*case)}" for case, expected in cases.items() if at(*case) != expected]
wrong += [f"{saved} gave a place" for saved in ({}, None) if app.placed(saved, screens) is not None]
check("place", not wrong, "; ".join(wrong) or f"{len(cases) + 2} saved places")
application = QGuiApplication.instance() or QGuiApplication(["check"])
screen = application.primaryScreen().availableGeometry()
folder = Path(os.environ["V4_DATA"])
(folder / "window.json").write_text("not a place", encoding="utf-8")


def view():
    made = QQuickView()
    made.setMinimumSize(made.size().__class__(*app.SMALLEST))
    made.resize(*app.SMALLEST)
    return made


first = view()
place = app.Place(first, folder)
place.show()
where = QRect(screen.x() + 5, screen.y() + app.BAR, *app.SMALLEST)
first.setGeometry(where)
application.processEvents()
place.note()
place.save()
first.close()
second = view()
app.Place(second, folder).show()
application.processEvents()
check("place", second.geometry() == where, f"{second.geometry().getRect()}")
second.setWindowStates(Qt.WindowMinimized)
application.processEvents()
app.front(second)
application.processEvents()
check("place", not second.windowStates() & Qt.WindowMinimized and second.isVisible(), str(second.windowStates()))
second.close()

print(f"\nTray check: {'PASS' if all(results) else 'FAIL'}, {sum(map(bool, results))} of {len(results)}")
sys.stdout.flush()
TMP.cleanup()
os._exit(not all(results))
