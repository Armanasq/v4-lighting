"""The page of each built-in style: motion, mousepad and colors."""
import copy
import math
import tkinter as tk
from tkinter import messagebox

from ...core import settings
from ...core.color import gradient
from ..theme import CARD, FONT, MUTED, WARN

PER_ROW, PER_PAGE = 11, 22  # color swatches


class Styles:
    def __init__(self, ui):
        self.ui = ui
        self.graph = self.info = None

    def show(self):
        page, p = self.ui.page, self.ui.data[self.ui.page]
        self.graph = self.info = None
        {"aurora": self.aurora, "drop": self.drop, "music": self.music}.get(page, self.basic)(p)
        self.palette("Color" if page == "ice" else "Colors", p["colors"], page, row=1, fixed=page == "ice")

    def follow(self, frame):
        """Called for every frame: what the style itself reports, and the spectrum."""
        ui, px = self.ui, self.ui.px
        if frame["style"] != ui.page:
            return
        if self.info:
            peak = frame.get("peak")  # None until playback is being read
            extra = "" if peak is None else f"   Peak {peak:,.0f} Hz" if peak else "   No sound playing"
            self.info.config(text=frame["info"] + extra)
        if self.graph and "bands" in frame:
            colors = ui.data["music"]["colors"]
            for i, height in enumerate(frame["bands"]):
                x = px(i * 7.8)
                self.graph.coords(self.bars[i], x, px(60 - 58 * height), x + px(6), px(60))
                self.graph.itemconfigure(self.bars[i], fill="#%02x%02x%02x" % gradient(colors, height))

    def basic(self, p):
        ui = self.ui
        if ui.page != "ice":
            ui.speed(ui.card("Motion", span=2), p, "Speed", "seconds per cycle", 30, top=0)

    def drop(self, p):
        ui, px = self.ui, self.ui.px
        card = ui.card("Motion", span=2)
        ui.choices(card, [(False, "Single ring"), (True, "Double ring")], p["echo"],
                   lambda v: ui.change(p, echo=v))
        ui.speed(card, p, "Ripple speed", "seconds to cross", 30)
        ui.demos.controls(card)
        self.info = ui.label(card, "", 9, WARN)
        self.info.pack(anchor="w", pady=(px(6), 0))

    def music(self, p):
        ui, px = self.ui, self.ui.px
        card = ui.card("Playback", span=2)
        self.graph = tk.Canvas(card, height=px(76), bg=CARD, highlightthickness=0)
        self.graph.pack(fill="x")
        self.bars = [self.graph.create_rectangle(0, 0, 0, 0, width=0) for _ in range(110)]
        for hz, text in ((30, "30 Hz"), (100, "100"), (300, "300"), (1000, "1k"), (3000, "3k"), (10000, "10k")):
            self.graph.create_text(px(862 * math.log(hz / 30) / math.log(20000 / 30)), px(76), text=text,
                                   anchor="sw", fill=MUTED, font=(FONT, 7))
        self.info = ui.label(card, "", 9, MUTED)
        self.info.pack(anchor="w", pady=(px(4), px(8)))
        ui.choices(card, [(.055, "Fast"), (.14, "Balanced"), (.32, "Smooth")], p["release"],
                   lambda v: ui.change(p, release=v))

        def gain(position):
            ui.set(p, "gain", round(position * 48 / 10000) - 18)
            return f"{p['gain']:+d} dB"
        ui.slider(card, "Sensitivity", round((p["gain"] + 18) * 10000 / 48), gain)

    def aurora(self, p):
        ui, px = self.ui, self.ui.px
        card = ui.card("Motion")
        motion = "fixed" if p["constant"] else "steps" if p["hold"] else "drift" if p["independent"] else "wave"

        def set_motion(value):
            updates = dict(constant=value == "fixed")
            if value != "fixed":
                updates.update(hold=value == "steps", independent=value != "wave")
            ui.change(p, **updates)
        ui.choices(card, [("drift", "Drift"), ("wave", "Cycle"), ("steps", "Steps"), ("fixed", "Fixed")],
                   motion, set_motion)
        if motion in ("steps", "fixed"):
            row = ui.line(card, 8)
            ui.button(row, "Per key", lambda: ui.change(p, per_key=not p["per_key"]), p["per_key"], 9).pack(side="left")
            if motion == "steps":
                ui.button(row, "Fade", lambda: ui.change(p, fade=not p["fade"]), p["fade"], 9).pack(
                    side="left", padx=px(6))
            else:
                ui.button(row, "Reshuffle", lambda: ui.set(p, "constant_seed", p["constant_seed"] + 1), size=9).pack(
                    side="left", padx=px(6))
        unit = {"drift": "seconds per fade", "wave": "seconds per cycle", "steps": "seconds per step",
                "fixed": "seconds to reshuffle"}[motion]
        ui.speed(card, p, "Speed", unit, 30)
        if motion != "fixed":
            def chance(position):
                amount = round(position / 100)
                ui.set(p, "randomness", amount)
                ui.set(p, "random_next", amount > 0)
                return f"{amount}% random" if amount else "In palette order"
            ui.slider(card, "Next color", (p["randomness"] if p["random_next"] else 0) * 100, chance, top=6)
        self.mousepad(p)

    def mousepad(self, p):
        ui, px = self.ui, self.ui.px
        pad = p["pad"]
        card = ui.card("Mousepad", column=1)
        ui.choices(card, [("shared", "Match"), ("key", "Follow key"), ("cycle", "Own cycle"), ("solid", "Solid")],
                   pad["mode"], lambda v: ui.change(pad, mode=v))
        if pad["mode"] == "shared":
            mirrors = p["constant"] or p["hold"] or p["random_next"]
            ui.label(card, "Mirrors the H key." if mirrors else "Uses the keyboard's colors and speed.",
                     10, MUTED).pack(anchor="w", pady=px(10))
        elif pad["mode"] == "key":
            ui.label(card, "Click a key in the preview to follow it.", 10, MUTED).pack(anchor="w", pady=px(10))
        elif pad["mode"] == "cycle":
            ui.speed(card, pad, "Speed", "seconds per cycle", 60, top=8)
            ui.swatches(card, pad["colors"], "pad", 7, 7)
            ui.button(ui.tools, "Random order", lambda: ui.change(pad, shuffle=not pad["shuffle"]),
                      pad["shuffle"], 9).pack(side="left", padx=px(6))
        else:
            ui.swatches(card, [pad["solid"]], "solid", 1, 1, fixed=True,
                        store=lambda _, color: ui.set(pad, "solid", color))

    def palette(self, title, colors, key, row, fixed=False):
        ui, px = self.ui, self.ui.px
        card = ui.card(title, span=2, row=row)
        ui.swatches(card, colors, key, PER_ROW, PER_PAGE, fixed)
        if not fixed:
            ui.tools.pack_forget()
            ui.tools.place(relx=1, x=-px(136), y=0, anchor="ne")
        ui.button(card, "Reset this style", self.reset, size=9).place(relx=1, y=0, anchor="ne")

    def reset(self):
        ui = self.ui
        if messagebox.askyesno("Reset this style", f"Reset {settings.STYLES[ui.page][1]} to its original settings?",
                               parent=ui.root):
            ui.data[ui.page] = copy.deepcopy(settings.DEFAULTS[ui.page])
            ui.save()
            ui.show(ui.page)
