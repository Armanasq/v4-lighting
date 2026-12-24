"""Two pages of the window: saved profiles, and the lights each app gets. `ui` is the App of gui.py."""
import copy
import re
import tkinter as tk
from tkinter import messagebox

from . import focus, settings
from .gui import ACCENT, LINE, MUTED, WARN
from .settings import STYLES, target_name

ROWS, RULES = 8, 5  # what fits on one page


class Profiles:
    def __init__(self, ui):
        self.ui = ui
        self.picked, self.renaming = "", False
        self.search, self.new, self.renamed = tk.StringVar(ui.root), tk.StringVar(ui.root), tk.StringVar(ui.root)
        self.list = None
        self.search.trace_add("write", lambda *_: self.fill())

    def found(self):
        words = self.search.get().casefold().split()
        return [p for p in settings.in_order(self.ui.data)
                if all(word in f"{p['name']} {STYLES[p['style']][1]}".casefold() for word in words)]

    def reveal(self, p):
        """Make this the picked profile and turn the list to it."""
        self.picked, self.renaming = p["name"], False
        if p not in self.found():
            self.search.set("")
        self.ui.turned["profiles"] = self.found().index(p) // ROWS

    def current(self):
        """The style the user has on and its settings, or None while the lights are released."""
        style = self.ui.shown
        return None if style == "off" else (style, self.ui.data[style])

    def in_use(self, p):
        return p["name"] == self.ui.data["profile"] and self.current() == (p["style"], p["settings"])

    def strip(self, parent, p, width, height):
        colors, px = p["settings"].get("colors") or [0], self.ui.px
        view = tk.Canvas(parent, width=px(width), height=px(height), bg=parent["bg"], highlightthickness=px(1),
                         highlightbackground=LINE)
        for i, color in enumerate(colors):
            view.create_rectangle(px(width * i / len(colors)) + px(1), 0, px(width * (i + 1) / len(colors)) + px(1),
                                  px(height) + px(2), fill=f"#{color:06x}", width=0)
        return view

    def show(self):
        ui, px = self.ui, self.ui.px
        card = ui.card("Your profiles")
        card.grid_configure(rowspan=2)
        ui.body.rowconfigure(1, weight=1)
        line = ui.line(card)
        ui.label(line, "Search", 10, MUTED).pack(side="left", padx=(0, px(8)))
        ui.entry(line, self.search, cancel=lambda: self.search.set("")).pack(side="left", fill="x", expand=True)
        self.list = ui.line(card, 8)
        self.fill()
        self.look()
        self.details()

    def fill(self):
        if not self.list or not self.list.winfo_exists():
            return
        for child in self.list.winfo_children():
            child.destroy()
        ui, px, found = self.ui, self.ui.px, self.found()
        if not found:
            text = "No profile matches." if ui.data["profiles"] else "None yet. Adjust a style, then save it here."
            ui.label(self.list, text, 10, MUTED).pack(anchor="w", pady=px(6))
        page, pages = ui.part("profiles", len(found), ROWS)
        for p in found[page * ROWS:(page + 1) * ROWS]:
            line, picked, used = ui.line(self.list), p["name"] == self.picked, self.in_use(p)
            flat = dict(bg=LINE if picked else line["bg"], highlightbackground=LINE if picked else line["bg"], pady=px(3))
            ui.button(line, "★" if p["favorite"] else "☆", lambda p=p: self.star(p), size=11,
                      fg=WARN if p["favorite"] else MUTED, **{**flat, "bg": line["bg"], "highlightbackground": line["bg"],
                                                              "padx": px(4)}).pack(side="left")
            self.strip(line, p, 56, 14).pack(side="left", padx=px(6))
            ui.button(line, "In use" if used else "Apply", lambda p=p: self.apply(p), used, 9, pady=px(3), width=6,
                      padx=px(4)).pack(side="right", pady=px(2))
            ui.button(line, ui.fit(p["name"], 206, bold=True), lambda p=p: self.pick(p), anchor="w",
                      **{**flat, "padx": px(6)}).pack(side="left", fill="x", expand=True, padx=(0, px(6)))
        ui.turner(ui.line(self.list, 6), "profiles", page, pages)

    def look(self):
        """What is on now, a place to save it, and the way back."""
        ui, px, data, current = self.ui, self.ui.px, self.ui.data, self.current()
        card, last = ui.card("Current look", 1), settings.profile(data, data["profile"])
        if not current:
            text = "The lights are released. Pick a style first."
        elif last and self.in_use(last):
            text = f"{STYLES[current[0]][1]}, saved as {last['name']}"
        elif last and last["style"] == current[0]:
            text = f"{STYLES[current[0]][1]}, changed since {last['name']}"
        elif settings.unsaved(data, *current):
            text = f"{STYLES[current[0]][1]}, not saved in a profile"
        else:
            text = STYLES[current[0]][1]
        ui.label(card, ui.fit(text, 400), 10, MUTED).pack(anchor="w")
        line = ui.line(card, 8)
        ui.button(line, "Save", self.save, True, state="normal" if current else "disabled").pack(side="right")
        ui.label(line, "Name", 10, MUTED).pack(side="left", padx=(0, px(8)))
        ui.entry(line, self.new, self.save).pack(side="left", fill="x", expand=True, padx=(0, px(6)))
        line = ui.line(card, 8)
        ui.button(line, "Undo", self.undo, size=9, state="normal" if data["undo"] else "disabled").pack(side="left")
        back = f"Goes back to {target_name(data['undo']['selected'])}" if data["undo"] else ""
        ui.label(line, back.replace("off", "released lights"), 9, MUTED).pack(side="left", padx=px(8))
        ui.button(line, "Import profile...", lambda: ui.ask_file(self.load), size=9).pack(side="right")

    def details(self):
        ui, px, data, p = self.ui, self.ui.px, self.ui.data, settings.profile(self.ui.data, self.picked)
        if not p:
            card = ui.card("No profile selected", 1, row=1)
            ui.label(card, "Click the name of a profile to rename, copy, sort\nor delete it.", 10, MUTED).pack(anchor="w")
            return
        card = ui.card(ui.fit(p["name"], 400, 12, True), 1, row=1)
        self.strip(card, p, 400, 16).pack(anchor="w")
        colors, rules = len(p["settings"].get("colors", ())), len(self.rules(p))
        ui.label(card, f"{STYLES[p['style']][1]}, {colors} color{'s' * (colors != 1)}"
                 + (f". Used by {rules} app rule{'s' * (rules != 1)}" if rules else ""), 10, MUTED).pack(
            anchor="w", pady=(px(6), 0))
        if self.renaming:
            line = ui.line(card, 10)
            ui.button(line, "Cancel", self.cancel).pack(side="right")
            ui.button(line, "Rename", lambda: self.rename(p), True).pack(side="right", padx=px(6))
            field = ui.entry(line, self.renamed, lambda: self.rename(p), self.cancel)
            field.pack(side="left", fill="x", expand=True)
            return
        group = [other for other in settings.in_order(data) if other["favorite"] == p["favorite"]]
        place, sortable, current = group.index(p), not self.search.get().strip(), self.current()
        same = current == (p["style"], p["settings"])
        for actions in (
                (("Apply", lambda: self.apply(p), not self.in_use(p)),
                 ("Update from current look", lambda: self.update(p), current and not same)),
                (("Rename", self.start_rename, True), ("Duplicate", lambda: self.duplicate(p), True),
                 ("Export...", lambda: self.export(p), True), ("Delete", lambda: self.delete(p), True)),
                (("Move up", lambda: self.move(p, group[place - 1]), sortable and place > 0),
                 ("Move down", lambda: self.move(p, group[place + 1]), sortable and place < len(group) - 1))):
            line = ui.line(card, 8)
            for text, command, possible in actions:
                ui.button(line, text, command, size=9, state="normal" if possible else "disabled").pack(
                    side="left", padx=(0, px(6)))

    # Actions

    def done(self, p, text=""):
        """Save, and show the page again with this profile picked."""
        self.reveal(p)
        saved = self.ui.flush()
        self.ui.show("profiles")
        if saved and text:
            self.ui.note(text)

    def pick(self, p):
        self.picked, self.renaming = p["name"], False
        self.ui.show("profiles")

    def star(self, p):
        p["favorite"] = not p["favorite"]
        self.done(p)

    def add(self, name, look):
        p = {**copy.deepcopy(look), "name": name, "favorite": False}
        self.ui.data["profiles"].append(p)
        return p

    def save(self):
        if not self.current():
            return
        try:
            name = settings.valid_name(self.new.get(), settings.names(self.ui.data))
        except ValueError as error:
            self.ui.note(str(error), WARN)
            return
        self.new.set("")
        self.ui.data["profile"] = name
        style, values = self.current()
        self.done(self.add(name, {"style": style, "settings": values}), f"Saved {name}")

    def switch(self, style, text):
        if self.ui.flush() and self.ui.choose(style, "profiles"):
            self.ui.note(text)

    def apply(self, p):
        settings.apply(self.ui.data, p)
        self.reveal(p)
        self.switch(p["style"], f"Applied {p['name']}. Undo brings back what was on before.")

    def undo(self):
        style, selected = self.ui.data["undo"]["style"], settings.undo(self.ui.data)
        self.switch(selected, f"Undone. {STYLES[style][1]} has its earlier settings again.")

    def update(self, p):
        style, values = self.current()
        if messagebox.askyesno("Update profile", f"Replace what is saved in {p['name']} with the current "
                               f"{STYLES[style][1]} look?", parent=self.ui.root):
            p.update(style=style, settings=copy.deepcopy(values))
            self.ui.data["profile"] = p["name"]
            self.done(p, f"Updated {p['name']}")

    def start_rename(self):
        self.renaming = True
        self.renamed.set(self.picked)
        self.ui.show("profiles")

    def cancel(self):
        self.renaming = False
        self.ui.show("profiles")

    def rules(self, p):
        return [app for app, target in self.ui.data["apps"].items() if target.casefold() == p["name"].casefold()]

    def rename(self, p):
        data = self.ui.data
        try:
            name = settings.valid_name(self.renamed.get(), settings.names(data, besides=p))
        except ValueError as error:
            self.ui.note(str(error), WARN)
            return
        data["apps"].update(dict.fromkeys(self.rules(p), name))
        if data["profile"] == p["name"]:
            data["profile"] = name
        p["name"] = name
        self.done(p, f"Renamed to {name}")

    def duplicate(self, p):
        name = settings.free_name(self.ui.data, p["name"][:settings.NAME_LENGTH - 5].rstrip() + " copy")
        self.done(self.add(name, p), f"Created {name}")

    def move(self, p, other):
        entries = self.ui.data["profiles"]
        a, b = entries.index(p), entries.index(other)
        entries[a], entries[b] = entries[b], entries[a]
        self.done(p)

    def delete(self, p):
        data, rules = self.ui.data, self.rules(p)
        warning = f"\n\nThese app rules use it and will do nothing: {', '.join(rules[:5])}{', ...' * (len(rules) > 5)}"
        if messagebox.askyesno("Delete profile", f"Delete {p['name']}?{warning if rules else ''}", parent=self.ui.root):
            data["profiles"].remove(p)
            data["profile"] = "" if data["profile"] == p["name"] else data["profile"]
            self.picked = ""
            if self.ui.flush():
                self.ui.show("profiles")
                self.ui.note(f"Deleted {p['name']}")

    def export(self, p):
        self.ui.export_as(re.sub(r"[^\w -]", "_", p["name"]) + ".json", {"profiles": [p]}, f"Exported {p['name']}")

    def load(self, path):
        try:
            profiles, problems = settings.read_profiles(path)
        except (OSError, ValueError) as error:
            self.ui.note(f"Could not import: {error}", WARN)
            return
        for p in profiles:
            p["name"] = settings.free_name(self.ui.data, p["name"])
            self.ui.data["profiles"].append(p)
        if profiles:
            count = len(profiles)
            self.done(profiles[0], f"Imported {profiles[0]['name']}" if count == 1 else f"Imported {count} profiles")
        self.ui.warn_import("These profiles are damaged and were left out:", problems)


class Apps:
    def __init__(self, ui):
        self.ui = ui
        self.app, self.target = tk.StringVar(ui.root), tk.StringVar(ui.root)
        self.watch = self.problem = self.timer = self.grabber = None

    def targets(self):
        return {**{f"Style: {name}": style for style, (_, name, _) in STYLES.items()},
                **{f"Profile: {p['name']}": p["name"] for p in settings.in_order(self.ui.data)}}

    def show(self):
        ui, px = self.ui, self.ui.px
        if not self.watch and not self.problem:
            try:
                self.watch = focus.watch()
            except RuntimeError as error:
                self.problem = str(error)
        card = ui.card("Add a rule", span=2)
        if self.problem:
            ui.label(card, self.problem, 10, WARN, wraplength=px(850)).pack(anchor="w")
        else:
            targets = list(self.targets())
            if self.target.get() not in targets:
                self.target.set(targets[0])
            grid = ui.line(card)
            for row, (text, variable, values) in enumerate((
                    ("When this app is in front", self.app, lambda: sorted(self.watch[1](), key=str.casefold)),
                    ("show", self.target, targets))):
                ui.label(grid, text, 10, MUTED).grid(row=row, column=0, sticky="w", padx=(0, px(12)), pady=px(4))
                ui.picker(grid, variable, values, 36).grid(row=row, column=1, sticky="w", padx=(0, px(8)))
            self.grabber = ui.button(grid, "Use the app in front in 3 seconds", self.grab, size=9)
            self.grabber.grid(row=0, column=2, sticky="w")
            ui.button(grid, "Add rule", self.add, True).grid(row=1, column=2, sticky="w")
        self.rules(ui.card("Rules", span=2, row=1))

    def rules(self, card):
        ui, px, rules = self.ui, self.ui.px, sorted(self.ui.data["apps"].items(), key=lambda rule: rule[0].casefold())
        if not rules:
            ui.label(card, "None yet. Without rules the lights stay on what you choose.", 10, MUTED).pack(anchor="w")
            return
        page, pages = ui.part("apps", len(rules), RULES)
        for app, target in rules[page * RULES:(page + 1) * RULES]:
            line, missing = ui.line(card), target not in STYLES and not settings.profile(ui.data, target)
            ui.button(line, "Remove", lambda app=app: self.remove(app), size=9, pady=px(4)).pack(side="right", pady=px(3))
            left = tk.Frame(line, bg=line["bg"], width=px(300), height=px(24))
            left.pack(side="left")
            left.pack_propagate(False)
            ui.label(left, ui.fit(app, 290, bold=True), bold=True).pack(side="left")
            text = f"Does nothing, its profile was deleted: {target}" if missing else target_name(target)
            ui.label(line, ui.fit(text, 460), 10, WARN if missing else ACCENT).pack(side="left")
        ui.turner(ui.line(card, 6), "apps", page, pages)
        ui.label(card, "A style you choose yourself stays until you switch to another app.", 9, MUTED).pack(
            anchor="w", pady=(px(6), 0))

    def grab(self, left=3):
        """Count down while the user switches to the app, then take the one in front."""
        ui = self.ui
        if self.timer:
            ui.root.after_cancel(self.timer)
        self.timer = ui.root.after(1000, self.grab, left - 1) if left else None
        if self.grabber.winfo_exists():
            self.grabber.config(text=f"Switch to the app now: {left}" if left else "Use the app in front in 3 seconds")
        if left:
            return
        app = self.watch[0]()
        if app and app != focus.OWN:
            self.app.set(app)
            ui.note(f"Found {app}. Choose what it shows, then add the rule.")
            ui.come_forward()
        else:
            ui.note("V4 Lighting itself was in front. Try again and switch to the app in time." if app else
                    "No app was in front. Try again.", WARN)

    def add(self):
        app, apps = self.app.get(), self.ui.data["apps"]
        if not app:
            self.ui.note("Choose an app first.", WARN)
            return
        before = next((name for name in apps if name.casefold() == app.casefold()), app)
        apps[before] = self.targets()[self.target.get()]
        self.app.set("")
        self.ui.turned["apps"] = sorted(apps, key=str.casefold).index(before) // RULES
        self.finish(f"{before} now shows {target_name(apps[before])}")

    def remove(self, app):
        del self.ui.data["apps"][app]
        self.finish(f"Removed the rule for {app}")

    def finish(self, text):
        saved = self.ui.flush()
        self.ui.show("apps")
        if saved:
            self.ui.note(text)
