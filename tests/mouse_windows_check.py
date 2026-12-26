"""The M99 Pro on Windows: it gets nothing until it is switched on, is asked what it shows before the first color and gets
that back, and gets the setting again after a start, a replug and a new choice. The mouse is made up; nothing is opened.

    python tests/mouse_windows_check.py
"""
import os
import sys
import tempfile
import types
from pathlib import Path

work = Path(tempfile.mkdtemp(prefix="v4-mouse-"))
os.environ.update(V4_INSTANCE=f"mouse-check-{os.getpid()}", V4_DATA=str(work))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class Mouse:
    """Answers the questions of native/holtek_mouse.h and keeps what it is sent."""
    def __init__(self):
        self.effect, self.sent, self.answer, self.deaf = bytes.fromhex("0401ff"), [], None, False
        self.entry = {"path": b"mouse", "interface_number": 2, "release_number": 0x0306, "manufacturer_string": "E-Signal",
                      "product_string": "USB Gaming Mouse"}

    def open_path(self, path):
        pass

    def close(self):
        pass

    def send_feature_report(self, report):
        plain = msi.unscrambled(report[1:])
        assert sum(plain) & 255 == 255, "a report with a wrong sum"
        self.sent.append(plain)
        if plain[0] == 0x80:
            self.answer = (0x80, (3, 6, 0))
        elif plain[0] == 0x8D:
            self.answer = (0x8D, tuple(self.effect))
        elif plain[0] == 0x0D:
            self.effect = plain[1:4]
        return len(report)

    def get_feature_report(self, number, size):
        if self.deaf:
            raise OSError("read error")
        return list(msi.scrambled(*self.answer))

    def write(self, report):
        return len(report)


mouse, plugged = Mouse(), [True]
sys.modules["hid"] = types.SimpleNamespace(enumerate=lambda vendor, product: [mouse.entry] * plugged[0], device=lambda: mouse)

from v4.devices.backends import msi_windows as msi  # noqa: E402

msi.STILL = msi.AGAIN = 0
msi.time.sleep = lambda seconds: None
RED, ID = bytes((255, 0, 0)), msi.ID


def computer(name):
    """One where V4 Lighting never ran."""
    for variable in ("LOCALAPPDATA", "XDG_CONFIG_HOME"):
        os.environ[variable] = str(work / name)
    mouse.__init__()
    msi._sent, msi._later = None, 0.


def look(on=None, known=()):
    why = {}
    found = msi.find(set(known), {"why": why} if on is None else {"why": why, "on": on})
    return found, str(why.get(ID, ""))


def commands():
    """What went out as feature reports since the last call."""
    said, mouse.sent = [plain[0] for plain in mouse.sent], []
    return said


# The scrambling is the one of the captured reports of MSI Center.
assert msi.scrambled(0x0D).hex() == "00272b65ffe82d8676"
for report in [*(one for speeds in msi.MOUSE.values() for one in speeds), msi.MOUSE_COLORS, msi.MOUSE_APPLY]:
    plain = msi.unscrambled(report[1:])
    assert sum(plain) & 255 == 255 and msi.scrambled(plain[0], plain[1:4]) == report, report.hex()
    assert plain[0] != 0x0D or msi.allowed(*plain[1:4]), plain.hex()
assert not msi.allowed(12, 0, 0) and not msi.allowed(3, 5, 0)

computer("new")
found, why = look()
assert not found and why.startswith("Off until you switch it on") and not commands()
(light,), why = look(on=True)
assert not why
light.draw(RED)
said = commands()
assert said[:4] == [0x80, 0x80, 0x8D, 0x8D] and 0x0D in said[4:], said  # asked first, then written
assert msi.secrets.read(msi.BEFORE) == {"version": 1, "effect": "0401ff", "ours": True}
assert mouse.effect != bytes.fromhex("0401ff")
light.draw(RED)
assert not commands(), "the same color must not be sent twice in one run"
assert look()[0], "once lit, it stays on without the switch"

mouse.effect = bytes.fromhex("0400ff")  # another program changes it, then the computer is started again
msi._sent = None
(light,), _ = look(on=True)
light.draw(RED)
said = commands()
assert 0x0D in said and 0x8D not in said, ("sent again after a start, without asking: it could show our own colors", said)
light.again()
light.draw(RED)
assert 0x0D in commands(), "sent again when the user chooses"

plugged[0] = False
light.check = 0
try:
    light.draw(RED)
    raise AssertionError("an unplugged mouse must be reported")
except OSError:
    pass
assert look(on=True) == ([], "")
plugged[0] = True
(light,), _ = look(on=True)
light.draw(RED)
assert 0x0D in commands(), "sent again after it was plugged in again"

assert look(on=False, known={ID}) == ([], "") and not commands(), "not while it is still drawn on"
assert look(on=False) == ([], "")
assert mouse.effect == bytes.fromhex("0401ff"), "switched off, it gets its effect back"
assert commands().count(0x0D) == 1 and msi.secrets.read(msi.BEFORE)["ours"] is False
assert look(on=False) == ([], "") and not commands(), "given back once"

mouse.effect = bytes.fromhex("01ff02")  # set with another program meanwhile
(light,), _ = look(on=True)
light.draw(RED)
assert msi.secrets.read(msi.BEFORE)["effect"] == "01ff02", "asked anew, as it was not ours"

msi.secrets.write(msi.BEFORE, {"version": 1, "effect": "ff0000", "ours": True})  # no effect the makers' programs send
commands()
assert look(on=False) == ([], "") and not commands()

computer("used")  # lit by an earlier version: what it shows is ours, so nothing is asked, and it is on
msi.wear.changes(msi.WRITES, 1)
(light,), why = look()
light.draw(RED)
said = commands()
assert 0x0D in said and 0x8D not in said and not msi.secrets.read(msi.BEFORE), said

computer("deaf")
mouse.deaf = True
(light,), _ = look(on=True)
light.draw(RED)
assert 0x0D in commands(), "a mouse that can't be asked is lit all the same, as the user wants it"
assert look(on=False) == ([], "") and not commands()

computer("other")  # the same chip number is not enough
for key, value in (("release_number", 0x0100), ("product_string", "Gaming Mouse"), ("manufacturer_string", "Holtek")):
    mouse.__init__()
    mouse.entry[key] = value
    assert look(on=True) == ([], ""), key

print("PASS mouse on Windows")
