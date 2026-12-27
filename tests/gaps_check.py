#!/usr/bin/env python3
"""Three things that once were left open, with no device and no window:

  again     a light is sent anew, or found anew, when another lighting program that ran beside it closes
  shared    on Windows the changes of a light that wears out count for all users of the computer
  labels    the typing keys are labelled as the user's layout types, but Russian or Persian ones stay Latin
"""
import os
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

TMP = Path(tempfile.mkdtemp())
os.environ.update(V4_INSTANCE=f"gaps-{os.getpid()}", V4_DATA=str(TMP / "data"), LOCALAPPDATA=str(TMP / "one"), XDG_CONFIG_HOME=str(TMP / "one"),
                  V4_SHARED=str(TMP / "shared"), USERNAME="one")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from v4.core.layout import NAMES, TYPING  # noqa: E402
from v4.devices import hub, wear  # noqa: E402

rival = [""]
hub.beside = lambda id: rival[0]
sent, asked = [], []
plain = SimpleNamespace(refused=lambda: None, device=SimpleNamespace(name="plain"))
keeper = SimpleNamespace(refused=lambda: None, again=lambda: sent.append(1), device=SimpleNamespace(name="keeper"))
workers = {name: SimpleNamespace(id=name, by="b", light=light, leaving=False, beside="") for name, light in (("plain", plain), ("keeper", keeper))}
fake = SimpleNamespace(changed=threading.Condition(), workers=workers, ask=lambda id, job: (asked.append(id), job(workers[id].light)))
for running in ("", "X is running", "X is running"):
    rival[0] = running
    hub.Hub._give_back(fake, "b")
assert not sent and not any(worker.leaving for worker in workers.values()), "nothing closed yet"
rival[0] = ""
hub.Hub._give_back(fake, "b")
assert sent == [1] and asked == ["keeper"] and not workers["keeper"].leaving and workers["plain"].leaving
print("PASS again")

now = 2_000_000_000.
wear._boot = lambda: (None, 0.)  # here time passes on the clock on the wall alone, as where the system doesn't count the seconds since its start
assert len(wear.changes("m.json", 2, now)) == 2
os.environ.update(USERNAME="two", LOCALAPPDATA=str(TMP / "two"), XDG_CONFIG_HOME=str(TMP / "two"))
assert len(wear.changes("m.json", 0, now + 10)) == 2, "the other user's count"
assert len(wear.changes("m.json", 1, now + 20)) == 3
os.environ.update(USERNAME="one", LOCALAPPDATA=str(TMP / "one"), XDG_CONFIG_HOME=str(TMP / "one"))
assert len(wear.changes("m.json", 0, now + 30)) == 3
assert not wear.changes("m.json", 0, now + 3 * wear.DAY), "old ones are forgotten"
(TMP / "shared/changes/m.json/bad.json").write_text("{", encoding="utf-8")
assert len(wear.changes("m.json", 0, now + 40)) <= 3
del os.environ["V4_SHARED"]
assert wear._everyone("m.json") is None, "a check must not write into the computer's shared folder"
print("PASS shared")

if sys.platform == "win32" or __import__("importlib").util.find_spec("PySide6"):
    from v4.window import keycaps
    scans = {place: scan for scan, place in TYPING.items()}
    german = {scans[NAMES["Y"]]: "Z", scans[NAMES["A"]]: "A", scans[NAMES[";"]]: "\u00d6", scans[NAMES["Q"]]: "\u0636"}

    def map_key(code, how, layout):
        if how == 1:
            return code if code in german else 0
        return ord(german[code])

    found = keycaps._typed(SimpleNamespace(MapVirtualKeyExW=map_key), 0)
    assert found == {NAMES["Y"]: "Z", NAMES["A"]: "A", NAMES[";"]: "\u00d6"}, found
    real = keycaps._printed()
    assert all(len(letter) == 1 and place in TYPING.values() for place, letter in real.items())
    print("PASS labels")
print("Gaps check: PASS")
