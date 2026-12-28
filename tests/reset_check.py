"""A profile can be reset to the effects and tempo it had before its first change, and one that came with the app to how it came, whatever is
remembered of it: one changed before the app remembered that has nothing, or a later state. The colors of Ice Blue and Ember are those of samples.py.

    python tests/reset_check.py
"""
import copy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.core import looks, regions  # noqa: E402
from v4.core.store import Store  # noqa: E402
from v4.engine import samples  # noqa: E402

with tempfile.TemporaryDirectory() as folder:
    store = Store(Path(folder))
    name = store.data["looks"][0]["name"]
    look = lambda name=name: looks.find(store.data, name)
    start = copy.deepcopy(look()["layers"])

    def change(text, action):
        with store.edit(text) as data:
            action(data, looks.find(data, name))

    change("favorite", lambda data, one: one.update(favorite=True))
    assert "default" not in look() and not looks.changed(look()), "a favorite is no change of the effects"
    change("one color", lambda data, one: one.update(layers=[{"id": 1, "pattern": "sync", "colors": [0xFF0000]}]))
    change("tempo", lambda data, one: one.update(tempo=2.))
    assert looks.changed(look())
    assert look()["default"] == {"layers": start, "tempo": 1.}, "the second change must not move the default"
    with store.edit("copy") as data:
        other = looks.duplicate(data, name)
    assert "default" not in look(other), "a copy is reset to how it was made"
    assert "default" not in looks.exported(store.data, [name])["looks"][0]

    change("reset", lambda data, one: looks.reset(data, name))
    assert look()["layers"] == start and look()["tempo"] == 1. and not looks.changed(look())
    assert look()["favorite"] is True, "a reset leaves the favorite"
    store.undo()
    assert looks.changed(look()) and look()["tempo"] == 2., "undo brings the changes back"
    assert Store(Path(folder)).data["looks"][0]["default"] == look()["default"], "kept on disk"

    # A new name for a region is no change to reset, and what a changed look goes back to is renamed with it.
    def area(data):
        data["regions"]["Old"] = {"on": "desk", "shape": "box", "x": 0, "y": 0, "width": 100, "depth": 100, "angle": 0}
        data["looks"].append({"name": "In a region", "layers": [{"id": 1, "pattern": "sync", "lights": [{"region": "Old"}]}]})

    with store.edit("region") as data:
        area(data)
    with store.edit("rename") as data:
        regions.rename(data, "Old", "New")
    one = look("In a region")
    assert one["layers"][0]["lights"] == [{"region": "New"}] and not looks.changed(one), one
    with store.edit("change") as data:
        looks.find(data, "In a region")["layers"][0]["colors"] = [0x00FF00]
    with store.edit("rename again") as data:
        regions.rename(data, "New", "Third")
    assert look("In a region")["default"]["layers"][0]["lights"] == [{"region": "Third"}]

    came = {one["name"]: copy.deepcopy(one["layers"]) for one in Store(Path(tempfile.mkdtemp(dir=folder))).data["looks"]}  # a new installation
    assert len(came) == 7 and all(came[n][0]["colors"] == next(s["look"]["colors"] for s in samples.SAMPLES if s["name"] == n) for n in ("Ice Blue", "Ember"))
    red = [{"id": 1, "pattern": "wave"}, {"id": 2, "pattern": "sync", "colors": [0xFF0000], "on": False}]
    for name in came:
        for kept in ({}, {"default": {"layers": red[1:], "tempo": .5}}):  # nothing is remembered, or something that is not how it came
            change("before", lambda data, one: (one.pop("default", None), one.update(layers=copy.deepcopy(red), tempo=1.5)))
            store.data["looks"][:] = [{**{key: value for key, value in one.items() if key != "default"}, **kept} if one["name"] == name else one for one in store.data["looks"]]
            assert looks.changed(look(name)), f"{name} can't be reset, remembered: {kept}"
            change("reset", lambda data, one: looks.reset(data, name))
            assert look(name)["layers"] == came[name] and look(name)["tempo"] == 1. and not looks.changed(look(name)), look(name)
    with store.edit("copy") as data:  # a copy is the user's own: it goes back to how it was made
        looks.find(data, "Ice Blue")["layers"] = copy.deepcopy(red)
        name = looks.duplicate(data, "Ice Blue")
    assert not looks.changed(look(name))
    change("own", lambda data, one: one.update(tempo=2.))
    change("reset", lambda data, one: looks.reset(data, name))
    assert look(name)["layers"] == red and look(name)["tempo"] == 1.

print("PASS reset")
