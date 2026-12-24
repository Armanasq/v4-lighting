"""The Apps page: which lights show while an app is in front."""
import tkinter as tk

from ...core import settings
from ...core.settings import STYLES, target_name
from ...system import focus
from ..window import ACCENT, MUTED, WARN

ROWS = 5  # what fits on one page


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
        page, pages = ui.part("apps", len(rules), ROWS)
        for app, target in rules[page * ROWS:(page + 1) * ROWS]:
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
        self.ui.turned["apps"] = sorted(apps, key=str.casefold).index(before) // ROWS
        self.finish(f"{before} now shows {target_name(apps[before])}")

    def remove(self, app):
        del self.ui.data["apps"][app]
        self.finish(f"Removed the rule for {app}")

    def finish(self, text):
        saved = self.ui.flush()
        self.ui.show("apps")
        if saved:
            self.ui.note(text)
