"""looks.json and its undo history on disk, shared by the window, the service and the command line.

    store = Store()                                     converts profiles.json the first time
    store.refresh()                                     True if another process changed something
    with store.edit("Speed of Ember", drag) as data:    a draft of the newest data: change it in place
        looks.find(data, "Ember")["tempo"] = 2
    store.undo()                                        the text of the step, or None if there is none

`store.data` is for reading only. An edit is checked, saved and one undo step when the block ends. If the
block or the check raises, nothing changes. Edits with the same `drag` value, one per drag, are one step.
Don't put one edit inside another, and use a Store from one thread.

Every edit is written to history.json first and then to looks.json. Whoever gets the lock next completes
an edit that was cut off in between, so both files always fit together.

Copies of looks.json from before are kept in backups/. A damaged looks.json is put aside as looks.broken.json and
the newest copy takes its place; restore() brings back any of them, as one undo step.
"""
import contextlib
import json
import logging
import os
import pickle
import shutil
import time
from contextlib import contextmanager

from . import changes, convert, ipc, looks, settings

STEPS, SPACE = 200, 1_000_000  # undo steps kept, and the most characters they may take
COPIES, APART = 20, 3600  # copies of looks.json kept, and the least seconds between two of them
NEWER = "These presets were saved by a newer V4 Lighting. Update this one to change them."


def _short(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)



def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, RecursionError) as error:
        raise ValueError(str(error)) from error


def stamp(path):
    """Changes with every edit, even with two in one tick of the file system's clock. None without a file."""
    try:
        with open(path, "rb") as file:
            return path.stat().st_mtime_ns, file.read(64)
    except OSError:
        return None


class Store:
    def __init__(self, folder=None):
        if folder is None:
            folder = settings.data()
            try:
                settings.move_in(folder)
            except OSError as error:
                logging.warning("The presets beside the program could not be copied to %s: %s", folder, error)
        self.folder = folder
        self.path, self.history = folder / "looks.json", folder / "history.json"
        self.old, self.selection = folder / "profiles.json", folder / "style.txt"
        if not self.old.exists() and folder != settings.FOLDER and folder == settings.data():
            self.old = settings.CONFIG  # of a version that kept it beside the program
        self.written, self.looked_at = None, -float(APART)  # the history as written last, and when the copies were last counted
        self.data, self.problems, self.stamp = None, [], None
        self.lines, self.rest = {}, ""  # what the file is made of: see _spell()
        self.began = time.time_ns()
        self.steps, self.known = {}, None  # history.json and its stamp. A step is kept as text until it is needed
        if not self.path.exists():
            with contextlib.suppress(OSError):  # on a new system, the user's folder is not there yet. If it can't be, _convert() says so
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            with ipc.held("Looks"):
                if not self.path.exists():
                    self._convert()
        self.refresh()

    # Reading

    def refresh(self):
        """Read the file again if it changed. A damaged one is kept as looks.broken.json, and the last good
        data stays in use. `problems` says what is wrong with the file. One that can't be read stays where it is, see _newest()."""
        now = stamp(self.path)
        if self.data and now == self.stamp:
            return False
        try:
            self.data, self.problems = looks.clean(_read(self.path))
        except (OSError, ValueError) as error:
            self.problems = [str(error)]
            if not self.data:
                self.data = self._copy() or self._converted()[0]
        self.stamp = now
        self._spell(self.data)
        if self.problems:
            if now:
                self._keep()
            logging.warning("Left out or replaced invalid looks: %s", ", ".join(self.problems))
        return True

    def _keep(self):
        """Copy the damaged file. An earlier one that was damaged in another way stays too, with its time in its name."""
        kept = self.path.with_name("looks.broken.json")
        temp = kept.with_name(f"{kept.name}.{os.getpid()}.tmp")
        try:
            shutil.copyfile(self.path, temp)
            if kept.exists() and kept.read_bytes() != temp.read_bytes():
                with contextlib.suppress(OSError):  # another process was faster
                    os.link(kept, kept.with_name(f"looks.broken.{kept.stat().st_mtime_ns}.json"))
            temp.replace(kept)
        except OSError as error:  # no space, or a folder that can't be written to. The lights go on all the same
            temp.unlink(missing_ok=True)
            logging.warning("The damaged looks.json could not be copied: %s", error)

    # Copies

    def backups(self):
        """[(seconds since 1970, file)] of the copies that are kept, the newest first."""
        found = []
        for path in (self.folder / "backups").glob("looks.*.json"):
            with contextlib.suppress(OSError):
                found.append((path.stat().st_mtime, path))
        return sorted(found, reverse=True)

    def _copy(self):
        """The data of the newest copy that can be used, or None."""
        for at, path in self.backups():
            try:
                data = looks.clean(_read(path))[0]
            except (OSError, ValueError):
                continue
            logging.warning("looks.json can't be used. The copy from %s takes its place", time.strftime("%d %b %H:%M", time.localtime(at)))
            self.problems.append("restored from a copy")
            return data
        return None

    def back_up(self, at_least=APART):
        """Copy looks.json as it is now, unless the newest copy is younger than `at_least` seconds. A failure is no reason not to save."""
        try:
            found = self.backups()
            if not self.path.exists() or found and time.time() - found[0][0] < at_least:
                return  # nothing is saved yet, or it was copied lately
            folder = self.folder / "backups"
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.path, folder / f"looks.{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000000:06d}.json")
            for _, old in self.backups()[COPIES:]:
                old.unlink(missing_ok=True)
        except OSError as error:
            logging.warning("No copy of the presets could be made: %s", error)

    def restore(self, path):
        """Put a copy back, as one step that can be undone."""
        found = looks.clean(_read(path))[0]
        self.back_up(0)  # what is there now
        with self.edit("Restore presets from a backup", chosen=True) as data:
            at = data["showing"]["at"]
            data.clear()
            data.update(found)
            data["showing"]["at"] = at

    def _converted(self):
        """What profiles.json holds, or the built-in looks without it. It is only read, never changed."""
        problems = []
        try:
            old, problems = settings.read(self.old)
        except FileNotFoundError:
            old, _ = settings.clean(settings.DEFAULTS)
        except (OSError, ValueError) as error:
            old, _ = settings.clean(settings.DEFAULTS)
            problems = [f"profiles.json: {error}"]
        try:
            selected = self.selection.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            selected = "sync"
        data, before, found = convert.convert(old, selected)
        if problems + found:
            logging.warning("Not taken over from profiles.json: %s", ", ".join(problems + found))
        return data, before, problems + found

    def _convert(self):
        """Without a place to save them, the looks are only shown."""
        data, before, self.problems = self._converted()
        step = changes.between(before, data) if before else []
        self.steps = {"done": [_short({"text": "Apply a profile", "changes": step})] if step else [], "undone": [],
                      "last": [], "revision": data["revision"]}
        problems = self.problems
        try:
            self._write(data)
        except OSError as error:
            logging.warning("The looks can't be saved: %s", error)
        self.problems = problems  # of the old file, for the window to show once

    def _spell(self, data):
        """The text of the file: one look per line, to read and compare. The revision comes first, see stamp().

        Keeps the text and a packed copy of every look, because most stay the same from edit to edit."""
        lines = {}
        for look in data["looks"]:
            found = self.lines.get(look["name"])
            if not found or found[0] is not look:
                line = _short(look)
                found = look, line, pickle.dumps(json.loads(line))
            lines[look["name"]] = found
        self.lines, first = lines, ("version", "revision", "looks")
        self.rest = ",\n".join(f"{_short(key)}:{_short(value)}" for key, value in data.items() if key not in first)
        return '{"version":%d,"revision":%d,\n"looks":[\n%s\n],\n%s}\n' % (
            data["version"], data["revision"], ",\n".join(line for _, line, _ in lines.values()), self.rest)

    def _draft(self):
        """A copy of the data to change. Nothing in it is shared, not even two equal lists."""
        return {"version": self.data["version"], "revision": self.data["revision"],
                "looks": [pickle.loads(packed) for _, _, packed in self.lines.values()], **json.loads("{%s}" % self.rest)}

    # Writing, only while holding the lock

    def _write(self, data, sync=True):
        """Save the data and self.steps, in the order that survives being cut off anywhere. If there is no space, both files stay as they are.

        The history isn't waited for: if a power cut takes it, only the undo steps are gone. Neither is an edit of a drag (`sync`), as
        many a second would make it jump.
        ponytail: a power cut within seconds after a drag can cost the file on XFS or F2FS, not on ext4 or Btrfs, which wait by themselves."""
        if data["version"] > looks.VERSION:
            self.known = None
            raise ValueError(NEWER)
        if time.monotonic() - self.looked_at >= 600 and not self.problems:  # not on every write: a drag writes many times a second
            self.looked_at = time.monotonic()
            self.back_up()
        steps = self.steps
        while len(steps["done"]) > STEPS or len(steps["done"]) > 1 and sum(map(len, steps["done"])) > SPACE:
            del steps["done"][0]
        try:
            text, history = self._spell(data), '{"version":1,"revision":%d,"last":%s,\n"undone":[\n%s\n],\n"done":[\n%s\n]}\n' % (
                steps["revision"], _short(steps["last"]), ",\n".join(steps["undone"]), ",\n".join(steps["done"]))
            new = settings.prepare(self.history, history, False)
            try:
                looks_ = settings.prepare(self.path, text, sync)
            except BaseException:
                new.unlink()
                raise
            before = self.written
            if before is None or stamp(self.history) != self.known:
                try:
                    before = self.history.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    before = None
            settings.replace(new, self.history)
            try:
                settings.replace(looks_, self.path)
            except BaseException:
                with contextlib.suppress(OSError):  # else the save that is reported as failed would be completed later
                    settings.write(self.history, before) if before is not None else self.history.unlink()
                raise
            self.written = history
        except BaseException:  # nothing of it may come with the next edit
            self.known = None
            if self.data:
                self._spell(self.data)
            raise
        self.data, self.problems = data, []
        self.stamp, self.known = stamp(self.path), stamp(self.history)

    def _newest(self):
        """Get the newest data and history, and complete the last edit if its process was stopped half way."""
        self.refresh()
        if self.stamp is None and self.path.exists():
            self.path.open("rb").close()  # raises why nobody could read it: what is in it must not be replaced unseen
            self.stamp = ()
            self.refresh()
        if not self.known or stamp(self.history) != self.known:
            try:
                raw = _read(self.history)
                self.steps = {"revision": int(raw["revision"]), "last": list(raw["last"]),
                              "done": list(map(_short, raw["done"])), "undone": list(map(_short, raw["undone"]))}
            except FileNotFoundError:
                self._forget()
            except (OSError, ValueError, KeyError, TypeError) as error:
                logging.warning("The undo history can't be used: %r", error)
                self._forget()
            self.known, self.written = stamp(self.history), None
        if self.steps["revision"] == self.data["revision"] + 1 and self.data["version"] <= looks.VERSION:
            draft = self._draft()
            try:
                changes.apply(draft, self.steps["last"])
                draft["revision"] += 1
                self._write(looks.clean(draft, self.data)[0])
                logging.info("Completed an interrupted edit")
            except changes.Conflict:
                self._forget()
        elif self.steps["revision"] != self.data["revision"]:
            self._forget()  # someone put another file in place

    def _forget(self):
        with contextlib.suppress(OSError):  # keep the undo steps that are given up, for whoever wants them back
            if self.history.stat().st_size > 100:
                shutil.copyfile(self.history, self.history.with_name("history.broken.json"))
        self.steps = {"done": [], "undone": [], "last": [], "revision": self.data["revision"]}

    def _commit(self, draft, last, chosen, sync=True):
        """Save a checked draft whose undo step is already in self.steps."""
        if chosen:
            draft["showing"]["at"] = time.time()
        draft["revision"] = self.steps["revision"] = self.data["revision"] + 1
        self.steps["last"] = last
        self._write(draft, sync)

    # Editing

    @contextmanager
    def edit(self, text, drag=None, chosen=False):
        """Change the draft this gives. `text` names the step, or makes the name from the finished draft.
        `chosen` says that the user picked what to show, which counts even if it was showing already."""
        with ipc.held("Looks"):
            self._newest()
            draft = self._draft()
            yield draft
            draft, problems = looks.clean(draft, self.data)
            if problems:
                raise ValueError("This can't be saved: " + ", ".join(problems))
            looks.keep_defaults(self.data, draft)
            draft["showing"]["at"], draft["revision"] = self.data["showing"]["at"], self.data["revision"]
            step = changes.between(self.data, draft)
            if step:
                self._remember(step, text(draft) if callable(text) else text, drag, draft)
            if step or chosen:
                self._commit(draft, step, chosen or _shows(step), drag is None)

    def _remember(self, step, text, drag, draft):
        done, last = self.steps["done"], {}
        if drag is not None and done and not self.steps["undone"]:
            last = json.loads(done[-1])
        entry = {"text": text, "changes": step}
        if drag is not None:
            entry["drag"] = drag = f"{drag} {self.began}"  # the window counts its drags from the start again when it is opened again
            if (last.get("drag"), last.get("text")) == (drag, text):
                entry["changes"] = changes.merge(last["changes"], step)
                if len(entry["changes"]) > max(len(step), len(last["changes"])):  # not the same values as before, so it would grow with every move
                    first = self._draft()
                    changes.apply(first, changes.reverse(last["changes"]))
                    entry["changes"] = changes.between(first, draft)
                done.pop()
        self.steps["undone"] = []
        if entry["changes"]:  # none if the slider is back where it was
            done.append(_short(entry))

    def _travel(self, source, target, turn):
        with ipc.held("Looks"):
            self._newest()
            if not self.steps[source]:
                return None
            step = json.loads(self.steps[source][-1])
            draft, way = self._draft(), turn(step["changes"])
            try:
                changes.apply(draft, way)
            except changes.Conflict:
                self._forget()
                self._commit(self._draft(), [], False)
                raise ValueError("There is nothing to go back to, as looks.json was changed outside the app.") from None
            gone = self.steps[source].pop()
            if target:
                self.steps[target].append(gone)
            self._commit(looks.clean(draft, self.data)[0], way, _shows(way))
            return step["text"]

    def undo(self):
        """Take back the last step. Returns its text, or None if there is none left."""
        return self._travel("done", "undone", changes.reverse)

    def redo(self):
        return self._travel("undone", "done", list)

    def withdraw(self):
        """Take back the last step as if it had never been: redo() does not know it."""
        return self._travel("done", None, changes.reverse)

    def waiting(self):
        """The texts of the steps that undo() and redo() would take next, or None."""
        with ipc.held("Looks"):
            self._newest()
            return tuple(json.loads(self.steps[key][-1])["text"] if self.steps[key] else None for key in ("done", "undone"))

    # Choosing

    def show(self, name):
        """Show a look on the desk. Returns its name."""
        same = looks.find(self.data, name) is looks.find(self.data, self.data["showing"]["look"])
        with self.edit("Turn the lights on" if same and self.data["showing"]["off"] else _showing, chosen=True) as data:
            looks.show(data, name)
        return self.data["showing"]["look"]

    def choose(self, what):
        """Carry out --select: a name, one of the old style keys, next, previous or off. Returns what is chosen."""
        if what == "off":
            with self.edit("Turn the lights off", chosen=True) as data:
                data["showing"]["off"] = True
            return "off"
        steps = {"next": 1, **settings.STEPS}
        if what in steps:
            with self.edit(_showing, chosen=True) as data:
                looks.show(data, looks.neighbor(data, steps[what]))
            return self.data["showing"]["look"]
        self.refresh()
        found = looks.find(self.data, what) or next((e for e in self.data["looks"] if e["original"] == what), None)
        if not found:
            raise ValueError(f"there is no look called {what!r}. Looks: "
                             + ", ".join(look["name"] for look in looks.in_order(self.data)))
        return self.show(found["name"])


def _showing(data):
    return "Show " + data["showing"]["look"]


def _shows(step):
    return any(change["at"][0] in ("showing", "devices") for change in step)


def read_looks(path):
    """The looks in a file, also in one from before looks had layers, and the names of the bad ones."""
    raw, problems = _read(path), []
    if isinstance(raw, dict) and isinstance(raw.get("looks"), list):
        data, problems = looks.clean(raw)
        return looks.exported(data, [look["name"] for look in data["looks"]])["looks"], problems
    if isinstance(raw, dict) and raw.get("profiles"):
        old, problems = settings.clean({**settings.DEFAULTS, **raw})
        own = {profile["name"] for profile in old["profiles"]}
        return [look for look in convert.convert(old)[0]["looks"] if look["name"] in own], problems
    raise ValueError("There are no looks in this file.")
