"""The Devices page: what is connected, what it says about itself, and a search button."""
import logging
import sys
import threading
import time
import tkinter as tk

from ...devices import detect
from ..theme import ACCENT, LINE, MUTED, RAISED, WARN

PER_PAGE = 5
AGAIN = 2  # seconds between looks while the page is open


class Devices:
    def __init__(self, app):
        self.app, self.found, self.facts, self.states = app, None, {}, ()
        self.thread, self.asked, self.looked, self.error = None, False, 0., ""
        self.opened = None  # (id, port) of the device whose details are shown

    def search(self):
        """The button. Always answers, also when nothing changed."""
        self.asked = True
        self.button.config(text="Searching...", state="disabled")
        self.look()

    def look(self):
        """Look beside the window: Windows takes seconds to answer."""
        if self.thread:
            return
        self.looked, self.result = time.monotonic(), None

        def work():
            try:
                self.result = detect.search()
            except Exception as error:
                logging.warning("Could not search for devices: %r", error)
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def follow(self, frame):
        """Called for every frame. Redraws only when something shown has changed."""
        if self.app.page != "devices":
            return
        before = self.found, self.states, self.facts, self.error
        if self.thread and not self.thread.is_alive():
            self.thread, known = None, {(d.id, d.port) for d in self.found or ()}
            self.error = "" if self.result is not None else "The system did not answer. Try again."
            if self.result is not None:
                self.found = self.result
            if self.asked:
                new = [d.name for d in self.found or () if (d.id, d.port) not in known]
                self.app.note(self.error or f"Search finished at {time.strftime('%H:%M:%S')}. " + (
                    "New: " + ", ".join(new) if new else "Nothing new."))
                self.button.config(text="Search again", state="normal")
                self.asked = False
        elif self.found is None or (sys.platform != "win32" and time.monotonic() - self.looked > AGAIN):
            self.look()
        self.facts = frame.get("devices", {}) if frame else {}
        self.states = tuple(self.state(d, frame) for d in self.found or ())
        if before != (self.found, self.states, self.facts, self.error):
            self.app.show("devices")

    def state(self, device, frame):
        """(text, good, setup job that helps)"""
        if device.id not in detect.MODELS:
            return "V4 Lighting can't light it yet", False, None
        if not frame or frame["style"] == "off":
            return "Ready, lights released", True, None
        if frame["ready"] and (device.id in self.facts or not self.facts):
            return "Lit by V4 Lighting", True, None
        return ("Needs permission", False, "access") if frame.get("fix") == "access" else ("Connecting...", False, None)

    def page(self):
        app, px = self.app, self.app.px
        found = self.found or []
        device = next((d for d in found if (d.id, d.port) == self.opened), None)
        if device:
            return self.details_page(device)
        self.opened = None
        card = app.card("Connected devices", span=2)
        head = app.line(card)
        self.button = app.button(head, "Searching..." if self.asked else "Search again", self.search, True,
                                 state="disabled" if self.asked else "normal")
        self.button.pack(side="right")
        text = self.error or ("Searching..." if self.found is None else f"{len(found)} found. The list updates by itself."
                              if sys.platform != "win32" else f"{len(found)} found.")
        app.label(head, text, 10, MUTED).pack(side="left")
        if self.found is not None and not any(d.id in detect.MODELS for d in found):
            app.label(card, "No device that V4 Lighting can light was found. Check the cable, or try another USB port "
                            "directly on the computer.", 10, WARN, wraplength=px(840)).pack(anchor="w", pady=(px(8), 0))
        page, pages = app.part("devices", len(found), PER_PAGE)
        first = page * PER_PAGE
        for device, (state, good, job) in list(zip(found, self.states))[first:first + PER_PAGE]:
            self.row(card, device, state, good, job)
        if pages > 1:
            app.turner(app.line(card, 8), "devices", page, pages)

    def open(self, device):
        self.opened = device and (device.id, device.port)
        self.app.show("devices")

    def answers(self, device):
        """((name, value), ...): what the device itself answered when it was connected."""
        facts = self.facts.get(device.id, {})
        settings = facts.get("settings", {})

        def value(name, show):
            return show(settings[name]) if settings.get(name) is not None else "not reported"
        yield "Serial number", facts.get("serial") or device.serial or "not reported"
        yield "Firmware", facts.get("firmware") or "not reported"
        if facts.get("layout", -1) >= 0:
            name = detect.LAYOUTS.get(facts["layout"])
            yield "Key layout", f"code {facts['layout']:02X}" + (f", {name} in OpenRazer's list" if name else "")
        if "brightness" in settings:
            yield "Brightness inside it", value("brightness", lambda v: f"{round(v / 2.55)}%")
        if "polling_rate" in settings:
            yield "Polling rate", value("polling_rate", lambda v: f"{v} per second")
        if "game_mode" in settings:
            yield "Game Mode", value("game_mode", lambda v: "on" if v else "off")
        if "macro_light" in settings:
            yield "Macro light", value("macro_light", lambda v: "on" if v else "off")

    def details_page(self, device):
        """Everything known about one device, in groups that say where it comes from."""
        app, px = self.app, self.app.px
        read = self.facts.get(device.id, {}).get("read")
        groups = [(f"Answered by the device{f' at {read}' if read else ''}", list(self.answers(device))),
                  ("From its USB description", list(device.facts)),
                  ("Not from the device", [(name, f"{value} ({source})") for name, value, source in detect.published(device.id)])]
        card = app.card(device.name, span=2)
        tools = app.line(card)

        def copy():
            app.root.clipboard_clear()
            app.root.clipboard_append("\n".join([f"{device.name}  {device.id}", *(
                line for title, facts in groups if facts for line in ("", title, *(f"  {n}: {v}" for n, v in facts)))]))
            app.note(f"Copied the details of {device.name}, with its serial number")
        app.button(tools, "‹  All devices", lambda: self.open(None), size=9).pack(side="left")
        app.button(tools, "Copy", copy, size=9).pack(side="left", padx=px(6))
        app.label(tools, f"{device.link} {device.id}", 9, MUTED).pack(side="right")
        sides = app.line(card, 4)
        sides.columnconfigure((0, 1), weight=1, uniform="side")
        for (title, facts), (row, column, span) in zip(groups, ((0, 0, 1), (0, 1, 1), (1, 0, 2))):
            if not facts:
                continue
            box = tk.Frame(sides, bg=card["bg"])
            box.grid(row=row, column=column, columnspan=span, sticky="nw", pady=(px(8), 0))
            app.label(box, title, 10, ACCENT, True).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, px(2)))
            for line, (name, value) in enumerate(facts, 1):
                app.label(box, name, 10, MUTED).grid(row=line, column=0, sticky="nw", padx=(0, px(14)))
                app.label(box, value, 10, wraplength=px(270 if span == 1 else 640)).grid(row=line, column=1, sticky="w")

    def summary(self, device):
        """One line, only with what the device and the system report."""
        facts = self.facts.get(device.id, {})
        serial = facts.get("serial") or device.serial
        return "   ".join(filter(None, [device.kind, f"Serial {serial or 'not reported'}", facts.get("firmware")
                                        and f"Firmware {facts['firmware']}", f"{device.link} {device.id}"]))

    def row(self, card, device, state, good, job):
        app, px = self.app, self.app.px
        row = tk.Frame(card, bg=RAISED, padx=px(12), pady=px(6))
        row.pack(fill="x", pady=(px(6), 0))
        for title, command in [("Details", lambda: self.open(device))] + ([("Allow access", app.start_fix)] if job else []):
            app.button(row, title, command, title != "Details", 9, bg=ACCENT if title != "Details" else LINE).pack(
                side="right", padx=(px(8), 0))
        app.label(row, state, 10, ACCENT if good else WARN if job else MUTED, True).pack(side="right")
        side = tk.Frame(row, bg=row["bg"])
        side.pack(side="left")
        app.label(side, device.name, 11, bold=True).pack(anchor="w")
        app.label(side, self.summary(device), 9, MUTED).pack(anchor="w")

