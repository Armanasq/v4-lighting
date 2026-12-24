"""The Devices page: what is connected, what it says about itself, and a search button."""
import logging
import sys
import threading
import time
import tkinter as tk

from ...devices import detect
from ..window import ACCENT, LINE, MUTED, RAISED, WARN

PER_PAGE = 5
AGAIN = 2  # seconds between looks while the page is open


class Devices:
    def __init__(self, app):
        self.app, self.found, self.facts, self.states = app, None, {}, ()
        self.thread, self.asked, self.looked, self.error, self.turned = None, False, 0., "", 0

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
        pages = max(1, (len(found) - 1) // PER_PAGE + 1)
        self.turned = min(self.turned, pages - 1)
        first = self.turned * PER_PAGE
        for device, (state, good, job) in list(zip(found, self.states))[first:first + PER_PAGE]:
            self.row(card, device, state, good, job)
        if pages > 1:
            foot = app.line(card, 8)
            for text, step in (("‹", -1), ("›", 1)):
                app.button(foot, text, lambda s=step: self.turn(s), size=9,
                           state="normal" if 0 <= self.turned + step < pages else "disabled").pack(side="left", padx=(0, px(6)))
            app.label(foot, f"{self.turned + 1} / {pages}", 9, MUTED).pack(side="left")
        if any(d.id in detect.MODELS for d in found):
            app.label(card, "The full part number, with color and layout, is printed under the device. "
                            "The device does not report it.", 9, MUTED).pack(anchor="w", pady=(px(8), 0))

    def turn(self, step):
        self.turned += step
        self.app.show("devices")

    def details(self, device):
        """What is known, as text. Shown in the window and copied only on request."""
        facts = self.facts.get(device.id, {})
        _, model, lights = detect.MODELS.get(device.id, ("", "", ""))
        serial = facts.get("serial") or device.serial
        first = [device.kind, model and f"Model {model}", f"Serial {serial or 'not reported'}",
                 facts.get("firmware") and f"Firmware {facts['firmware']}", f"{device.link} {device.id}"]
        return "   ".join(filter(None, first)), lights

    def row(self, card, device, state, good, job):
        app, px = self.app, self.app.px
        row = tk.Frame(card, bg=RAISED, padx=px(12), pady=px(6))
        row.pack(fill="x", pady=(px(6), 0))
        text, lights = self.details(device)

        def copy():
            app.root.clipboard_clear()
            app.root.clipboard_append(f"{device.name}   {text}")
            app.note(f"Copied the details of {device.name}")
        for title, command in [("Copy", copy)] + ([("Allow access", app.start_fix)] if job else []):
            app.button(row, title, command, title != "Copy", 9, bg=ACCENT if title != "Copy" else LINE).pack(
                side="right", padx=(px(8), 0))
        app.label(row, state, 10, ACCENT if good else WARN if job else MUTED, True).pack(side="right")
        side = tk.Frame(row, bg=row["bg"])
        side.pack(side="left")
        name = app.line(side)
        app.label(name, device.name, 11, bold=True).pack(side="left")
        app.label(name, f"   {lights}" if lights else "", 9, MUTED).pack(side="left")
        app.label(side, text, 9, MUTED).pack(anchor="w")

