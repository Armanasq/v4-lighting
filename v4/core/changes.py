"""What changed between two versions of some JSON data, as a list that can be done and undone.

A change is {"at": [keys and indexes to it]} with one of
  "old" and "new"           a value. One of them is missing if the key was added or removed
  "cut", "old" and "new"    a run of list items from index `cut` that became another run
  "order"                   the same list items in another order: the old index of each
"""
import copy


class Conflict(Exception):
    """The data is not what the change was made on."""


def between(old, new, at=()):
    """The changes that turn `old` into `new`."""
    if type(old) is type(new) and old == new:
        return []
    if isinstance(old, dict) and isinstance(new, dict):
        found = []
        for key in [*old, *(key for key in new if key not in old)]:
            if key in old and key in new:
                found += between(old[key], new[key], (*at, key))
            else:
                found.append({"at": [*at, key], **({"old": old[key]} if key in old else {"new": new[key]})})
        return found
    if isinstance(old, list) and isinstance(new, list) and at:
        return _between_lists(old, new, at)
    return [{"at": list(at), "old": old, "new": new}]


def _between_lists(old, new, at):
    different = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
    if len(old) == len(new):
        if len(different) == 1:
            return between(old[different[0]], new[different[0]], (*at, different[0]))
        left = list(range(len(old)))
        order = []
        for item in new:
            place = next((i for i in left if old[i] == item), None)
            if place is None:
                break
            left.remove(place)
            order.append(place)
        else:
            return [{"at": list(at), "order": order}]
    shorter = min(len(old), len(new))
    start = different[0] if different else shorter
    end = 0
    while end < shorter - start and old[-1 - end] == new[-1 - end]:
        end += 1
    return [{"at": list(at), "cut": start, "old": old[start:len(old) - end], "new": new[start:len(new) - end]}]


def reverse(changes):
    result = []
    for change in reversed(changes):
        back = {key: value for key, value in change.items() if key not in ("old", "new", "order")}
        back.update({other: change[key] for key, other in (("new", "old"), ("old", "new")) if key in change})
        if "order" in change:
            back["order"] = sorted(range(len(change["order"])), key=change["order"].__getitem__)
        result.append(back)
    return result


def merge(first, then):
    """Both one after the other. Repeated changes of the same values, as while dragging a slider, stay one."""
    later = {tuple(c["at"]): c for c in then}
    if any("cut" in c or "order" in c for c in first + then) or not later.keys() <= {tuple(c["at"]) for c in first}:
        return first + then
    result = [{key: value for key, value in (("at", a["at"]), ("old", a.get("old")), ("new", b.get("new")))
               if key == "at" or key in (a if key == "old" else b)} for a in first for b in (later.get(tuple(a["at"]), a),)]
    return [c for c in result if len(c) == 2 or c.get("old") != c.get("new")]


def apply(data, changes):
    """Carry the changes out on `data`. Raises Conflict, which can leave them half done, so use a copy."""
    for change in changes:
        *path, last = change["at"]
        try:
            holder = data
            for key in path:
                holder = holder[key]
            if "order" in change:
                items = holder[last]
                if len(items) != len(change["order"]):
                    raise Conflict
                holder[last] = [items[i] for i in change["order"]]
            elif "cut" in change:
                start, end = change["cut"], change["cut"] + len(change["old"])
                if holder[last][start:end] != change["old"]:
                    raise Conflict
                holder[last][start:end] = copy.deepcopy(change["new"])
            else:
                if holder[last] != change["old"] if "old" in change else last in holder:
                    raise Conflict
                if "new" in change:
                    holder[last] = copy.deepcopy(change["new"])
                else:
                    del holder[last]
        except (KeyError, IndexError, TypeError) as error:
            raise Conflict from error
