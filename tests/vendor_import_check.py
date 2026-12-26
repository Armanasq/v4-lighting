"""Imports of vendor profiles: only what is found on this computer, any Razer device by its kind, and a file that is damaged
or too large fails with a sentence and nothing else. Made-up files and devices.

    python tests/vendor_import_check.py
"""
import contextlib
import copy
import json
import os
import random
import sys
import tempfile
from pathlib import Path

work = Path(tempfile.mkdtemp(prefix="v4-import-"))
os.environ.update(V4_INSTANCE=f"import-check-{os.getpid()}", V4_DATA=str(work))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.core import looks, settings, vendor_profiles as vendors  # noqa: E402


class Store:
    """As core/store.py for this: what was changed is checked as it is when saved."""
    def __init__(self):
        self.data, _ = looks.clean({"version": 1, "looks": [{"name": "Own", "layers": [{"pattern": "sync", "colors": [0]}]}]})

    @contextlib.contextmanager
    def edit(self, text):
        yield self.data
        _, problems = looks.clean(json.loads(json.dumps(self.data)))
        assert not problems, problems


# Only what is found here
settings.FOLDER = work  # no export lies there
vendors.GG_INSTALL = work / "no GG"
vendors.is_titan = vendors.has_mouse = lambda: False
store = Store()
assert vendors.import_local(store) == (([], [], []), []) and len(store.data["looks"]) == 1
vendors.has_mouse = lambda: True
added = vendors.import_local(store)[0][0]
assert added and all(name.startswith("Mouse ") for name in added), added
vendors.is_titan = lambda: True
added = vendors.import_local(Store())[0][0]
assert vendors.AURORA in added and "Rainbow Rings" in added, added

# Any Razer device, by its kind and grid
led = lambda row, col, scan=None: {"row": row, "col": col, **({"inputType": "kbd", "inputData": f"[{scan},0]"} if scan else {})}


def export(*devices, **layer):
    colors = {"colorStops": [{"Stop": 0, "Color": 255}, {"Stop": 100, "Color": 65280}], "duration": 4000}
    return {"profiles": [{"id": "one", "title": "01 - Mine", "layers": [
        {"name": "wave", "regions": [{"params": colors, "devices": [{"productId": pid, "leds": leds} for pid, leds in devices]}], **layer}]}]}


def read(content):
    path = work / "export.ChromaEffects"
    path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
    return vendors.razer_profiles(path)


def cells(found):
    return {entry["device"]: entry["cells"] for layer in found[0]["layers"] for entry in layer["lights"]}


found, skipped = read(export((0x0228, [led(0, 1, 30), led(7, 25)]),       # BlackWidow Elite: the key A, and a light bar it has not
                             (0x0099, [led(2, 3), led(30, 30)]),           # Basilisk V3
                             (0x0c04, [led(0, 4), led(0, 40)]),            # Firefly V2
                             (0x0c06, [led(3, 3)]),                        # Goliathus 3XL: one color
                             (0x9999, [led(1, 1)])))                       # nobody knows it
assert not skipped, skipped
assert cells(found) == {"1532:0228": [[3, 2]], "1532:0099": [[2, 3]], "1532:0c04": [[0, 4]], "1532:0c06": [[0, 0]]}, cells(found)
assert found[0]["name"] == "Mine (all)", found[0]["name"]
found, _ = read(export((0x0099, [led(2, 3)])))
assert (found[0]["name"], found[0]["category"]) == ("Mine (mouse)", vendors.MOUSE)
store = Store()
(added, _, _), skipped = vendors.import_chroma(store, work / "export.ChromaEffects")
assert added == ["Mine (mouse)"] and not skipped

# Damaged and huge files
good = export((0x0287, [led(1, 1, 16)]), (0x0c02, [led(0, 0)]))
assert read(good)[0][0]["name"] == "Mine (keyboard and pad)"


def refused(content):
    """The sentence that the user gets."""
    path = work / "export.ChromaEffects"
    path.write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())
    try:
        vendors.import_chroma(Store(), path)
    except ValueError as error:
        assert str(error) and "Traceback" not in str(error)
        return str(error)
    raise AssertionError(f"taken over: {content!r:.200}")


for content in (b"", b"PK\3\4\0\0", b"\xff\xfe\0", [], {}, {"profiles": 5}, {"profiles": []}, {"profiles": [1]}, {"profiles": [None, {}]},
                b"[" * 100_000, {"profiles": [{}] * 101}, export((0x0c02, [led(0, 0)]), name="reactive"), export(),
                export((0x9999, [led(0, 0)])), export((0x0c02, [led(0, 0)]), regions=[{"params": 1, "devices": [1]}])):
    refused(content)
try:
    vendors.import_chroma(Store(), work / "not there.ChromaEffects")
    raise AssertionError("a missing file was read")
except ValueError as error:
    assert "could not be read" in str(error), error
vendors.MOST_BYTES = 1000
assert "too large" in refused(b" " * 1001)
vendors.MOST_BYTES = 16_000_000

# Whatever is put in any place, nothing but a ValueError comes out.
chance, odd = random.Random(1), (None, True, -1, 10**400, 1e308, float("nan"), float("inf"), "", "x" * 10_000, "\n\0", [], [None], {}, {"a": 1})


def places(value, path=()):
    for key, part in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        yield value, key
        yield from places(part, (*path, key))


tried = 0
for _ in range(3000):
    content = json.loads(json.dumps(good))
    for _ in range(chance.randint(1, 3)):
        at = list(places(content))
        if not at:
            break
        holder, key = chance.choice(at)
        if chance.random() < .2:
            del holder[key]
        else:
            holder[key] = copy.deepcopy(chance.choice(odd))
    (work / "export.ChromaEffects").write_text(json.dumps(content), encoding="utf-8")
    try:
        vendors.import_chroma(Store(), work / "export.ChromaEffects")
        tried += 1
    except ValueError:
        pass
assert tried, "no changed file was still good"

print("PASS vendor import")
