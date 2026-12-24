"""The Desk page: the user arranges devices the way they stand, and sees their lights live."""
import copy
import itertools
import json
import math
import re
import time
import tkinter as tk
from dataclasses import replace
from types import SimpleNamespace

from ...core import desk, layout, scene, settings
from ..window import ACCENT, BG, CARD, DARK, FONT, LINE, MUTED, RAISED, SIDE, TEXT, UNLIT, WARN

INCH = 25.4
STEPS = 100  # undo
DIM, DARK_DESK = int(UNLIT[1:], 16), int(SIDE[1:], 16)
WIDTHS = {key[1:3]: key[4] for key in layout.KEYS}  # of the BlackWidow's keys, as a Led has no size


def mix(value, other, share):
    """`share` of the first color over the second."""
    return sum(round((value >> s & 255) * share + (other >> s & 255) * (1 - share)) << s for s in (0, 8, 16))


def rounded(width, height, radius):
    w, h, r = width, height, min(radius, width / 2, height / 2)
    return ((r, 0), (r, 0), (w - r, 0), (w - r, 0), (w, 0), (w, r), (w, r), (w, h - r), (w, h - r), (w, h), (w - r, h),
            (w - r, h), (r, h), (r, h), (0, h), (0, h - r), (0, h - r), (0, r), (0, r), (0, 0))


def to_mm(text, unit):
    """The number in a text such as "12.5" or "4 in", in mm. NaN if there is none."""
    text = text.strip().lower()
    unit = next((u for u in ("mm", "in") if text.endswith(u)), unit)
    try:
        return float(text.removesuffix(unit)) * (INCH if unit == "in" else 1)
    except ValueError:
        return math.nan


def to_text(value, unit):
    text = f"{value / INCH:.2f}" if unit == "in" else f"{value:.1f}"
    return "0" if float(text) == 0 else text.rstrip("0").rstrip(".")


class Drawing:
    """The canvas items of one device. They are made once and then only moved and recolored."""
    def __init__(self, page, device, entry):
        px, view = page.app.px, page.view
        self.model, self.shape = device, page.shape(entry)
        self.device, self.line = device, None
        if device.kind == "strip":
            self.device, body, self.line = desk.strip(device, entry)
        else:
            body = rounded(device.width, device.height, min(device.width, device.height) * {
                "mouse": .48, "headset": .4}.get(device.kind, 0) or 9)
        device = self.device
        self.tag, self.placed, self.on = f"device{next(page.serial)}", None, None
        self.items, outlines, self.parts = [], [], []

        def add(points, make=view.create_polygon, **options):
            outlines.append(scene.Led(0, 0, tuple(points)))
            self.items.append(make([0] * 2 * len(points), tags=self.tag, **options))
            return self.items[-1]
        stroke = dict(fill="", smooth=self.line is None)
        rings = {i for i, led in enumerate(device.leds) if len(led.points) > 1 and self.is_ring(led.points)}
        glows = {i: add(body, width=px(9), **stroke) for i in rings}  # below the body, so it falls on the desk
        self.body = add(body, fill=CARD if device.kind == "mousepad" else BG, outline=LINE, smooth=self.line is None,
                        width=px(1))
        widths = WIDTHS if device.leds == scene.BLACKWIDOW_V4.leds else {}
        singles = [led.points[0] for led in device.leds if len(led.points) == 1 and (led.row, led.column) not in widths]
        pitch = min((math.dist(a, b) for i, a in enumerate(singles) for b in singles[:i] if a != b), default=16)
        square = device.kind in ("keyboard", "laptop", "strip")
        for i, led in enumerate(device.leds):
            if i in rings:
                self.parts.append([(glows[i], "-outline", .4), (add(body, width=px(3), **stroke), "-outline", 1)])
            elif len(led.points) > 1:
                line = dict(make=view.create_line, capstyle="round", joinstyle="round")
                self.parts.append([(add(led.points, width=px(9), **line), "-fill", .4),
                                   (add(led.points, width=px(3), **line), "-fill", 1)])
            else:
                (x, y), wide = led.points[0], widths.get((led.row, led.column))
                b = (scene.KEY if wide else min(scene.KEY if square else 16, pitch)) * .43
                a = b + ((wide or 1) - 1) * scene.KEY / 2
                self.parts.append([(add(((x - a, y - b), (x + a, y - b), (x + a, y + b), (x - a, y + b)),
                                        smooth=not square), "-fill", 1)])
        self.outline = replace(device, leds=tuple(outlines))
        self.label = view.create_text(0, 0, text=device.name, fill=MUTED, font=(FONT, 8), tags=self.tag)
        left, _, right, _ = view.bbox(self.label)
        self.name_width, self.named = right - left, None
        self.lit = [-1] * len(self.parts)
        self.paint(page, None)

    def hit(self, x, y, near):
        """Whether a point, seen from the device's top left corner, is on it. `near` makes thin strips easy to hit."""
        if self.line is None:
            return 0 <= x <= self.device.width and 0 <= y <= self.device.height
        return any(math.dist((x, y), (min(max(x, min(a, c)), max(a, c)), min(max(y, min(b, d)), max(b, d))))
                   <= max(near, self.model.height / 2) for (a, b), (c, d) in zip(self.line, self.line[1:]))

    def is_ring(self, points):
        """True if the points run around the whole device, as on a mousepad with one light."""
        w, h = self.device.width, self.device.height
        return all(min(x, w - x, y, h - y) <= 1 for x, y in points) and all(
            any(near(x, y) for x, y in points) for near in (lambda x, y: x <= 1, lambda x, y: x >= w - 1,
                                                            lambda x, y: y <= 1, lambda x, y: y >= h - 1))

    def place(self, page, entry):
        state = entry["x"], entry["y"], entry["angle"], page.view_state
        if state != self.placed:
            self.placed = state
            for item, (_, points) in zip(self.items, scene.on_desk(self.outline, scene.Place(*state[:3]))):
                page.view.coords(item, page.flat(points))
            self.half = desk.reach(self.device, entry["angle"])
            x, y = page.to_view(entry["x"], entry["y"] + self.half[1])
            page.view.coords(self.label, x, y + page.app.px(-12 if self.device.kind == "mousepad" else 14))
            self.named = None
        roomy = 2 * self.half[0] * page.view_state[0] >= self.name_width and not entry.get("bends")
        named = roomy or entry["id"] in page.chosen
        if named != self.named:  # other names would run into the neighbors
            self.named = named
            page.view.itemconfigure(self.label, state="normal" if named else "hidden")
        if entry["on"] != self.on:
            self.on = entry["on"]
            page.view.itemconfigure(self.body, dash=() if self.on else (4, 4))
            page.view.itemconfigure(self.label, text=self.device.name + ("" if self.on else " (off)"))

    def paint(self, page, colors):
        colors = colors if colors and self.on else ()
        call, view = page.view.tk.call, page.view._w
        for i, old in enumerate(self.lit):
            value = colors[i] if i < len(colors) else None
            if value != old:
                self.lit[i] = value
                for item, option, share in self.parts[i]:
                    shown = DIM if value is None else value
                    shown = shown if share == 1 else mix(shown, DARK_DESK, share)
                    call(view, "itemconfigure", item, option, f"#{shown:06x}")


class Desk:
    """Made once by the window. page() builds it, follow() keeps it live, leave() ends it; undo outlives all three.

    press(x, y) is called with a desk point in mm, identify(device id) when a device should blink.
    """
    def __init__(self, app, press, identify):
        self.app, self.press, self.identify = app, press, identify
        self.known, self.chosen, self.undone, self.redone = {}, [], [], []  # chosen: device ids, the main one last
        self.view, self.touch, self.serial = None, False, itertools.count()

    @property
    def data(self):
        return self.app.data["desk"]

    @property
    def now(self):
        return self.data["arrangements"][self.data["current"]]

    @property
    def entry(self):
        """The saved entry of the main selected device, or None when no device is connected."""
        return next((e for e in self.now["devices"] if self.chosen and e["id"] == self.chosen[-1]), None)

    def page(self):
        self.drawings, self.frames, self.fields = {}, [], {}
        self.zoom, self.middle, self.view_state, self.area = 1., (0, 0), None, None
        self.drag = self.group = self.listed = self.last_press = self.grid_state = self.naming = None
        self.edited = self.ripple = 0.
        self.build()
        self.set_devices(list(self.known.values()))

    def follow(self, devices, colors):
        """Called for every frame: the connected devices and {id: [0xRRGGBB for each LED, in the order of device.leds]}."""
        if devices != list(self.known.values()):
            self.known = {device.id: device for device in devices}
            if self.view:
                self.set_devices(devices)
        if self.view:
            self.paint(colors)

    def leave(self):
        """Before the page goes away: keep what was typed but not confirmed."""
        if self.view:
            self.commit()
            self.view = None

    # Building

    def build(self):
        app, px = self.app, self.app.px
        app.body.rowconfigure(0, weight=1)
        frame = tk.Frame(app.body, bg=BG)
        frame.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(px(12), 0))
        side = tk.Frame(frame, bg=CARD, padx=px(14), pady=px(12), width=px(262))
        side.pack(side="right", fill="y", padx=(px(12), 0))
        side.pack_propagate(False)
        main = tk.Frame(frame, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        self.build_tools(app.line(main))
        foot = app.line(main)
        foot.pack_configure(side="bottom", pady=(px(8), 0))
        view = self.view = tk.Canvas(main, width=1, height=1, bg=BG, takefocus=1, highlightthickness=px(1),
                                     highlightbackground=BG, highlightcolor=TEXT)
        view.pack(fill="both", expand=True, pady=(px(8), 0))
        self.build_foot(foot)
        self.build_side(side)
        self.top = view.create_rectangle(0, 0, 0, 0, fill=SIDE, outline=LINE, width=px(1))
        self.guides = [view.create_line(0, 0, 0, 0, fill=ACCENT, state="hidden") for _ in "xy"]
        self.ring = view.create_oval(0, 0, 0, 0, outline=TEXT, width=px(1), state="hidden")
        self.stem = view.create_line(0, 0, 0, 0, fill=ACCENT, width=px(2), tags="selected")
        self.handle = view.create_oval(0, 0, 0, 0, fill=ACCENT, outline=BG, width=px(2), tags="selected")
        self.empty = view.create_text(0, 0, text="No devices connected", fill=MUTED, font=(FONT, 11))
        self.bind(frame)

    def tool(self, line, text, command, gap=4, **options):
        px = self.app.px
        button = self.app.button(line, text, command, size=9, padx=px(9), **options)
        button.pack(side="left", padx=(0, px(gap)))
        return button

    def build_tools(self, line):
        px = self.app.px
        self.name_place = tk.Frame(line, bg=BG)
        self.name_place.pack(side="left", padx=(0, px(14)))
        self.names = tk.Menubutton(self.name_place, bg=RAISED, fg=TEXT, activebackground=LINE, activeforeground=TEXT,
                                   relief="flat", bd=0, padx=px(9), pady=px(7), takefocus=1, highlightthickness=px(1),
                                   highlightbackground=RAISED, highlightcolor=TEXT, cursor="hand2", font=(FONT, 9, "bold"))
        self.names.pack()
        self.menu = tk.Menu(self.names, tearoff=False, bg=RAISED, fg=TEXT, activebackground=ACCENT, bd=0,
                            activeforeground=DARK, disabledforeground="#5b6677", relief="flat", selectcolor=TEXT,
                            font=(FONT, 10), postcommand=self.fill_menu)
        self.names.config(menu=self.menu)
        self.move_button = self.tool(line, "Arrange", lambda: self.set_touch(False))
        self.touch_button = self.tool(line, "Touch", lambda: self.set_touch(True), 14)
        self.undo_button = self.tool(line, "Undo", self.undo)
        self.redo_button = self.tool(line, "Redo", self.redo, 14)
        self.snap_button = self.tool(line, "Snap", self.toggle_snap)
        self.tool(line, "−", lambda: self.magnify(.8))
        self.tool(line, "+", lambda: self.magnify(1.25))
        self.tool(line, "Fit", self.fit)
        self.tool(line, "Reset", self.reset, 0)

    def build_foot(self, line):
        app, px = self.app, self.app.px
        app.label(line, "Desk", 9, MUTED).pack(side="left", padx=(0, px(8)))
        self.field(line, "width").pack(side="left")
        app.label(line, " × ", 9, MUTED).pack(side="left")
        self.field(line, "depth").pack(side="left", padx=(0, px(8)))
        self.units = {unit: self.tool(line, unit, lambda u=unit: self.set_unit(u), pady=px(3)) for unit in ("mm", "in")}
        self.hint = app.label(line, "", 8, MUTED)
        self.hint.pack(side="right")

    def build_side(self, side):
        app, px = self.app, self.app.px
        app.label(side, "Devices", 12, bold=True).pack(anchor="w", pady=(0, px(6)))
        low = tk.Frame(side, bg=CARD)
        low.pack(side="bottom", fill="x")
        self.list = tk.Listbox(side, height=1, bg=CARD, fg=TEXT, selectbackground=ACCENT, selectforeground=DARK, bd=0,
                               relief="flat", activestyle="none", exportselection=False, selectmode="extended",
                               highlightthickness=px(1), highlightbackground=CARD, highlightcolor=TEXT, font=(FONT, 10))
        self.list.pack(fill="both", expand=True)
        self.titles = {}
        self.build_way(low)

        def row(*keys):
            line = tk.Frame(low, bg=CARD)
            line.columnconfigure((0, 1, 2), weight=1, uniform="field")
            for i, key in enumerate(keys):
                wide = 2 if key == "bends" else 1
                self.titles[key] = app.label(line, "", 8, MUTED)
                self.titles[key].grid(row=0, column=i, columnspan=wide, sticky="w")
                self.field(line, key).grid(row=1, column=i, columnspan=wide, sticky="ew",
                                           padx=(0, 0 if i + wide == 3 else px(6)))
            return line
        self.place_row, self.strip_row = row("x", "y", "angle"), row("length", "bends")
        app.button(self.strip_row, "Run it around the desk", self.wrap, size=9, padx=0, pady=px(5)).grid(
            row=2, columnspan=3, sticky="ew", pady=(px(6), 0))
        self.place_row.pack(fill="x", pady=(px(5), 0))
        grid = tk.Frame(low, bg=CARD)
        grid.pack(fill="x", pady=(px(2), 0))
        grid.columnconfigure((0, 1, 2), weight=1, uniform="button")
        self.device_buttons = {}
        for i, (key, text, command) in enumerate((
                ("left", "Turn left", lambda: self.turn(-90)), ("right", "Turn right", lambda: self.turn(90)),
                ("identify", "Identify", self.blink), ("front", "To front", lambda: self.restack(True)),
                ("back", "To back", lambda: self.restack(False)), ("on", "Lights: on", self.toggle_on))):
            button = self.device_buttons[key] = app.button(grid, text, command, size=9, padx=0, pady=px(5))
            button.grid(row=i // 3, column=i % 3, sticky="ew", pady=(px(6), 0), padx=(0, 0 if i % 3 == 2 else px(6)))

    def build_way(self, parent):
        """How the selected device takes part in effects, and its own brightness."""
        app, px = self.app, self.app.px
        line = app.line(parent, 5)
        line.columnconfigure((0, 1, 2), weight=1, uniform="way")
        self.ways, self.way_line = {}, line
        for i, (way, text) in enumerate((("flow", "In order"), ("mirror", "Together"), ("own", "Own"))):
            self.ways[way] = app.button(line, text, lambda w=way: self.behave(mode=w), size=9, padx=0, pady=px(5))
            self.ways[way].grid(row=0, column=i, sticky="ew", padx=(0, 0 if i == 2 else px(6)))
        self.style_names = {name: style for style, (_, name, _) in settings.STYLES.items()}
        self.own_style = tk.StringVar()
        self.style_box = app.picker(parent, self.own_style, list(self.style_names), 20)
        self.style_box.bind("<<ComboboxSelected>>", lambda _: self.behave(style=self.style_names[self.own_style.get()]))
        self.way_text = app.label(parent, "", 8, MUTED)
        self.way_text.pack(anchor="w", pady=(px(4), 0))
        head = app.line(parent, 5)
        app.label(head, "Brightness", 9, MUTED).pack(side="left")
        self.own_percent = app.label(head, "", 9, ACCENT, True)
        self.own_percent.pack(side="right")
        self.own_brightness = tk.Scale(head, from_=0, to=100, showvalue=False, orient="horizontal", bg=ACCENT, troughcolor=RAISED,
                                       activebackground=TEXT, sliderrelief="flat", relief="flat", sliderlength=px(16),
                                       width=px(11), bd=0, highlightthickness=px(1), highlightbackground=CARD, highlightcolor=TEXT,
                                       command=lambda v: self.behave(brightness=int(float(v))))
        self.own_brightness.pack(side="left", fill="x", expand=True, padx=px(8))

    def behave(self, **updates):
        e = self.entry
        if not e:
            return
        ways = self.app.data["devices"]
        new = {**settings.DEVICE, **ways.get(e["id"], {}), **updates}
        if new != ways.get(e["id"], settings.DEVICE):
            ways[e["id"]] = new
            self.app.save()
        self.show_way()

    def show_way(self):
        e, app = self.entry, self.app
        way = app.data["devices"].get(e["id"], settings.DEVICE) if e else settings.DEVICE
        main = bool(e) and e["id"] == scene.BLACKWIDOW_V4.id
        for name, button in self.ways.items():
            on = bool(e) and name == way["mode"]
            button.config(bg=ACCENT if on else RAISED, fg=DARK if on else TEXT, highlightbackground=ACCENT if on else RAISED,
                          activebackground=ACCENT if on else LINE, activeforeground=DARK if on else TEXT,
                          state="normal" if e and not (main and name == "mirror") else "disabled")
        self.way_text.config(text={"flow": "Effects reach it when they get to its place.", "own": "",
                                   "mirror": "Shows the keyboard's color at the same moment."}[way["mode"]])
        shown, hidden = (self.style_box, self.way_text) if way["mode"] == "own" else (self.way_text, self.style_box)
        self.own_style.set(settings.STYLES[way["style"]][1])
        if not shown.winfo_manager():
            hidden.pack_forget()
            shown.pack(anchor="w", fill="x" if shown is self.style_box else "none", pady=(app.px(4), 0), after=self.way_line)
        self.own_brightness.config(state="normal" if e else "disabled")
        self.own_brightness.set(way["brightness"])
        self.own_percent.config(text=f"{way['brightness']}%")

    def entry_box(self, parent, **options):
        px = self.app.px
        return tk.Entry(parent, bg=RAISED, fg=TEXT, insertbackground=TEXT, relief="flat", bd=px(4), highlightcolor=TEXT,
                        highlightthickness=px(1), highlightbackground=RAISED, disabledbackground=CARD,
                        disabledforeground=MUTED, selectbackground=ACCENT, selectforeground=DARK, font=(FONT, 10), **options)

    def field(self, parent, key):
        box = self.entry_box(parent, width=6)
        self.fields[key] = [box, ""]  # and the text last shown, to tell an edit from a rounded value
        for event in ("<Return>", "<KP_Enter>"):
            box.bind(event, lambda _: (self.commit(), box.select_range(0, "end")))
        box.bind("<FocusIn>", lambda _: box.select_range(0, "end"))  # so typing replaces the value
        box.bind("<FocusOut>", lambda _: self.view and self.commit())
        box.bind("<Escape>", lambda _: self.show_fields(True))
        return box

    def bind(self, frame):
        view, root = self.view, self.app.root
        view.bind("<Configure>", lambda _: self.refresh())
        view.bind("<Button-1>", self.on_down)
        view.bind("<Button-2>", self.on_pan)
        for n in (1, 2):
            view.bind(f"<B{n}-Motion>", self.on_drag)
            view.bind(f"<ButtonRelease-{n}>", self.on_up)
        view.bind("<Motion>", self.on_hover)
        view.bind("<Button-4>", lambda e: self.magnify(1.25, e.x, e.y))
        view.bind("<Button-5>", lambda e: self.magnify(.8, e.x, e.y))
        view.bind("<MouseWheel>", lambda e: self.magnify(1.25 if e.delta > 0 else .8, e.x, e.y))
        for key, x, y in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            view.bind(f"<{key}>", lambda _, x=x, y=y: self.nudge(x, y))
            view.bind(f"<Shift-{key}>", lambda _, x=x, y=y: self.nudge(10 * x, 10 * y))
            view.bind(f"<Control-{key}>", lambda _: None)  # the window's own shortcuts, such as brightness
        for key, action in {
                "<bracketleft>": lambda: self.turn(-1), "<bracketright>": lambda: self.turn(1), "r": lambda: self.turn(90),
                "R": lambda: self.turn(-90), "<Prior>": lambda: self.restack(True), "<Next>": lambda: self.restack(False),
                "<space>": self.press_selected, "<plus>": lambda: self.magnify(1.25), "<equal>": lambda: self.magnify(1.25),
                "<minus>": lambda: self.magnify(.8), "0": self.fit}.items():
            view.bind(key, lambda _, a=action: a())
        self.list.bind("<<ListboxSelect>>", self.on_list)
        # Tk sends keys only to the focused widget, so every widget of the page also gets the class V4Desk.
        root.bind_class("V4Desk", "<Control-z>", lambda _: self.undo())
        root.bind_class("V4Desk", "<Control-y>", lambda _: self.redo())
        root.bind_class("V4Desk", "<Control-Z>", lambda _: self.redo())
        root.bind_class("V4Desk", "<Button-1>", lambda e: e.widget is root.focus_get() or self.commit())
        widgets = [frame]
        for widget in widgets:
            widget.bindtags((*widget.bindtags(), "V4Desk"))
            widgets += widget.winfo_children()

    # Changing. Every change goes through `change`, which makes it one undo step and saves it.

    def snapshot(self):
        return json.dumps([self.data["current"], self.data["arrangements"]])

    def change(self, edit, group=None):
        """Run `edit`. Changes with the same `group` in quick succession, or in one drag, undo together."""
        before, now = self.snapshot(), time.monotonic()
        edit()
        if self.snapshot() == before:
            return
        if group is None or group != self.group or not (self.drag or now - self.edited < 1):
            self.undone.append(before)
            del self.undone[:-STEPS]
        self.redone.clear()
        self.group, self.edited = group, now
        self.refresh()
        self.app.save()

    def step(self, source, target):
        self.commit()
        while source and source[-1] == self.snapshot():  # a drag that ended where it began
            source.pop()
        if source and not self.drag:
            target.append(self.snapshot())
            self.data["current"], self.data["arrangements"] = json.loads(source.pop())
            self.group = None
            self.set_devices(list(self.known.values()))
            self.app.save()

    def undo(self):
        self.step(self.undone, self.redone)

    def redo(self):
        self.step(self.redone, self.undone)

    def set_devices(self, devices):
        """Show these connected devices. New ones get a free spot."""
        for name in [n for n in self.drawings if n not in self.known]:
            self.view.delete(self.drawings.pop(name).tag)
        before = self.snapshot()
        desk.fill(self.now, devices)
        if self.snapshot() != before:
            self.app.save()  # not an undo step: the user did nothing
        if not self.chosen or self.chosen[-1] not in self.known:
            self.drag = None
        self.chosen = [n for n in self.chosen if n in self.known] or [
            e["id"] for e in self.now["devices"] if e["id"] in self.known][-1:]
        self.refresh()

    def members(self):
        """The saved entries of all selected devices, from bottom to top."""
        return [e for e in self.now["devices"] if e["id"] in self.chosen]

    def spots(self):
        return {e["id"]: (e["x"], e["y"], e["angle"]) for e in self.members()}

    def move(self, start, dx, dy, group=None):
        """Move the selected devices together from `start`, no further than all of them can go."""
        def edit():
            ends = {n: desk.settle(self.now, self.drawings[n].device, x + dx, y + dy, a) for n, (x, y, a) in start.items()}
            right = min((ends[n]["x"] - x for n, (x, _, _) in start.items()), key=abs)
            down = min((ends[n]["y"] - y for n, (_, y, _) in start.items()), key=abs)
            for e in self.members():
                x, y, _ = start[e["id"]]
                e.update(x=round(x + right, 2), y=round(y + down, 2))
        if start:
            self.change(edit, group)

    def turn_to(self, start, angle, group=None):
        """Turn the main device to `angle`. Others selected with it turn around its center."""
        def edit():
            x0, y0, a0 = start[self.chosen[-1]]
            c, s = math.cos(math.radians(angle - a0)), math.sin(math.radians(angle - a0))
            for e in self.members():
                x, y, a = start[e["id"]]
                x, y = x0 + (x - x0) * c - (y - y0) * s, y0 + (x - x0) * s + (y - y0) * c
                e.update(desk.settle(self.now, self.drawings[e["id"]].device, x, y, a + angle - a0))
        if start:
            self.change(edit, group)

    def nudge(self, x, y):
        self.move(self.spots(), x, y, "nudge")
        self.reveal()

    def turn(self, angle):
        if self.entry:
            self.turn_to(self.spots(), self.entry["angle"] + angle, "turn" if abs(angle) == 1 else None)

    def restack(self, front):
        def edit():
            rest = [e for e in self.now["devices"] if e["id"] not in self.chosen]
            self.now["devices"] = rest + self.members() if front else self.members() + rest
        self.change(edit)

    def toggle_on(self):
        def edit():
            on = not self.entry["on"]
            for e in self.members():
                e["on"] = on
        if self.entry:
            self.change(edit)

    def wrap(self):
        e = self.entry
        self.change(lambda: e.update(desk.around(self.now, self.known[e["id"]], e.get("length", self.known[e["id"]].width))))

    def reset(self):
        """A sensible arrangement of what is connected. Unplugged devices keep their places."""
        def edit():
            old = {e["id"]: e for e in self.now["devices"]}
            self.now["devices"] = [e for e in self.now["devices"] if e["id"] not in self.known]
            devices = [replace(d, width=old[d.id].get("length", d.width)) if d.kind == "strip" else d
                       for d in self.known.values()]
            desk.fill(self.now, devices)
            for e in self.now["devices"]:
                e.update({key: old[e["id"]][key] for key in ("on", "length") if key in old[e["id"]]})
        self.change(edit)
        self.fit()

    def commit(self):
        """Take over what was typed into a field. Called on Return, on leaving it and before the page closes."""
        if self.naming:
            self.naming(True)
        for key, (box, shown) in self.fields.items():
            text = box.get()
            if text == shown:
                continue
            unit = "mm" if key == "angle" else self.data["unit"]
            parts = re.split(r"[,;\s]+", text) if key == "bends" else [text.replace(",", ".").rstrip("° ")]
            values = [to_mm(part, unit) for part in parts if part or key != "bends"]
            self.show_fields(True)
            if not all(map(desk.number, values)):
                self.app.note("Please enter distances such as 500, 1900." if key == "bends" else "Please enter a number.", WARN)
            elif key in ("x", "y"):
                self.move(self.spots(), **{"dx": 0, "dy": 0, "d" + key: values[0] - self.entry[key]})
            elif key == "angle":
                self.turn_to(self.spots(), values[0])
            else:
                self.change(lambda: self.resize(key, values))

    def resize(self, key, values):
        if key in ("width", "depth"):
            self.now[key] = desk.bounded(values[0], desk.WIDTHS if key == "width" else desk.DEPTHS)
        elif key == "length":
            self.entry["length"] = desk.bounded(values[0], desk.LENGTHS)
        else:
            self.entry["bends"] = desk.tidy_bends(values, self.length())
        desk.fill(self.now, list(self.known.values()))

    def length(self):
        return self.entry.get("length", self.known[self.entry["id"]].width)

    def set_unit(self, unit):
        self.commit()
        self.data["unit"] = unit
        self.app.save()
        self.refresh()

    def toggle_snap(self):
        self.data["snap"] = not self.data["snap"]
        self.app.save()
        self.refresh()

    def set_touch(self, touch):
        self.touch = touch
        self.refresh()

    # Named arrangements

    def fill_menu(self):
        self.commit()
        menu, count = self.menu, len(self.data["arrangements"])
        menu.delete(0, "end")
        self.choice = tk.StringVar(value=self.data["current"])
        for name in self.data["arrangements"]:
            menu.add_radiobutton(label=name, variable=self.choice, value=name, command=lambda n=name: self.switch(n))
        menu.add_separator()
        menu.add_command(label="New, copied from this one", command=self.add_arrangement,
                         state="normal" if count < desk.MOST["arrangements"] else "disabled")
        menu.add_command(label="Rename", command=self.ask_name)
        menu.add_command(label="Delete", command=self.delete_arrangement, state="normal" if count > 1 else "disabled")

    def switch(self, name):
        def edit():
            self.data["current"] = name
            desk.fill(self.now, list(self.known.values()))
        self.change(edit)
        self.fit()

    def add_arrangement(self):
        def edit():
            names = self.data["arrangements"]
            name = next(f"Desk {i}" for i in range(2, 99) if f"Desk {i}" not in names)
            names[name] = copy.deepcopy(self.now)
            self.data["current"] = name
        self.change(edit)
        self.ask_name()

    def delete_arrangement(self):
        def edit():
            del self.data["arrangements"][self.data["current"]]
            self.data["current"] = next(iter(self.data["arrangements"]))
            desk.fill(self.now, list(self.known.values()))
        self.change(edit)
        self.fit()

    def ask_name(self):
        """Put a text box in place of the name."""
        old = self.data["current"]
        box = self.entry_box(self.name_place, width=14)
        box.insert(0, old)
        box.select_range(0, "end")
        self.names.pack_forget()
        box.pack()
        box.focus_set()

        def finish(keep):
            self.naming, name = None, desk.tidy_name(box.get())
            box.destroy()
            self.names.pack()
            if not keep or name in ("", old):
                return
            if name in self.data["arrangements"]:
                self.app.note(f"There is already an arrangement named {name}.", WARN)
                return

            def edit():
                self.data["arrangements"] = {name if k == old else k: v for k, v in self.data["arrangements"].items()}
                self.data["current"] = name
            self.change(edit)
        self.naming = finish
        for event, keep in (("<Return>", True), ("<KP_Enter>", True), ("<Escape>", False)):
            box.bind(event, lambda _, k=keep: (finish(k), self.view.focus_set()))
        box.bind("<FocusOut>", lambda _: self.naming and finish(True))

    # Mouse

    def to_view(self, x, y):
        return self.flat(((x, y),))

    def to_desk(self, x, y):
        scale, middle_x, middle_y, width, height = self.view_state
        return (x - width / 2) / scale + middle_x, (y - height / 2) / scale + middle_y

    def flat(self, points):
        """Desk points as the flat list of canvas coordinates that Tk wants."""
        scale, middle_x, middle_y, width, height = self.view_state
        left, top = width / 2 - middle_x * scale, height / 2 - middle_y * scale
        return [v for x, y in points for v in (x * scale + left, y * scale + top)]

    def under(self, x, y):
        """What is at this point of the canvas: "turn", a device id or None."""
        if self.touch:
            return None
        if self.entry:
            left, top, right, bottom = self.view.coords(self.handle)
            if math.hypot(x - (left + right) / 2, y - (top + bottom) / 2) <= self.app.px(11):
                return "turn"
        x, y = self.to_desk(x, y)
        for e in reversed(self.now["devices"]):
            drawing = self.drawings.get(e["id"])
            if drawing:
                c, s = math.cos(math.radians(e["angle"])), math.sin(math.radians(e["angle"]))
                a, b = x - e["x"], y - e["y"]
                if drawing.hit(a * c + b * s + drawing.device.width / 2, b * c - a * s + drawing.device.height / 2,
                               self.app.px(5) / self.view_state[0]):
                    return e["id"]
        return None

    def on_hover(self, event):
        what = self.under(event.x, event.y)
        cursor = "crosshair" if what is None else "exchange" if what == "turn" else "fleur"
        if self.view["cursor"] != cursor:
            self.view.config(cursor=cursor)

    def on_pan(self, event):
        self.drag = SimpleNamespace(kind="pan", x=event.x, y=event.y, start=self.middle)

    def on_down(self, event):
        self.view.focus_set()
        self.commit()
        what, add = self.under(event.x, event.y), event.state & 1
        if what is None:
            self.drag = SimpleNamespace(kind="press")
            self.send_press(event, True)
            return
        if what != "turn":
            if add and what in self.chosen and len(self.chosen) > 1:
                self.chosen.remove(what)
                self.refresh()
                return
            keep = self.chosen if add or what in self.chosen else []
            self.select([n for n in keep if n != what] + [what])
        self.group = None
        self.drag = SimpleNamespace(kind="turn" if what == "turn" else "move", x=event.x, y=event.y, start=self.spots(),
                                    moved=False, add=add)

    def on_drag(self, event):
        drag, scale = self.drag, self.view_state[0]
        if not drag:
            return
        if drag.kind == "press":
            self.send_press(event)
            return
        dx, dy = event.x - drag.x, event.y - drag.y
        if drag.kind == "pan":
            self.middle = drag.start[0] - dx / scale, drag.start[1] - dy / scale
            self.refresh()
            return
        if not drag.moved and math.hypot(dx, dy) < self.app.px(3):
            return  # still a click
        drag.moved = True
        x0, y0, _ = drag.start[self.chosen[-1]]
        if drag.kind == "turn":
            x, y = self.to_desk(event.x, event.y)
            angle = math.degrees(math.atan2(x - x0, y0 - y))
            right = round(angle / 90) * 90
            self.turn_to(drag.start, right if self.data["snap"] and abs(angle - right) < 5 else round(angle), "drag")
            return
        x, y, lines = x0 + dx / scale, y0 + dy / scale, []
        if self.data["snap"]:
            x, y, lines = desk.snapped(self.now, self.known, self.chosen[-1], x, y, self.app.px(7) / scale, self.chosen)
        self.move(drag.start, x - x0, y - y0, "drag")
        self.show_guides(lines)

    def on_up(self, event):
        drag, self.drag, self.group = self.drag, None, None
        if drag and drag.kind == "move" and not drag.moved and not drag.add:
            self.select(self.chosen[-1:])
            self.send_press(event, True)
        self.show_guides(())
        self.refresh()

    def drop(self, x, y):
        """Report a press on the desk. There is no water beside it."""
        width, depth = desk.size(self.data)
        if abs(x) <= width / 2 and abs(y) <= depth / 2:
            self.last_press, self.ripple = (x, y), time.monotonic()
            self.press(round(x, 2), round(y, 2))

    def send_press(self, event, first=False):
        """A press where the pointer is, and while dragging one every 20 mm."""
        point = self.to_desk(event.x, event.y)
        if first or not self.last_press or math.dist(point, self.last_press) >= 20:
            self.drop(*point)

    def press_selected(self):
        if self.entry:
            self.drop(self.entry["x"], self.entry["y"])

    def select(self, names):
        self.chosen, self.group = names, None
        self.refresh()

    def on_list(self, _):
        names = [self.listed[i][0] for i in self.list.curselection()]
        self.commit()
        main = self.listed[self.list.index("active")][0] if self.listed else None
        self.select(sorted(names, key=lambda n: n == main) or self.chosen)
        self.reveal()

    def blink(self):
        if self.entry:
            self.app.note(f"{self.known[self.chosen[-1]].name} is blinking for 5 seconds.")
            self.identify(self.chosen[-1])

    # View

    def fit(self):
        self.zoom = 1.
        self.refresh()

    def magnify(self, factor, x=None, y=None):
        """Zoom, keeping the desk point under the pointer (or the selected device) where it is."""
        if x is None:
            x, y = self.to_view(*(self.entry["x"], self.entry["y"]) if self.entry else self.middle)
        point = self.to_desk(x, y)
        self.zoom = min(max(self.zoom * factor, 1.), 20.)
        self.refresh()
        moved = self.to_desk(x, y)
        self.middle = self.middle[0] + point[0] - moved[0], self.middle[1] + point[1] - moved[1]
        self.refresh()

    def reveal(self):
        """Scroll to the selected device if it left the view."""
        if self.entry:
            x, y = self.to_view(self.entry["x"], self.entry["y"])
            if not (0 < x < self.view_state[3] and 0 < y < self.view_state[4]):
                self.middle = self.entry["x"], self.entry["y"]
                self.refresh()

    def everything(self):
        """The box around the desk and all devices: left, top, right, bottom."""
        wide, deep = desk.size(self.data)
        found = [(0, 0, wide / 2, deep / 2), *(box[1:] for box in desk.boxes(self.now, self.known))]
        return (min(x - w for x, _, w, _ in found), min(y - h for _, y, _, h in found),
                max(x + w for x, _, w, _ in found), max(y + h for _, y, _, h in found))

    def shape(self, entry):
        return entry.get("length"), tuple(entry.get("bends", ()))

    def refresh(self):
        """Bring the page in line with the data. Cheap: only what changed is touched."""
        view, px = self.view, self.app.px
        width, height = view.winfo_width(), view.winfo_height()
        if width < 50:
            return  # not laid out yet; <Configure> follows
        if not self.area or self.zoom == 1 and not self.drag:  # the picture must not shrink under a moving hand
            self.area = self.everything()
        left, top, right, bottom = self.area
        margin = px(26)  # room for the turning handle of a device at the edge
        scale = min((width - 2 * margin) / (right - left), (height - 2 * margin) / (bottom - top)) * self.zoom
        self.middle = tuple((low + high) / 2 + min(max(at - (low + high) / 2, -free), free) for at, low, high, free in (
            (self.middle[0], left, right, (right - left) / 2 * (1 - 1 / self.zoom)),
            (self.middle[1], top, bottom, (bottom - top) / 2 * (1 - 1 / self.zoom))))
        self.view_state = scale, *self.middle, width, height
        self.draw_desk()
        entries = [e for e in self.now["devices"] if e["id"] in self.known]
        for e in entries:
            drawing, device = self.drawings.get(e["id"]), self.known[e["id"]]
            if not drawing or drawing.model != device or drawing.shape != self.shape(e):
                if drawing:
                    view.delete(drawing.tag)
                drawing = self.drawings[e["id"]] = Drawing(self, device, e)
                self.listed = None  # so it gets its place in the stack
            drawing.place(self, e)
        listed = [(e["id"], self.known[e["id"]].name + ("" if e["on"] else " (off)")) for e in reversed(entries)]
        if listed != self.listed:
            self.listed = listed
            for e in entries:
                view.tag_raise(self.drawings[e["id"]].tag)
            for item in ("selected", *self.guides, self.ring):
                view.tag_raise(item)
            seen = self.list.yview()[0]
            self.list.delete(0, "end")
            self.list.insert("end", *(f" {name}" for _, name in listed))
            self.list.yview_moveto(seen)
        self.show_selected()
        self.show_fields()
        self.show_buttons()

    def draw_desk(self):
        wide, deep = desk.size(self.data)
        view, state = self.view, (wide, deep, self.data["unit"], self.view_state)
        if state == self.grid_state:
            return
        self.grid_state = state
        view.coords(self.top, self.flat(((-wide / 2, -deep / 2), (wide / 2, deep / 2))))
        step = 100 if self.data["unit"] == "mm" else 4 * INCH
        across, down = (math.ceil(length / 2 / step) - 1 for length in (wide, deep))  # none on the edge itself
        lines = [((x * step, -deep / 2), (x * step, deep / 2)) for x in range(-across, across + 1)]
        lines += [((-wide / 2, y * step), (wide / 2, y * step)) for y in range(-down, down + 1)]
        items = view.find_withtag("grid")
        if len(items) != len(lines):
            view.delete("grid")
            items = [view.create_line(0, 0, 0, 0, fill=CARD, tags="grid") for _ in lines]
            view.tag_lower("grid")
            view.tag_lower(self.top)
        for item, line in zip(items, lines):
            view.coords(item, self.flat(line))
        view.coords(self.empty, self.to_view(0, 0))

    def show_selected(self):
        view, e, members = self.view, self.entry, self.members()
        while len(self.frames) < len(members):
            self.frames.append(view.create_polygon([0] * 8, fill="", outline=ACCENT, tags="selected"))
            view.tag_raise(self.handle)
        view.itemconfigure("selected", state="normal" if e and not self.touch else "hidden")
        view.itemconfigure(self.empty, state="hidden" if self.known else "normal")
        for item in self.frames[len(members):]:
            view.itemconfigure(item, state="hidden")
        unit = self.app.px(1) / self.view_state[0]
        for item, member in zip(self.frames, members):
            device, out = self.drawings[member["id"]].device, 5 * unit
            w, h = device.width, device.height
            shapes = (scene.Led(0, 0, ((-out, -out), (w + out, -out), (w + out, h + out), (-out, h + out))),
                      scene.Led(0, 0, ((w / 2, -out), (w / 2, -18 * unit))))
            (_, corners), (_, stem) = scene.on_desk(replace(device, leds=shapes),
                                                    scene.Place(member["x"], member["y"], member["angle"]))
            view.coords(item, self.flat(corners))
            view.itemconfigure(item, width=self.app.px(2 if member is e else 1))
            if member is e:
                view.coords(self.stem, self.flat(stem))
                x, y = self.to_view(*stem[1])
                r = self.app.px(6)
                view.coords(self.handle, x - r, y - r, x + r, y + r)
        rows = tuple(i for i, (name, _) in enumerate(self.listed) if name in self.chosen)
        if self.list.curselection() != rows:
            self.list.selection_clear(0, "end")
            for row in rows:
                self.list.selection_set(row)
                if self.listed[row][0] == self.chosen[-1]:
                    self.list.activate(row)
                    self.list.see(row)

    def show_fields(self, force=False):
        unit, e = self.data["unit"], self.entry
        strip = bool(e) and self.known[e["id"]].kind == "strip"
        if strip != bool(self.strip_row.winfo_manager()):
            self.strip_row.pack_forget()
            if strip:
                self.strip_row.pack(fill="x", pady=(self.app.px(8), 0), after=self.place_row)
        values = {**self.now, **(e or {}), **({"length": self.length(), "bends": e.get("bends", [])} if strip else {})}
        for key, text in (("x", f"X, {unit}"), ("y", f"Y, {unit}"), ("angle", "Angle"), ("length", f"Length, {unit}"),
                          ("bends", "Corners at (−: to the left)")):
            self.titles[key].config(text=text)
        for key, field in self.fields.items():
            box, shown = field
            value = values.get(key)
            text = "" if value is None else ", ".join(
                to_text(v, "mm" if key == "angle" else unit) for v in (value if key == "bends" else [value]))
            if text != shown or force:
                field[1] = text
                box.config(state="normal")
                box.delete(0, "end")
                box.insert(0, text)
                if box is self.app.root.focus_get():
                    box.select_range(0, "end")
            box.config(state="disabled" if value is None else "normal")

    def show_buttons(self):
        self.show_way()
        e, buttons = self.entry, self.device_buttons

        def light(button, on):
            button.config(bg=ACCENT if on else RAISED, fg=DARK if on else TEXT, highlightbackground=ACCENT if on else RAISED,
                          activebackground=ACCENT if on else LINE, activeforeground=DARK if on else TEXT)
        self.names.config(text=self.data["current"] + "  ▾")
        light(self.move_button, not self.touch)
        light(self.touch_button, self.touch)
        light(self.snap_button, self.data["snap"])
        for unit, button in self.units.items():
            light(button, unit == self.data["unit"])
        self.undo_button.config(state="normal" if self.undone else "disabled")
        self.redo_button.config(state="normal" if self.redone else "disabled")
        for button in buttons.values():
            button.config(state="normal" if e else "disabled")
        buttons["on"].config(text="Lights: on" if not e or e["on"] else "Lights: off")
        light(buttons["on"], bool(e and e["on"]))
        self.hint.config(text="Click or drag anywhere to send a drop" if self.touch else
                         "Arrows move, [ ] R turn, Space drops, Shift+click adds")

    def show_guides(self, lines):
        left, top, right, bottom = self.area or self.everything()
        found = dict(lines)
        for axis, item in enumerate(self.guides):
            at = found.get(axis)
            self.view.itemconfigure(item, state="hidden" if at is None else "normal")
            if at is not None:
                self.view.coords(item, self.flat(((at, top), (at, bottom)) if axis == 0 else ((left, at), (right, at))))

    def paint(self, colors):
        for name, drawing in self.drawings.items():
            drawing.paint(self, colors.get(name))
        if self.ripple and self.view_state:
            age = (time.monotonic() - self.ripple) / .5
            x, y = self.to_view(*self.last_press)
            r = self.app.px(4 + 18 * age)
            self.view.coords(self.ring, x - r, y - r, x + r, y + r)
            self.view.itemconfigure(self.ring, state="normal" if age < 1 else "hidden")
            if age >= 1:
                self.ripple = 0.
