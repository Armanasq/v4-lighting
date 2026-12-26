"""Which Razer devices are lit through Chroma, and what is said about the others. No service is asked, and nothing is written
to the registry.

    python tests/chroma_devices_check.py
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.core.scene import BLACKWIDOW_V4, GOLIATHUS  # noqa: E402
from v4.devices import detect  # noqa: E402
from v4.devices.backends import chroma  # noqa: E402
from v4.system import chroma_connect  # noqa: E402

there = [("1532:0287", "Razer BlackWidow V4", "Keyboard"), ("1532:028d", "Razer BlackWidow V4 Tenkeyless", "Keyboard"),
         ("1532:0c02", "Razer Goliathus Extended Chroma", "Mousepad"), ("1532:0c04", "Razer Firefly V2", "Mousepad")]
chroma.detect.search = lambda: [detect.Found(id, "", name, kind, "USB") for id, name, kind in there]
chroma.control_problem = lambda: ""
chroma.Session = lambda: types.SimpleNamespace(port=1, lights=0, dead=False)


def find(**options):
    why = {}
    chroma._session = None
    found = chroma.find(set(), {**options, "why": why})
    return {light.device.id: light for light in found}, {id: str(problem) for id, problem in why.items()}


lights, why = find()
assert set(lights) == {"1532:0287", "1532:0c02", "1532:0c04"}, lights  # the pad with a channel of its own besides the Goliathus
assert lights["1532:0c04"].path == "/mousepad" and lights["1532:0c02"].path == "/chromalink"
assert why == {"1532:028d": "Shows the same as the BlackWidow V4, as Razer Chroma lights all of a kind alike"}, why
assert lights["1532:0c02"].same({}) and not lights["1532:0c02"].same({"link": False})
assert lights["1532:0c04"].same({"link": False})

lights, why = find(link=False)
assert set(lights) == {"1532:0287", "1532:0c04"} and "Chroma Link" in why["1532:0c02"], why

# A keyboard without a number pad is drawn without one; one of which the name does not say it, as before.
full = chroma._keyboard("1532:0228", "Razer BlackWidow Elite")
assert len({led.column for led in full.leds} & {18, 19, 20, 21}) == 4
for name in ("Razer BlackWidow V3 Tenkeyless", "Razer Huntsman V2 TKL", "Razer Huntsman Mini", "Razer BlackWidow V4 75%", "Razer Reclusa X Mini 65%"):
    small = chroma._keyboard("1532:0001", name)
    assert (small.rows, small.columns) == (6, 22) and max(led.column for led in small.leds) == 17, name
    assert small.width < full.width and all(0 < led.points[0][0] < small.width for led in small.leds), name
assert chroma._keyboard(BLACKWIDOW_V4.id, "BlackWidow V4").name == BLACKWIDOW_V4.name and GOLIATHUS.id == "1532:0c02"


# The switches of Chroma Connect are only read.
class Key:
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


def written(*_, **__):
    raise AssertionError("the registry was written")


switches = {chroma_connect.APPS_KEY: 1, chroma_connect.APP_KEY: 0}
sys.modules["winreg"] = types.SimpleNamespace(HKEY_LOCAL_MACHINE=0, KEY_QUERY_VALUE=1, KEY_WOW64_32KEY=2, KEY_SET_VALUE=4, REG_DWORD=4,
                                              OpenKey=lambda root, path, access=0: Key(path), SetValueEx=written,
                                              QueryValueEx=lambda key, name: (switches[key.path], 4))
chroma_connect.sys = types.SimpleNamespace(platform="win32")
for reclaim in (False, True):
    assert "Connect" in chroma_connect.control_problem(), reclaim
switches[chroma_connect.APP_KEY] = 1
assert chroma_connect.control_problem() == ""

print("PASS chroma devices")
