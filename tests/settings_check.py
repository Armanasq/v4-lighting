"""The Settings page: every section off screen at the usual and the smallest size and with the keyboard, and what it does with all settings
at once: export, import, a file that is refused, the default settings, and the problem report. No service is started, no device is touched,
nothing is opened outside the window.

    python tests/settings_check.py          V4_SHOTS=/some/folder also saves screenshots

Known answers: an exported file holds what looks.json holds. A file that is refused changes nothing. Import and the default settings first put a
copy of what was there into backups/, and one Undo brings it back. What the user agreed to for this computer's hardware stays as it is.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"settings-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"),
                  QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from v4.core import ipc  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtCore, QtGui, QtTest  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.system import desktop  # noqa: E402
from v4.window import app  # noqa: E402
from v4.window import settings as page  # noqa: E402

catalog.connected = lambda: []
login, opened = [False], []
desktop.starts_at_login = lambda: login[0]  # never the sign-in entry of the computer that runs this
desktop.start_at_login = lambda on: login.__setitem__(0, on)
page.QDesktopServices.openUrl = lambda url: opened.append(url.toString()) or True
problems = []
QtCore.qInstallMessageHandler(lambda kind, where, text: problems.append(text) if kind != QtCore.QtMsgType.QtDebugMsg and ".qml" in text else None)
QtGui.QAccessible.setActive(True)
application = app.application()
view, bridge = app.window()
O = next(child for child in bridge.children() if type(child).__name__ == "Settings")
O.focus = lambda: None, lambda: {"firefox", "Blender"}  # not the windows of this computer
store = bridge.store


def spin(seconds=.25, until=None):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        bridge.tick()
        application.processEvents()
        if until and until():
            return True
        time.sleep(.02)
    return False


def controls():
    """{name: (rectangle in the window, interface)} of what is visible, as a screen reader gets it."""
    found, corner = {}, view.mapToGlobal(QtCore.QPoint(0, 0))
    waiting = [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                found.setdefault(child.text(QtGui.QAccessible.Name), (child.rect().translated(-corner), child))
                waiting.append(child)
    return found


def key(name):
    QtTest.QTest.keyClick(view, getattr(QtCore.Qt, "Key_" + name))
    spin(.08)


def focused():
    return next((name for name, (_, face) in controls().items() if face.state().focused and name), "")


def reach(name):
    """Tab to a control, as a user without a mouse does."""
    for _ in range(60):
        if focused() == name:
            return
        key("Tab")
    raise AssertionError(f"Tab does not reach {name!r}: {sorted(controls())}")


def press(name, way="Space"):
    reach(name)
    key(way)


def click(name):
    at = controls()[name][0].center()
    QtTest.QTest.mouseClick(view, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, at)
    spin()


def shot(name):
    if os.environ.get("V4_SHOTS"):
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/{name}.png")


def cut_off(item):
    if not item.isVisible():
        return
    if item.property("truncated"):
        yield item.property("text")
    for child in item.childItems():
        yield from cut_off(child)


def saved():
    return json.loads(store.path.read_text(encoding="utf-8"))


def copies():
    return [json.loads(path.read_text(encoding="utf-8")) for _, path in store.backups()]


def meant(data):
    """Without what every edit changes."""
    return {**{k: v for k, v in data.items() if k != "revision"}, "showing": {**data["showing"], "at": 0}}


def url(path):
    return QtCore.QUrl.fromLocalFile(str(path))


view.show()
view.requestActivate()
view.rootObject().setProperty("place", "settings")
spin(1)

# Every section, at both sizes
SECTIONS = ("General", "Lights", "Apps", "Shortcuts", "Backup", "About")
with store.edit("A rule, and drivers that have settings of their own") as data:
    data["rules"]["firefox"] = {"look": data["looks"][0]["name"]}
    data.setdefault("lights", {}).update(chroma={}, steelseries={})  # their owner sees them, so that they are laid out here too
bridge._apply()
for size in ((1440, 900), (820, 520)):
    view.resize(*size)
    spin(.3)
    for name in SECTIONS:
        click(name)
        assert O.section == name.lower(), (size, name, O.section)
        shot(f"settings-{name.lower()}-{size[0]}")
        short = list(cut_off(view.contentItem()))
        assert not [text for text in short if text in SECTIONS or len(text) > 40], (size, name, short)
    assert not problems, (size, problems[:3])
click("Lights")
assert ("Synapse / Chroma Studio" in controls()) == (sys.platform == "win32"), sorted(controls())
click("About")
assert "Version " + page.__version__ in controls(), sorted(controls())
assert any(name.startswith("This app sends messages to your devices") and "without any warranty" in name for name in controls()), sorted(controls())
shot("settings-about")

# With the keyboard: Tab reaches, Return and Space work
view.resize(1440, 900)
spin()
click("General")
view.rootObject().forceActiveFocus()
press("General", "Return")
press("Show an icon in the notification area", "Space")
assert saved()["app"]["tray"] is False, saved()["app"]
key("Return")
assert saved()["app"]["tray"] is True, saved()["app"]
press("Light everything when I sign in", "Return")
assert login[0] is True
press("Lights", "Return")
press("15 min")
assert saved()["app"]["idle_minutes"] == 15
shot("settings-focus")

# Export
click("Backup")
mine = TMP / "mine.json"
O.exportTo(url(mine))
assert json.loads(mine.read_text(encoding="utf-8")) == saved(), bridge.note
before_export = store.path.read_bytes()
O.exportTo(url(store.path))
assert store.path.read_bytes() == before_export and "Could not save" in bridge.note, bridge.note

# A file that is refused changes nothing
exported = json.loads(mine.read_text(encoding="utf-8"))
broken = json.loads(mine.read_text(encoding="utf-8"))
broken["looks"][0]["layers"] = [{"pattern": 5}]
for name, content, said in (("no.json", "not JSON", "not a settings file"), ("list.json", "[1]", "not a settings file"),
                            ("profiles.json", json.dumps({"version": 1, "looks": exported["looks"][:1]}), "profiles only"),
                            ("broken.json", json.dumps(broken), "damaged"), ("newer.json", json.dumps({**exported, "version": 99}), "newer"),
                            ("missing.json", None, "Could not import")):
    if content is not None:
        (TMP / name).write_text(content, encoding="utf-8")
    before = store.path.read_bytes()
    assert O.readFile(url(TMP / name)) == "" and said in bridge.note, (name, bridge.note)
    O.takeFile()
    assert store.path.read_bytes() == before, name

# Import: everything is replaced, after a copy, and one Undo brings it back
with store.edit("Change much") as data:
    data["app"].update(idle_minutes=60, tray=False)
    data["rules"]["blender"] = {"look": data["looks"][1]["name"]}
    data["looks"][0]["tempo"] = 2.
    data["looks"].append({**data["looks"][0], "name": "Only here"})
    data.setdefault("lights", {}).update(untried={"on": ["1234:5678"]}, stores={"on": ["1234:5678"]})
    data["seen"] = ["1234:5678"]
bridge._apply()
there = saved()
question = O.readFile(url(mine))
assert "mine.json" in question and f"{len(exported['looks'])} profiles" in question, question
assert saved() == there  # only asked so far
O.takeFile()
now = saved()
assert bridge.note == "Imported" and now["app"] == exported["app"] and now["rules"] == exported["rules"], (bridge.note, now["app"])
assert [look["name"] for look in now["looks"]] == [look["name"] for look in exported["looks"]]
assert now["looks"][0]["tempo"] == exported["looks"][0]["tempo"] and now["looks"][0]["default"]["tempo"] == now["looks"][0]["tempo"], now["looks"][0]
assert now["lights"]["untried"] == now["lights"]["stores"] == {"on": ["1234:5678"]} and now["seen"] == ["1234:5678"], (now["lights"], now.get("seen"))
assert any(meant(one) == meant(there) for one in copies()), "no copy of what was there"
bridge.undo()
assert meant(saved()) == meant(there), "Undo does not bring it all back"
assert O.readFile(url(mine))
O.found = None
before = store.path.read_bytes()
O.takeFile()
assert store.path.read_bytes() == before

# Without a copy nothing is changed
kept, store.back_up = store.back_up, lambda at_least=0: None
with store.edit("Something that no copy holds") as data:
    data["app"]["idle_minutes"] = 45
before = store.path.read_bytes()
O.restoreDefaults()
assert store.path.read_bytes() == before and "No backup" in bridge.note, bridge.note
store.back_up = kept

# The default settings, after a question. Cancel has the keyboard, so Return alone changes nothing, and Escape only closes the question
click("Backup")
press("Restore defaults", "Return")
shot("settings-question")
assert focused() == "Cancel", focused()
key("Return")
assert store.path.read_bytes() == before and "Cancel" not in controls()
press("Restore defaults")
key("Escape")
assert "Cancel" not in controls() and view.rootObject().property("place") == "settings", view.rootObject().property("place")
there = saved()
press("Restore defaults")
press("Restore")
now = saved()
assert now["app"]["idle_minutes"] == 0 and now["app"]["tray"] is True and "battery" not in now["app"] and now["change"] == {"spread": True, "speed": 1000}, now["app"]
assert now["looks"] == there["looks"] and now["rules"] == there["rules"] and now["desk"] == there["desk"] and now["lights"] == there["lights"]
assert any(meant(one) == meant(there) for one in copies())
bridge.undo()
assert meant(saved()) == meant(there)

# A backup of the app, after a question
index = next(n for n, (_, path) in enumerate(store.backups()) if json.loads(path.read_text(encoding="utf-8"))["app"]["idle_minutes"] != saved()["app"]["idle_minutes"])
wanted = copies()[index]["app"]
O.restore(index)
assert saved()["app"] == wanted

# About: the texts that came with the app, and links only when clicked
assert not opened
assert "GNU GENERAL PUBLIC LICENSE" in O.document("license")
notices = O.document("notices")
assert "Lucide (https://lucide.dev)" in notices and "](" not in notices and "|" not in notices, notices
click("About")
press("Read the license", "Return")
spin(.4)
shot("settings-license")
assert "Close" in controls()
key("Escape")
assert "Close" not in controls() and view.rootObject().property("place") == "settings"
for name in ("Report a problem", "Report a device", "Documentation", "Releases", "Project page"):
    click(name)
assert len(opened) == 5 and all(one.startswith(page.PROJECT) for one in opened), opened
click("Backup")
click("Open folder")
assert opened[-1] == url(store.folder).toString(), opened[-1]

# The problem report: the app's own --diagnose, here stood in for
page.ipc.command = lambda *arguments: [sys.executable, "-c", f"print('report of', {arguments[0]!r})"]
click("About")
click("Copy report")
assert spin(20, lambda: "copied" in bridge.note), bridge.note
assert application.clipboard().text() == "report of --diagnose", application.clipboard().text()

assert not problems, problems[:3]
view.setSource(QtCore.QUrl())
print("PASS settings")
