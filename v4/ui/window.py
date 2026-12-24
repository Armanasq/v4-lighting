"""The window. It edits settings and shows live frames; the service drives the lights."""
import copy
import json
import math
import sys
import threading
import time
import tkinter as tk
from tkinter import colorchooser, filedialog, font, messagebox, ttk

from ..core import ipc, layout, settings
from ..core.color import gradient, rgb
from ..system import setup

BG, SIDE, CARD, RAISED, LINE = "#0f1217", "#151920", "#1a1f28", "#262d39", "#384152"
TEXT, MUTED, ACCENT, WARN, DARK = "#eef2f8", "#9aa6b8", "#5ee6a8", "#ffc46b", "#0f1217"
UNLIT = "#232a35"
FONT = "Segoe UI" if sys.platform == "win32" else "Ubuntu"
PER_ROW, PER_PAGE = 11, 22  # color swatches
JSON = [("V4 Lighting settings", "*.json")]


def hexa(value):
    return f"#{value:06x}"


def ink(value):
    """Black or white, whichever reads better on this color."""
    r, g, b = rgb(value)
    return DARK if r * 299 + g * 587 + b * 114 > 125000 else "#ffffff"


def slider_position(seconds, limit):
    """Logarithmic travel, so the fast end is easy to adjust."""
    return round(10000 * math.log(limit / seconds) / math.log(limit * 10))


def seconds_at(position, limit):
    return max(.1, round(limit / (limit * 10) ** (position / 10000), 1))


def tree(widget):
    """Every widget inside this one."""
    for child in widget.winfo_children():
        yield child
        yield from tree(child)


class App:
    def __init__(self, root):
        self.root = root
        self.scale = root.winfo_fpixels("1i") / 96
        self.stamp = settings.stamp()
        self.data, problems = settings.load()
        self.live, self.presses, self.touched = ipc.Live(), ipc.Presses(), None
        self.page = self.shown = None
        self.pending = None
        self.turned = {}  # which part of a long list is shown
        self.started, self.status_text = 0., None
        self.graph = self.info = self.fix = self.working = None
        root.title("V4 Lighting")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.icon = tk.PhotoImage(file=str(settings.FOLDER / "v4/assets/icon.png"))
        root.iconphoto(True, self.icon)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.style_lists()
        from .pages.apps import Apps  # here, because the pages use the colors above
        from .pages.devices import Devices
        from .pages.profiles import Profiles
        self.devices = Devices(self)
        self.pages = {
            "profiles": ("Profiles", "Save complete looks and switch between them.", Profiles(self).show),
            "apps": ("Apps", "Give an app its own lights. They change when its window comes to the front.", Apps(self).show),
            "devices": ("Devices", "Keyboards, mice and light controllers connected to this computer.", self.devices.page),
            "settings": ("Settings", "These apply to every style.", self.settings_page),
        }
        self.build()
        self.show(settings.selected())
        if problems:
            self.note_problems()
        self.tick()

    # Building blocks

    def px(self, n):
        return round(self.scale * n)

    def label(self, parent, text="", size=10, color=TEXT, bold=False, **options):
        return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"), fg=color,
                        bg=parent["bg"], anchor="w", justify="left", bd=0, **options)

    def button(self, parent, text, command, active=False, size=10, **options):
        color = ACCENT if active else RAISED
        style = dict(bg=color, fg=DARK if active else TEXT, activebackground=ACCENT if active else LINE,
                     activeforeground=DARK if active else TEXT, disabledforeground="#5b6677", relief="flat", bd=0,
                     highlightthickness=self.px(1), highlightbackground=color, highlightcolor=TEXT,
                     padx=self.px(12), pady=self.px(6), cursor="hand2", font=(FONT, size, "bold"))
        return tk.Button(parent, text=text, command=command, **{**style, **options})

    def card(self, title, column=0, span=1, row=0):
        outer = tk.Frame(self.body, bg=CARD, padx=self.px(18), pady=self.px(14))
        outer.grid(row=row, column=column, columnspan=span, sticky="nsew", pady=(self.px(12), 0),
                   padx=(self.px(12) if column else 0, 0))
        self.label(outer, title, 12, bold=True).pack(anchor="w", pady=(0, self.px(8)))
        return outer

    def line(self, parent, top=0):
        frame = tk.Frame(parent, bg=parent["bg"])
        frame.pack(fill="x", pady=(self.px(top), 0))
        return frame

    def choices(self, parent, options, current, command, top=0):
        """A row of buttons where one is active. `options` is [(value, text)]."""
        frame = self.line(parent, top)
        for value, text in options:
            self.button(frame, text, lambda v=value: command(v), value == current).pack(
                side="left", padx=(0, self.px(6)))

    def slider(self, parent, title, position, change, top=10, ends=None):
        """`change(position)` stores the value and returns the text to show for it."""
        head = self.line(parent, top)
        self.label(head, title, 10, MUTED).pack(side="left")
        value = self.label(head, change(position), 10, ACCENT, True)
        value.pack(side="right")
        variable = tk.IntVar(value=position)
        bar = tk.Scale(parent, from_=0, to=10000, variable=variable, showvalue=False, orient="horizontal",
                       command=lambda v: value.config(text=change(int(float(v)))), resolution=1, bigincrement=250,
                       bg=ACCENT, troughcolor=RAISED, activebackground=TEXT, sliderrelief="flat", relief="flat",
                       sliderlength=self.px(18), width=self.px(12), bd=0, highlightthickness=self.px(1),
                       highlightbackground=parent["bg"], highlightcolor=TEXT)
        bar.pack(fill="x", pady=(self.px(5), 0))
        if ends:
            foot = self.line(parent, 1)
            self.label(foot, ends[0], 8, MUTED).pack(side="left")
            self.label(foot, ends[1], 8, MUTED).pack(side="right")
        return bar

    def entry(self, parent, variable, done=None, cancel=None, **options):
        """A text field. Return calls `done` and Escape calls `cancel`."""
        field = tk.Entry(parent, textvariable=variable, bg=RAISED, fg=TEXT, insertbackground=TEXT, relief="flat", bd=self.px(6),
                         selectbackground=ACCENT, selectforeground=DARK, font=(FONT, 10), highlightthickness=self.px(1),
                         highlightbackground=LINE, highlightcolor=TEXT, **options)
        for key, action in (("<Return>", done), ("<KP_Enter>", done), ("<Escape>", cancel)):
            if action:
                field.bind(key, lambda _, action=action: action())
        return field

    def style_lists(self):
        style = ttk.Style(self.root)
        style.theme_use("default")  # the Windows theme ignores colors
        style.configure("V4.TCombobox", fieldbackground=RAISED, background=RAISED, foreground=TEXT, arrowcolor=TEXT,
                        relief="flat", borderwidth=0, padding=self.px(6), arrowsize=self.px(16))
        style.map("V4.TCombobox", fieldbackground=[("focus", LINE)], background=[("active", LINE)],
                  foreground=[("disabled", MUTED)], selectbackground=[("readonly", "")], selectforeground=[("readonly", TEXT)])
        for option, value in (("background", RAISED), ("foreground", TEXT), ("selectBackground", ACCENT),
                              ("selectForeground", DARK), ("font", (FONT, 10))):
            self.root.option_add(f"*TCombobox*Listbox.{option}", value)

    def picker(self, parent, variable, values, width, **options):
        """A drop-down list. `values` is a list, or a function asked each time the list opens."""
        box = ttk.Combobox(parent, textvariable=variable, state="readonly", style="V4.TCombobox", width=width,
                           height=12, font=(FONT, 10), **options)
        if callable(values):
            box.config(postcommand=lambda: box.config(values=values()))
        else:
            box.config(values=values)
        return box

    def fit(self, text, width, size=10, bold=False):
        """Shorten text to a width in pixels."""
        measure, limit = font.Font(self.root, (FONT, size, "bold" if bold else "normal")).measure, self.px(width)
        used, keep = measure(text), len(text)
        if used <= limit:
            return text
        while keep and used > limit:  # measuring is slow, so jump to where the text should fit
            keep = min(keep - 1, keep * limit // used)
            used = measure(text[:keep] + "…")
        return text[:keep].rstrip() + "…"

    def part(self, key, count, per_page):
        """For a list too long to show at once: the page it is turned to and the number of pages."""
        pages = max(1, (count - 1) // per_page + 1)
        self.turned[key] = min(self.turned.get(key, 0), pages - 1)
        return self.turned[key], pages

    def turner(self, parent, key, page, pages, left=0):
        """Buttons to turn the pages of a long list. Nothing if there is only one."""
        def turn(step):
            self.turned[key] = page + step
            self.show(self.page)
        if pages > 1:
            self.button(parent, "‹", lambda: turn(-1), size=9, state="normal" if page else "disabled").pack(
                side="left", padx=(self.px(left), 0))
            self.label(parent, f"  {page + 1} / {pages}  ", 9, MUTED).pack(side="left")
            self.button(parent, "›", lambda: turn(1), size=9, state="normal" if page < pages - 1 else "disabled").pack(
                side="left")

    def speed(self, parent, values, title, unit, limit, **options):
        def change(position):
            seconds = seconds_at(position, limit)
            self.set(values, "seconds", seconds)
            return f"{seconds:.1f} {unit}"
        self.slider(parent, title, slider_position(min(values["seconds"], limit), limit), change,
                    ends=("Slower", "Faster"), **options)

    # Saving

    def set(self, values, key, value):
        if values[key] != value:
            values[key] = value
            self.save()

    def save(self):
        """Write shortly after the last change, so dragging a slider doesn't write every step."""
        self.saved.config(text="Saving...", fg=MUTED)
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending = self.root.after(60, self.flush)

    def flush(self):
        """Write now. Returns whether that worked."""
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending = None
        try:
            settings.save(self.data)
        except OSError as error:
            self.note(f"Could not save: {error.strerror}", WARN)
            return False
        self.stamp = settings.stamp()
        self.note("All changes saved", MUTED)
        return True

    def reload(self):
        """Take over settings another process wrote, such as a profile applied with --select."""
        stamp = settings.stamp()
        if self.pending or stamp in (None, self.stamp):
            return
        # An open dialog or list still works on the present data, so wait until it is closed.
        if self.root.tk.call("grab", "current") or sys.platform == "win32" and self.root.attributes("-disabled"):
            return
        self.stamp = stamp
        self.data, problems = settings.load(self.data)
        self.show(self.page)
        if problems:
            self.note_problems()

    def note_problems(self):
        self.note("Some saved settings were invalid and were left out. The old file is profiles.broken.json.", WARN)

    def note(self, text, color=MUTED):
        self.saved.config(text=text, fg=color)

    def change(self, values, **updates):
        for key, value in updates.items():
            self.set(values, key, value)
        self.show(self.page)

    def close(self):
        if self.pending:
            self.flush()
        self.root.destroy()

    # Fixed parts of the window

    def build(self):
        px = self.px
        side = tk.Frame(self.root, bg=SIDE, padx=px(14), pady=px(20))
        side.pack(side="left", fill="y")
        self.label(side, "V4 Lighting", 16, bold=True).pack(anchor="w", padx=px(8), pady=(0, px(18)))
        self.tabs = {}

        def tab(key, text, command):
            self.tabs[key] = self.button(side, text, command, anchor="w", width=20, pady=px(9))
            return self.tabs[key]
        for style, (number, name, _) in settings.STYLES.items():
            tab(style, f"{number}   {name}", lambda s=style: self.choose(s)).pack(fill="x", pady=(0, px(4)))
        tab("off", "Release lights", lambda: self.choose("off")).pack(side="bottom", fill="x")
        for page, (name, *_) in reversed(self.pages.items()):
            tab(page, name, lambda p=page: self.show(p)).pack(side="bottom", fill="x", pady=(0, px(4)))

        main = tk.Frame(self.root, bg=BG, padx=px(24), pady=px(20))
        main.pack(side="left", fill="both", expand=True)
        head = tk.Frame(main, bg=BG)
        head.pack(fill="x")
        self.title = self.label(head, "", 18, bold=True)
        self.title.pack(side="left")
        self.status = self.label(head, "", 10, MUTED, True)
        self.status.pack(side="right")
        under = self.under = tk.Frame(main, bg=BG)
        under.pack(fill="x", pady=(px(2), px(12)))
        self.about = self.label(under, "", 10, MUTED)
        self.about.pack(side="left")
        self.build_brightness(under)
        self.build_banner(main)
        self.build_preview(main)
        self.body = tk.Frame(main, bg=BG, width=px(900), height=px(448))
        self.body.pack(fill="both", expand=True)
        self.body.grid_propagate(False)
        self.body.columnconfigure((0, 1), weight=1, uniform="half")
        self.saved = self.label(main, "", 9, MUTED)
        self.saved.pack(anchor="w", pady=(px(10), 0))

    def build_brightness(self, parent):
        """Next to the live picture on every page, because its effect is judged by looking."""
        def change(value):
            self.set(self.data["app"], "brightness", int(float(value)))
            self.percent.config(text=f"{int(float(value))}%")

        def step(amount):
            self.brightness.set(self.brightness.get() + amount)
            change(self.brightness.get())
        self.percent = self.label(parent, "", 10, ACCENT, True, width=5)
        self.percent.config(anchor="e")
        self.percent.pack(side="right")
        self.brightness = tk.Scale(parent, from_=0, to=100, showvalue=False, orient="horizontal", command=change,
                                   length=self.px(220), bg=ACCENT, troughcolor=RAISED, activebackground=TEXT,
                                   sliderrelief="flat", relief="flat", sliderlength=self.px(18), width=self.px(16), bd=0,
                                   highlightthickness=self.px(1), highlightbackground=BG, highlightcolor=TEXT)
        self.brightness.pack(side="right", padx=self.px(8))
        self.label(parent, "Brightness", 10).pack(side="right")
        for widget in (self.brightness, self.percent):
            widget.bind("<Button-4>", lambda _: step(5))
            widget.bind("<Button-5>", lambda _: step(-5))
            widget.bind("<MouseWheel>", lambda event: step(5 if event.delta > 0 else -5))
        self.root.bind("<Control-Up>", lambda _: step(10))
        self.root.bind("<Control-Down>", lambda _: step(-10))

    def build_banner(self, parent):
        """Shown only while something is missing that the app can install itself."""
        self.banner = tk.Frame(parent, bg=CARD, padx=self.px(18), pady=self.px(12))
        self.fix_button = self.button(self.banner, "", self.start_fix, True)
        self.fix_button.pack(side="right", padx=(self.px(16), 0))
        self.fix_text = self.label(self.banner, "", 10, wraplength=self.px(690))
        self.fix_text.pack(side="left", fill="x")

    def show_fix(self, job, status):
        if self.working or job == self.fix:
            return
        self.fix = job
        if job is None:
            self.banner.pack_forget()
            return
        action, explanation = setup.JOBS[job]
        self.fix_text.config(text=f"{status}. {explanation}", fg=TEXT)
        self.fix_button.config(text=action, state="normal")
        self.banner.pack(after=self.under, fill="x", pady=(0, self.px(12)))

    def start_fix(self):
        """Run setup beside the window, so it keeps painting while the password dialog is open."""
        self.fix_button.config(text="Working...", state="disabled")
        self.fix_text.config(text="Waiting for your password, then setting up. This can take a minute.", fg=TEXT)
        result, job = [], self.fix
        self.working = threading.Thread(target=lambda: result.append(setup.run([job])), daemon=True)
        self.working.start()

        def finish():
            if self.working.is_alive():
                self.root.after(100, finish)
                return
            self.working = None
            worked, message = result[0] if result else (False, "Setup stopped unexpectedly. See status.log.")
            if worked:
                self.note("Setup finished", ACCENT)
                self.fix_text.config(text="Done. Connecting to the lights...")
            else:
                self.fix_text.config(text=message, fg=WARN)
                self.fix_button.config(text="Try again", state="normal")
        finish()

    def shape(self, canvas, x, y, w, h, radius, **options):
        a, b, r = x + w, y + h, radius
        points = (x + r, y, a - r, y, a, y, a, y + r, a, b - r, a, b, a - r, b, x + r, b, x, b, x, b - r, x, y + r, x, y)
        return canvas.create_polygon([self.px(p) for p in points], smooth=True, **options)

    def build_preview(self, parent):
        unit, left, top = 35, 34, 30
        view = self.preview = tk.Canvas(parent, width=self.px(900), height=self.px(278), bg=BG, highlightthickness=0)
        view.pack()
        self.pad = self.shape(view, 6, 6, 888, 266, 22, fill=CARD, outline=UNLIT, width=self.px(6))
        self.keys, self.legends, self.painted = {}, {}, {}
        for text, row, column, x, width, *_ in layout.KEYS:
            place = row, column
            px, py = left + x * unit, top + row * unit + (8 if row else 0)
            tag = f"key{row}_{column}"
            self.keys[place] = self.shape(view, px, py, width * unit - 4, unit - 4, 6, fill=UNLIT, outline=UNLIT,
                                          width=self.px(2), tags=tag)
            self.legends[place] = view.create_text(self.px(px + (width * unit - 4) / 2), self.px(py + (unit - 4) / 2),
                                                   text=text, fill=MUTED, font=(FONT, 7), tags=tag)
        view.bind("<Button-1>", self.touch)
        view.bind("<B1-Motion>", self.touch)
        view.bind("<ButtonRelease-1>", lambda _: setattr(self, "touched", None))

    # Pages

    def choose(self, style, page=None):
        """Select a style and open its page, or `page`. Returns whether that worked."""
        try:
            settings.select(style)
        except OSError as error:
            self.note(f"Could not switch: {error.strerror}", WARN)
            return False
        self.shown = style
        self.show(page or style)
        return True

    def show(self, page):
        # Building a page again must not take the keyboard focus away from where the user was in it.
        focus = str(self.root.tk.call("focus"))
        place = next((i for i, w in enumerate(tree(self.body)) if str(w) == focus), None) if page == self.page else None
        self.page = page
        if page not in self.pages:
            self.shown = page
        for key, button in self.tabs.items():
            on = key == page
            button.config(bg=ACCENT if on else SIDE, fg=DARK if on else TEXT, highlightbackground=ACCENT if on else SIDE,
                          activebackground=ACCENT if on else RAISED, activeforeground=DARK if on else TEXT)
        for child in self.body.winfo_children():
            child.destroy()
        self.graph = self.info = None
        for row in range(3):
            self.body.rowconfigure(row, weight=0)
        if page in self.pages:
            name, about, draw = self.pages[page]
        elif page == "off":
            name, about = "Lights released", "Synapse, OpenRazer or the keyboard itself is in control. " + (
                "App rules still apply." if self.data["apps"] else "Pick a style to take over.")
        else:
            _, name, about = settings.STYLES[page]
        self.brightness.set(self.data["app"]["brightness"])
        self.percent.config(text=f"{self.data['app']['brightness']}%")
        self.title.config(text=name)
        self.about.config(text=about)
        if page in self.pages:
            draw()
        elif page != "off":
            p = self.data[page]
            {"aurora": self.aurora_page, "drop": self.drop_page, "music": self.music_page}.get(page, self.basic_page)(p)
            self.palette("Color" if page == "ice" else "Colors", p["colors"], page, row=1, fixed=page == "ice")
        if place is not None:
            widgets = list(tree(self.body))
            widgets[min(place, len(widgets) - 1)].focus_set()
        self.mark_followed()

    def basic_page(self, p):
        if self.page != "ice":
            self.speed(self.card("Motion", span=2), p, "Speed", "seconds per cycle", 30, top=0)

    def drop_page(self, p):
        card = self.card("Motion", span=2)
        self.choices(card, [(False, "Single ring"), (True, "Double ring")], p["echo"],
                     lambda v: self.change(p, echo=v))
        self.speed(card, p, "Ripple speed", "seconds to cross", 30)
        self.info = self.label(card, "", 9, WARN)
        self.info.pack(anchor="w", pady=(self.px(6), 0))

    def music_page(self, p):
        card = self.card("Playback", span=2)
        self.graph = tk.Canvas(card, height=self.px(76), bg=CARD, highlightthickness=0)
        self.graph.pack(fill="x")
        self.bars = [self.graph.create_rectangle(0, 0, 0, 0, width=0) for _ in range(110)]
        for hz, text in ((30, "30 Hz"), (100, "100"), (300, "300"), (1000, "1k"), (3000, "3k"), (10000, "10k")):
            self.graph.create_text(self.px(862 * math.log(hz / 30) / math.log(20000 / 30)), self.px(76), text=text,
                                   anchor="sw", fill=MUTED, font=(FONT, 7))
        self.info = self.label(card, "", 9, MUTED)
        self.info.pack(anchor="w", pady=(self.px(4), self.px(8)))
        self.choices(card, [(.055, "Fast"), (.14, "Balanced"), (.32, "Smooth")], p["release"],
                     lambda v: self.change(p, release=v))

        def gain(position):
            self.set(p, "gain", round(position * 48 / 10000) - 18)
            return f"{p['gain']:+d} dB"
        self.slider(card, "Sensitivity", round((p["gain"] + 18) * 10000 / 48), gain)

    def aurora_page(self, p):
        card = self.card("Motion")
        motion = "fixed" if p["constant"] else "steps" if p["hold"] else "drift" if p["independent"] else "wave"

        def set_motion(value):
            updates = dict(constant=value == "fixed")
            if value != "fixed":
                updates.update(hold=value == "steps", independent=value != "wave")
            self.change(p, **updates)
        self.choices(card, [("drift", "Drift"), ("wave", "Cycle"), ("steps", "Steps"), ("fixed", "Fixed")],
                     motion, set_motion)
        if motion in ("steps", "fixed"):
            row = self.line(card, 8)
            self.button(row, "Per key", lambda: self.change(p, per_key=not p["per_key"]), p["per_key"], 9).pack(side="left")
            if motion == "steps":
                self.button(row, "Fade", lambda: self.change(p, fade=not p["fade"]), p["fade"], 9).pack(
                    side="left", padx=self.px(6))
            else:
                self.button(row, "Reshuffle", lambda: self.set(p, "constant_seed", p["constant_seed"] + 1), size=9).pack(
                    side="left", padx=self.px(6))
        unit = {"drift": "seconds per fade", "wave": "seconds per cycle", "steps": "seconds per step",
                "fixed": "seconds to reshuffle"}[motion]
        self.speed(card, p, "Speed", unit, 30)
        if motion != "fixed":
            def chance(position):
                amount = round(position / 100)
                self.set(p, "randomness", amount)
                self.set(p, "random_next", amount > 0)
                return f"{amount}% random" if amount else "In palette order"
            self.slider(card, "Next color", (p["randomness"] if p["random_next"] else 0) * 100, chance, top=6)
        self.mousepad(p)

    def mousepad(self, p):
        pad = p["pad"]
        card = self.card("Mousepad", column=1)
        self.choices(card, [("shared", "Match"), ("key", "Follow key"), ("cycle", "Own cycle"), ("solid", "Solid")],
                     pad["mode"], lambda v: self.change(pad, mode=v))
        if pad["mode"] == "shared":
            mirrors = p["constant"] or p["hold"] or p["random_next"]
            self.label(card, "Mirrors the H key." if mirrors else "Uses the keyboard's colors and speed.",
                       10, MUTED).pack(anchor="w", pady=self.px(10))
        elif pad["mode"] == "key":
            self.label(card, "Click a key in the preview to follow it.", 10, MUTED).pack(anchor="w", pady=self.px(10))
        elif pad["mode"] == "cycle":
            self.speed(card, pad, "Speed", "seconds per cycle", 60, top=8)
            self.swatches(card, pad["colors"], "pad", 7, 7)
            self.button(self.tools, "Random order", lambda: self.change(pad, shuffle=not pad["shuffle"]),
                        pad["shuffle"], 9).pack(side="left", padx=self.px(6))
        else:
            self.swatches(card, [pad["solid"]], "solid", 1, 1, fixed=True,
                          store=lambda _, color: self.set(pad, "solid", color))

    def palette(self, title, colors, key, row, fixed=False):
        card = self.card(title, span=2, row=row)
        self.swatches(card, colors, key, PER_ROW, PER_PAGE, fixed)
        if not fixed:
            self.tools.pack_forget()
            self.tools.place(relx=1, x=-self.px(136), y=0, anchor="ne")
        self.button(card, "Reset this style", self.reset, size=9).place(relx=1, y=0, anchor="ne")

    def swatches(self, parent, colors, key, per_row, per_page, fixed=False, store=None):
        """Color tiles: click to edit, x to remove. `store(i, color)` replaces the default edit."""
        page, pages = self.part(key, len(colors), per_page)

        def edit(i):
            chosen = self.ask_color(colors[i])
            if chosen is None:
                return
            if store:
                store(i, chosen)
            else:
                colors[i] = chosen
                self.save()
            self.show(self.page)

        def remove(i):
            del colors[i]
            self.save()
            self.show(self.page)

        def add():
            chosen = self.ask_color(colors[-1])
            if chosen is not None:
                colors.append(chosen)
                self.turned[key] = (len(colors) - 1) // per_page
                self.save()
                self.show(self.page)

        grid = self.line(parent, 6)
        for n, i in enumerate(range(page * per_page, min(len(colors), (page + 1) * per_page))):
            cell = tk.Frame(grid, bg=CARD)
            cell.grid(row=n // per_row, column=n % per_row, padx=(0, self.px(6)), pady=(0, self.px(6)))
            color = hexa(colors[i])
            self.button(cell, color[1:].upper(), lambda i=i: edit(i), size=8, width=7, padx=0, pady=self.px(7), bg=color,
                        fg=ink(colors[i]), activebackground=color, activeforeground=ink(colors[i]),
                        highlightbackground=LINE).pack()
            if not fixed:
                self.button(cell, "×", lambda i=i: remove(i), size=10, padx=0, pady=0, bg=CARD, fg=MUTED,
                            highlightbackground=CARD, state="normal" if len(colors) > 1 else "disabled").pack(fill="x")
        if fixed:
            return
        foot = self.tools = self.line(parent)
        self.button(foot, "+ Add color", add, size=9).pack(side="left")
        self.turner(foot, key, page, pages, 12)

    def ask_color(self, value):
        chosen = colorchooser.askcolor(color=hexa(value), parent=self.root, title="Choose a color")[1]
        return int(chosen[1:], 16) if chosen else None

    def reset(self):
        if messagebox.askyesno("Reset this style", f"Reset {settings.STYLES[self.page][1]} to its original settings?",
                               parent=self.root):
            self.data[self.page] = copy.deepcopy(settings.DEFAULTS[self.page])
            self.save()
            self.show(self.page)

    def settings_page(self):
        app = self.data["app"]
        card = self.card("Lights", span=2)
        self.label(card, "Turn off when the computer is idle", 10, MUTED).pack(anchor="w", pady=(0, self.px(6)))
        self.choices(card, [(0, "Never"), (5, "5 min"), (15, "15 min"), (30, "30 min"), (60, "1 hour")],
                     app["idle_minutes"], lambda v: self.change(app, idle_minutes=v))
        card = self.card("This computer", span=2, row=1)
        row = self.line(card)
        if sys.platform != "win32":
            from ..system import desktop
            on = desktop.starts_at_login()

            def login():
                try:
                    desktop.start_at_login(not on)
                except OSError as error:
                    self.note(f"Could not change login startup: {error.strerror}", WARN)
                    return
                self.show("settings")
            self.button(row, "Start at login: " + ("on" if on else "off"), login, on).pack(
                side="left", padx=(0, self.px(6)))
        self.button(row, "Export settings...", self.export).pack(side="left", padx=(0, self.px(6)))
        self.button(row, "Import settings...", self.load_file).pack(side="left")
        self.label(card, f"Settings and status.log are in {settings.FOLDER}", 9, MUTED).pack(
            anchor="w", pady=(self.px(10), 0))

    def export(self):
        self.export_as("v4-lighting.json", self.data, "Settings exported")

    def export_as(self, name, data, done):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", initialfile=name, filetypes=JSON)
        if path:
            try:
                settings.write(path, json.dumps(data, indent=2))
                self.note(done)
            except OSError as error:
                self.note(f"Could not export: {error.strerror}", WARN)

    def load_file(self):
        self.ask_file(self.import_from)

    def ask_file(self, use):
        path = filedialog.askopenfilename(parent=self.root, filetypes=JSON)
        if path:
            use(path)

    def import_from(self, path):
        try:
            data, problems = settings.read(path)
        except (OSError, ValueError) as error:
            self.note(f"Could not import: {error}", WARN)
            return
        self.data = settings.combine(self.data, data)
        self.save()
        self.show(self.page)
        self.warn_import("Some values were invalid. Styles use their defaults, profiles and rules were left out:", problems)

    def warn_import(self, text, problems):
        if problems:
            more = f" and {len(problems) - 12} more" if len(problems) > 12 else ""
            messagebox.showwarning("Import", f"{text}\n{', '.join(problems[:12])}{more}", parent=self.root)

    # Live preview

    def touch(self, event):
        """A click on a key, or dragging across keys, presses them for the lights. Nothing is typed anywhere."""
        hit = {tag for item in self.preview.find_overlapping(event.x, event.y, event.x, event.y)
               for tag in self.preview.gettags(item)}
        place = next((place for place in self.keys if "key%d_%d" % place in hit), None)
        if place == self.touched:
            return
        self.touched = place
        if place is None:
            return
        self.presses.send(place)
        self.follow(place)
        if self.page in settings.STYLES and self.page != "drop" and not self.followed:
            color = self.painted.get(place)
            self.note(f"{self.preview.itemcget(self.legends[place], 'text') or 'Space'}: "
                      f"{'no light' if color is None else '#%06X' % color}. "
                      "This style does not react to keys. Water Drop does.")

    def follow(self, place):
        if self.page == "aurora" and self.data["aurora"]["pad"]["mode"] == "key" and place[1] < 22:
            self.set(self.data["aurora"]["pad"], "key", list(place))
            self.mark_followed()

    def mark_followed(self):
        pad = self.data["aurora"]["pad"]
        active = self.page == "aurora" and pad["mode"] == "key"
        self.followed = tuple(pad["key"]) if active else None
        self.preview.config(cursor="hand2" if active or self.page == "drop" else "")
        self.painted.clear()

    def paint(self, place, value):
        if self.painted.get(place, "") == value:
            return
        self.painted[place] = value
        color = UNLIT if value is None else hexa(value)
        self.preview.itemconfigure(self.keys[place], fill=color, outline=TEXT if place == self.followed else color)
        self.preview.itemconfigure(self.legends[place], fill=MUTED if not value else ink(value))

    def tick(self):
        """Show the newest frame, follow outside changes and keep the service running."""
        if ipc.receive("close"):
            self.close()
            return
        if ipc.receive("raise"):
            self.come_forward()
        self.reload()
        selected = settings.selected()
        if selected != self.shown:
            self.show(selected)
        now = time.monotonic()
        frame = self.live.read()
        if frame is not None and now - 2 < frame["stamp"] <= now:
            self.draw(frame)
        elif frame is not None or now - self.started > 5:
            if now - self.started > 5:
                if self.started:  # it started but shows nothing: an older version may be in the way
                    ipc.send("quit")
                self.started = now
                self.root.after(300, ipc.start_service)
            self.status_text = None
            self.status.config(text="●  Starting the lights...", fg=MUTED)
            self.blank()
        self.devices.follow(frame)
        self.root.after(33, self.tick)

    def come_forward(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def blank(self):
        for place in self.keys:
            self.paint(place, None)
        self.preview.itemconfigure(self.pad, outline=UNLIT)

    def draw(self, frame):
        if frame["style"] == "off":
            self.status_text = None
            self.status.config(text="●  Released", fg=MUTED)
            self.show_fix(None, "")
            self.blank()
            return
        text = f"●  {frame['status']}" + ("" if frame["ready"] else ". Preview only.") + (
            ". Asleep." if frame["asleep"] else "")
        if "rule" in frame:
            app, target = frame["rule"]
            text = f"{text.rstrip('.')}. {settings.target_name(target)} for {app}."
        if text != self.status_text:
            self.status_text = text
            self.status.config(text=self.fit(text, 640, bold=True), fg=ACCENT if frame["ready"] else WARN)
        self.show_fix(frame["fix"], frame["info"] if frame["ready"] and frame["info"] else frame["status"])
        for row, column in self.keys:
            self.paint((row, column), frame["keys"][row][column])
        self.preview.itemconfigure(self.pad, outline="#%02x%02x%02x" % tuple(frame["pad"]))
        if self.info and frame["style"] == self.page:
            peak = frame.get("peak")  # None until playback is being read
            extra = "" if peak is None else f"   Peak {peak:,.0f} Hz" if peak else "   No sound playing"
            self.info.config(text=frame["info"] + extra)
        if self.graph and "bands" in frame:
            colors = self.data["music"]["colors"]
            for i, height in enumerate(frame["bands"]):
                x = self.px(i * 7.8)
                self.graph.coords(self.bars[i], x, self.px(60 - 58 * height), x + self.px(6), self.px(60))
                self.graph.itemconfigure(self.bars[i], fill="#%02x%02x%02x" % gradient(colors, height))


def run():
    lock = ipc.single_instance("Window")
    if not lock:
        ipc.send("raise")
        return
    ipc.receive("raise"), ipc.receive("close")  # drop requests left from an earlier run
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk(className="V4-lighting")
    App(root)
    root.mainloop()
