"""The desk: where the user's devices stand, how that is saved, and the page to arrange them.

The upper half has no window code, so the service can use it: `clean`, `places`, `size` and `blink`.
Positions are those of scene.py: millimetres from the middle of the desk, x right, y toward the user.
"""
import copy
import json
import math
import time
from dataclasses import replace

from . import layout, scene

GAP = 10  # mm left between a new device and its neighbors
WIDTHS, DEPTHS = (300, 5000), (200, 3000)  # smallest and largest desk, mm
INCH = 25.4
STEPS = 100  # undo
DEFAULT = {"unit": "mm", "snap": True, "current": "My desk",
           "arrangements": {"My desk": {"width": 1400, "depth": 700, "devices": []}}}  # devices from bottom to top


# Saved data

def _number(value):
    return type(value) in (int, float) and -1e6 < value < 1e6  # false for NaN too


def _bounded(value, limits, default, where, problems):
    if value is None or not _number(value):
        if value is not None:
            problems.append(where)
        return default
    return round(min(max(value, limits[0]), limits[1]), 2)


def _name(value):
    return " ".join("".join(c for c in value if c.isprintable()).split())[:40] if isinstance(value, str) else ""


def _arrangement(raw, where, problems):
    if not isinstance(raw, dict):
        problems.append(where)
        raw = {}
    width = _bounded(raw.get("width"), WIDTHS, 1400, where + ".width", problems)
    depth = _bounded(raw.get("depth"), DEPTHS, 700, where + ".depth", problems)
    found, entries = {}, raw.get("devices", [])
    if not isinstance(entries, list):
        problems.append(where + ".devices")
        entries = []
    for i, entry in enumerate(entries):
        name = entry.get("id") if isinstance(entry, dict) else None
        if not (isinstance(name, str) and 0 < len(name) <= 100 and name not in found and len(found) < 100
                and _number(entry.get("x")) and _number(entry.get("y"))):
            problems.append(f"{where}.devices.{i}")  # dropped: the device gets a free spot instead
            continue
        angle, on = entry.get("angle", 0), entry.get("on", True)
        if not _number(angle) or type(on) is not bool:
            problems.append(f"{where}.devices.{i}")
        found[name] = {"id": name, "x": _bounded(entry["x"], (-width / 2, width / 2), 0, "", []),
                       "y": _bounded(entry["y"], (-depth / 2, depth / 2), 0, "", []),
                       "angle": round(angle, 2) % 360 if _number(angle) else 0, "on": on is not False}
    return {"width": width, "depth": depth, "devices": list(found.values())}


def clean(raw):
    """Complete, valid desk data and the names of values that were repaired or dropped. Never raises."""
    if raw is None:
        return copy.deepcopy(DEFAULT), []
    problems, result = [], {}
    if not isinstance(raw, dict):
        return copy.deepcopy(DEFAULT), ["desk"]
    arrangements = raw.get("arrangements", {})
    if not isinstance(arrangements, dict):
        problems.append("desk.arrangements")
        arrangements = {}
    for key, value in arrangements.items():
        name = _name(key)
        if not name or name in result or len(result) >= 50:
            problems.append("desk.arrangements." + (name or "?"))
            continue
        result[name] = _arrangement(value, "desk." + name, problems)
    result = result or copy.deepcopy(DEFAULT["arrangements"])
    data = {"unit": raw.get("unit", "mm"), "snap": raw.get("snap", True), "current": _name(raw.get("current")),
            "arrangements": result}
    if data["current"] not in result:
        if "current" in raw:
            problems.append("desk.current")
        data["current"] = next(iter(result))
    if data["unit"] not in ("mm", "in"):
        problems.append("desk.unit")
        data["unit"] = "mm"
    if type(data["snap"]) is not bool:
        problems.append("desk.snap")
        data["snap"] = True
    return data, problems


# Places

def size(data):
    """Width and depth of the desk now in use, in mm. Its middle is (0, 0)."""
    now = data["arrangements"][data["current"]]
    return now["width"], now["depth"]


def places(data, devices):
    """{device id: Place} for the devices that are switched on. New devices are included, at a free spot."""
    now = copy.deepcopy(data["arrangements"][data["current"]])
    fill(now, devices)
    ids = {device.id for device in devices}
    return {e["id"]: scene.Place(e["x"], e["y"], e["angle"]) for e in now["devices"] if e["on"] and e["id"] in ids}


def reach(device, angle):
    """Half the width and depth of the upright box around a turned device."""
    c, s = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
    return (device.width * c + device.height * s) / 2, (device.width * s + device.height * c) / 2


def settle(now, device, x, y, angle):
    """The nearest place with the whole device on the desk. One larger than the desk covers it."""
    across, down = reach(device, angle)
    x_limit, y_limit = abs(now["width"] / 2 - across), abs(now["depth"] / 2 - down)
    return {"x": round(min(max(x, -x_limit), x_limit), 2), "y": round(min(max(y, -y_limit), y_limit), 2),
            "angle": round(angle, 2) % 360}


def fill(now, devices):
    """Give new devices a free spot and keep the others on the desk. Unplugged ones are left alone."""
    known = {device.id: device for device in devices}
    for e in now["devices"]:
        if e["id"] in known:
            e.update(settle(now, known[e["id"]], e["x"], e["y"], e["angle"]))
    placed = {e["id"] for e in now["devices"]}
    order = {"mousepad": 0, "keyboard": 1}
    for device in sorted(known.values(), key=lambda d: (order.get(d.kind, 2), d.id)):
        if device.id not in placed:
            e = {"id": device.id, **_free_spot(now, known, device), "on": True}
            now["devices"].insert(0 if device.kind == "mousepad" else len(now["devices"]), e)


def _free_spot(now, known, device):
    back, side = -now["depth"] / 2, now["width"] / 2
    usual = scene.DESK.get(device.id)
    x, y = (usual.x, usual.y) if usual else {
        "keyboard": (-140, -40), "mousepad": (0, 0), "mouse": (260, 0), "strip": (0, back), "headset": (side, back),
    }.get(device.kind, (-side, back))
    across, down = reach(device, 0)
    # Things stand on a mousepad, so it is only in the way of another mousepad.
    boxes = [(e["x"], e["y"], *reach(known[e["id"]], e["angle"])) for e in now["devices"] if e["id"] in known
             and (known[e["id"]].kind == "mousepad") == (device.kind == "mousepad")]
    columns, rows = [x, -side, side], [y, back, -back]
    for box_x, box_y, w, h in boxes:
        columns += box_x - w - across - GAP, box_x, box_x + w + across + GAP
        rows += box_y - h - down - GAP, box_y, box_y + h + down + GAP
    spots = [settle(now, device, a, b, 0) for a in set(columns) for b in set(rows)]

    def cost(spot):
        overlap = sum(max(0, w + across - abs(spot["x"] - a)) * max(0, h + down - abs(spot["y"] - b))
                      for a, b, w, h in boxes)
        return overlap, math.hypot(spot["x"] - x, spot["y"] - y), spot["x"], spot["y"]
    return min(spots, key=cost)


def snapped(now, known, device, x, y, distance):
    """Pull a device to edges and centers of the others and of the desk. Returns x, y and the lines it met."""
    across, down = reach(device, next(e["angle"] for e in now["devices"] if e["id"] == device.id))
    boxes = [(0, 0, now["width"] / 2, now["depth"] / 2)] + [
        (e["x"], e["y"], *reach(known[e["id"]], e["angle"])) for e in now["devices"]
        if e["id"] in known and e["id"] != device.id]
    result, lines = [], []
    for axis, at, half in ((0, x, across), (1, y, down)):
        pulls = [(line - at - mine, line) for box in boxes for line, mine in (
            (box[axis], 0), *((box[axis] + a * box[axis + 2], b * half) for a in (-1, 1) for b in (-1, 1)))]
        pull, line = min(pulls, key=lambda p: abs(p[0]))
        if abs(pull) <= distance:
            at += pull
            lines.append((axis, line))
        result.append(at)
    return (*result, lines)


def blink(seconds):
    """Color of an identified device `seconds` after the request: white once a second, None when it is over."""
    return None if not 0 <= seconds < 5 else 0xFFFFFF if seconds % 1 < .5 else 0


# The page

def mix(value, other, share):
    """`share` of the first color over the second."""
    return sum(round((value >> s & 255) * share + (other >> s & 255) * (1 - share)) << s for s in (0, 8, 16))


def rounded(width, height, radius):
    w, h, r = width, height, min(radius, width / 2, height / 2)
    return ((r, 0), (r, 0), (w - r, 0), (w - r, 0), (w, 0), (w, r), (w, r), (w, h - r), (w, h - r), (w, h), (w - r, h),
            (w - r, h), (r, h), (r, h), (0, h), (0, h - r), (0, h - r), (0, r), (0, r), (0, 0))


class Drawing:
    """The canvas items of one device. They are made once and then only moved and recolored."""
    def __init__(self, page, device):
        ui, px, view = page.ui, page.app.px, page.view
        self.device, self.tag, self.placed, self.on = device, f"device{next(page.serial)}", None, None
        self.items, outlines, self.parts = [], [], []
        w, h = device.width, device.height
        body = rounded(w, h, {"mouse": min(w, h) * .48, "headset": min(w, h) * .4}.get(device.kind, 9))

        def add(points, make=view.create_polygon, **options):
            outlines.append(scene.Led(0, 0, tuple(points)))
            self.items.append(make([0] * 2 * len(points), tags=self.tag, **options))
            return self.items[-1]
        stroke = dict(fill="", smooth=True)
        rings = {i for i, led in enumerate(device.leds) if len(led.points) > 1 and self.is_ring(led.points)}
        glows = {i: add(body, width=px(9), **stroke) for i in rings}  # below the body, so it falls on the desk
        self.body = add(body, fill=ui.CARD if device.kind == "mousepad" else ui.BG, outline=ui.LINE, smooth=True,
                        width=px(1))
        singles = [led.points[0] for led in device.leds if len(led.points) == 1]
        pitch = min((math.dist(a, b) for i, a in enumerate(singles) for b in singles[:i] if a != b), default=16)
        # A Led has no size. The V4's key widths are in layout.py; other keyboards show square keys.
        widths = {k[1:3]: k[4] for k in layout.KEYS} if device.leds == scene.BLACKWIDOW_V4.leds else {}
        for i, led in enumerate(device.leds):
            if i in rings:
                self.parts.append([(glows[i], "-outline", .4), (add(body, width=px(3), **stroke), "-outline", 1)])
            elif len(led.points) > 1:
                line = dict(make=view.create_line, capstyle="round", joinstyle="round")
                self.parts.append([(add(led.points, width=px(9), **line), "-fill", .4),
                                   (add(led.points, width=px(3), **line), "-fill", 1)])
            else:
                (x, y), key = led.points[0], device.kind == "keyboard"
                b = min(scene.KEY if key else 16, pitch) * .43
                a = b + (widths.get((led.row, led.column), 1) - 1) * scene.KEY / 2
                self.parts.append([(add(((x - a, y - b), (x + a, y - b), (x + a, y + b), (x - a, y + b)),
                                        smooth=not key and device.kind != "strip"), "-fill", 1)])
        self.outline = replace(device, leds=tuple(outlines))
        self.label = view.create_text(0, 0, text=device.name, fill=ui.MUTED, font=(ui.FONT, 8), tags=self.tag)
        left, _, right, _ = view.bbox(self.label)
        self.name_width, self.named = right - left, None
        self.lit = [-1] * len(self.parts)
        self.paint(page, None)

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
            desk = scene.on_desk(self.outline, scene.Place(*state[:3]))
            for item, (_, points) in zip(self.items, desk):
                page.view.coords(item, page.flat(points))
            self.half = reach(self.device, entry["angle"])
            x, y = page.to_view(entry["x"], entry["y"] + self.half[1])
            page.view.coords(self.label, x, y + page.app.px(-12 if self.device.kind == "mousepad" else 14))
            self.named = None
        named = page.selected == entry["id"] or 2 * self.half[0] * page.view_state[0] >= self.name_width
        if named != self.named:  # a name wider than its device would run into the neighbors
            self.named = named
            page.view.itemconfigure(self.label, state="normal" if named else "hidden")
        if entry["on"] != self.on:
            self.on = entry["on"]
            page.view.itemconfigure(self.body, dash=() if self.on else (4, 4))
            page.view.itemconfigure(self.label, text=self.device.name + ("" if self.on else " (off)"))

    def paint(self, page, colors):
        colors = colors if colors and self.on else ()
        call, view = page.view.tk.call, page.view._w
        unlit, desk = int(page.ui.UNLIT[1:], 16), int(page.ui.SIDE[1:], 16)
        for i, old in enumerate(self.lit):
            value = colors[i] if i < len(colors) else None
            if value != old:
                self.lit[i] = value
                for item, option, share in self.parts[i]:
                    shown = unlit if value is None else value
                    call(view, "itemconfigure", item, option, f"#{shown if share == 1 else mix(shown, desk, share):06x}")


class Page:
    """Arrange the devices. `app` is the window, `data` its desk settings, which are edited in place.

    press(x, y) is called with a desk point in mm, identify(device id) when a device should blink.
    `history` is ([], []) kept by the window, so undo still works after a visit to another page.
    """
    def __init__(self, app, data, devices, history, press, identify):
        from . import gui  # here, as the service imports this file and must not need a window
        self.ui, self.app, self.data, self.press, self.identify = gui, app, data, press, identify
        self.undone, self.redone = history
        self.serial = iter(range(10 ** 9))
        self.drawings, self.selected, self.touch = {}, None, False
        self.zoom, self.middle, self.view_state = 1., (0, 0), None
        self.drag = self.group = self.listed = self.last_press = None
        self.edited = self.ripple = 0.
        self.fields, self.grid_state = {}, None
        self.build()
        self.set_devices(devices)

    @property
    def now(self):
        return self.data["arrangements"][self.data["current"]]

    @property
    def entry(self):
        """The saved entry of the selected device, or None when no device is connected."""
        return next((e for e in self.now["devices"] if e["id"] == self.selected), None)

    # Building

    def build(self):
        app, ui, px = self.app, self.ui, self.app.px
        app.body.rowconfigure(0, weight=1)
        frame = self.frame = ui.tk.Frame(app.body, bg=ui.BG)
        frame.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(px(12), 0))
        side = ui.tk.Frame(frame, bg=ui.CARD, padx=px(14), pady=px(12), width=px(262))
        side.pack(side="right", fill="y", padx=(px(12), 0))
        side.pack_propagate(False)
        main = ui.tk.Frame(frame, bg=ui.BG)
        main.pack(side="left", fill="both", expand=True)
        self.build_tools(app.line(main))
        foot = app.line(main)
        foot.pack_configure(side="bottom", pady=(px(8), 0))
        view = self.view = ui.tk.Canvas(main, width=1, height=1, bg=ui.BG, takefocus=1, highlightthickness=px(1),
                                        highlightbackground=ui.BG, highlightcolor=ui.TEXT)
        view.pack(fill="both", expand=True, pady=(px(8), 0))
        self.build_foot(foot)
        self.build_side(side)
        self.desk = view.create_rectangle(0, 0, 0, 0, fill=ui.SIDE, outline=ui.LINE, width=px(1))
        self.guides = [view.create_line(0, 0, 0, 0, fill=ui.ACCENT, state="hidden") for _ in "xy"]
        self.ring = view.create_oval(0, 0, 0, 0, outline=ui.TEXT, width=px(1), state="hidden")
        self.frame_line = view.create_polygon([0] * 8, fill="", outline=ui.ACCENT, width=px(2), tags="selected")
        self.stem = view.create_line(0, 0, 0, 0, fill=ui.ACCENT, width=px(2), tags="selected")
        self.handle = view.create_oval(0, 0, 0, 0, fill=ui.ACCENT, outline=ui.BG, width=px(2), tags="selected")
        self.empty = view.create_text(0, 0, text="No devices connected", fill=ui.MUTED, font=(ui.FONT, 11))
        self.bind()

    def build_tools(self, line):
        app, ui, px = self.app, self.ui, self.app.px

        def tool(text, command, parent=line, gap=4, **options):
            button = app.button(parent, text, command, size=9, padx=px(9), **options)
            button.pack(side="left", padx=(0, px(gap)))
            return button
        self.tool = tool
        self.name_place = ui.tk.Frame(line, bg=ui.BG)
        self.name_place.pack(side="left", padx=(0, px(14)))
        self.names = ui.tk.Menubutton(self.name_place, bg=ui.RAISED, fg=ui.TEXT, activebackground=ui.LINE,
                                      activeforeground=ui.TEXT, relief="flat", bd=0, padx=px(9), pady=px(7), takefocus=1,
                                      highlightthickness=px(1), highlightbackground=ui.RAISED, highlightcolor=ui.TEXT,
                                      cursor="hand2", font=(ui.FONT, 9, "bold"))
        self.names.pack()
        self.menu = ui.tk.Menu(self.names, tearoff=False, bg=ui.RAISED, fg=ui.TEXT, activebackground=ui.ACCENT, bd=0,
                               activeforeground=ui.DARK, disabledforeground="#5b6677", relief="flat", selectcolor=ui.TEXT,
                               font=(ui.FONT, 10), postcommand=self.fill_menu)
        self.names.config(menu=self.menu)
        self.move_button = tool("Arrange", lambda: self.set_touch(False))
        self.touch_button = tool("Touch", lambda: self.set_touch(True), gap=14)
        self.undo_button = tool("Undo", self.undo)
        self.redo_button = tool("Redo", self.redo, gap=14)
        self.snap_button = tool("Snap", self.toggle_snap)
        tool("−", lambda: self.magnify(.8))
        tool("+", lambda: self.magnify(1.25))
        tool("Fit", self.fit)
        tool("Reset", self.reset, gap=0)

    def build_foot(self, line):
        app, ui, px = self.app, self.ui, self.app.px
        app.label(line, "Desk", 9, ui.MUTED).pack(side="left", padx=(0, px(8)))
        self.field(line, "width").pack(side="left")
        app.label(line, " × ", 9, ui.MUTED).pack(side="left")
        self.field(line, "depth").pack(side="left", padx=(0, px(8)))
        self.units = {unit: self.tool(unit, lambda u=unit: self.set_unit(u), line, pady=px(3)) for unit in ("mm", "in")}
        self.hint = app.label(line, "", 8, ui.MUTED)
        self.hint.pack(side="right")

    def build_side(self, side):
        app, ui, px = self.app, self.ui, self.app.px
        app.label(side, "Devices", 12, bold=True).pack(anchor="w", pady=(0, px(6)))
        low = ui.tk.Frame(side, bg=ui.CARD)
        low.pack(side="bottom", fill="x")
        self.list = ui.tk.Listbox(side, height=1, bg=ui.CARD, fg=ui.TEXT, selectbackground=ui.ACCENT,
                                  selectforeground=ui.DARK, relief="flat", bd=0, activestyle="none", exportselection=False,
                                  highlightthickness=px(1), highlightbackground=ui.CARD, highlightcolor=ui.TEXT,
                                  font=(ui.FONT, 10))
        self.list.pack(fill="both", expand=True)
        row = ui.tk.Frame(low, bg=ui.CARD)
        row.pack(fill="x", pady=px(8))
        self.titles = {}
        for i, key in enumerate(("x", "y", "angle")):
            row.columnconfigure(i, weight=1, uniform="field")
            self.titles[key] = app.label(row, "", 8, ui.MUTED)
            self.titles[key].grid(row=0, column=i, sticky="w")
            self.field(row, key).grid(row=1, column=i, sticky="ew", padx=(0, 0 if i == 2 else px(6)))
        grid = ui.tk.Frame(low, bg=ui.CARD)
        grid.pack(fill="x")
        grid.columnconfigure((0, 1), weight=1, uniform="button")
        buttons = [("Turn left", lambda: self.turn(-90)), ("Turn right", lambda: self.turn(90)),
                   ("To front", lambda: self.restack(True)), ("To back", lambda: self.restack(False)),
                   ("Identify", self.blink), ("Lights: on", self.toggle_on)]
        self.device_buttons = []
        for i, (text, command) in enumerate(buttons):
            button = app.button(grid, text, command, size=9, padx=0, pady=px(5))
            button.grid(row=i // 2, column=i % 2, sticky="ew", pady=(px(6), 0), padx=(0, 0 if i % 2 else px(6)))
            self.device_buttons.append(button)

    def entry_box(self, parent, **options):
        ui, px = self.ui, self.app.px
        return ui.tk.Entry(parent, bg=ui.RAISED, fg=ui.TEXT, insertbackground=ui.TEXT, relief="flat", bd=px(4),
                           highlightthickness=px(1), highlightbackground=ui.RAISED, highlightcolor=ui.TEXT,
                           disabledbackground=ui.CARD, disabledforeground=ui.MUTED, selectbackground=ui.ACCENT,
                           selectforeground=ui.DARK, font=(ui.FONT, 10), **options)

    def field(self, parent, key):
        box = self.entry_box(parent, width=6)
        self.fields[key] = [box, ""]  # and the text last shown, to tell an edit from a rounded value
        for event in ("<Return>", "<KP_Enter>"):
            box.bind(event, lambda _: (self.commit(), box.select_range(0, "end")))
        box.bind("<FocusIn>", lambda _: box.select_range(0, "end"))  # so typing replaces the value
        box.bind("<FocusOut>", lambda _: self.commit())
        box.bind("<Escape>", lambda _: self.show_fields(True))
        return box

    def bind(self):
        view, root = self.view, self.app.root
        view.bind("<Configure>", lambda _: self.refresh())
        view.bind("<Button-1>", self.on_down)
        view.bind("<B1-Motion>", self.on_drag)
        view.bind("<ButtonRelease-1>", self.on_up)
        view.bind("<Motion>", self.on_hover)
        view.bind("<Button-2>", lambda e: setattr(self, "drag", ("pan", e.x, e.y, self.middle)))
        view.bind("<B2-Motion>", self.on_drag)
        view.bind("<ButtonRelease-2>", self.on_up)
        view.bind("<Button-4>", lambda e: self.magnify(1.25, e.x, e.y))
        view.bind("<Button-5>", lambda e: self.magnify(.8, e.x, e.y))
        view.bind("<MouseWheel>", lambda e: self.magnify(1.25 if e.delta > 0 else .8, e.x, e.y))
        for key, x, y in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, -1), ("Down", 0, 1)):
            view.bind(f"<{key}>", lambda _, x=x, y=y: self.nudge(x, y))
            view.bind(f"<Shift-{key}>", lambda _, x=x, y=y: self.nudge(10 * x, 10 * y))
        for key, action in {
                "bracketleft": lambda: self.turn(-1), "bracketright": lambda: self.turn(1), "r": lambda: self.turn(90),
                "R": lambda: self.turn(-90), "Prior": lambda: self.restack(True), "Next": lambda: self.restack(False),
                "space": self.press_selected, "plus": lambda: self.magnify(1.25), "equal": lambda: self.magnify(1.25),
                "minus": lambda: self.magnify(.8), "0": self.fit}.items():
            view.bind(f"<{key}>" if len(key) > 1 else key, lambda _, a=action: a())
        self.list.bind("<<ListboxSelect>>", self.on_list)
        # Tk sends keys only to the focused widget, so every widget of the page also gets the class V4Desk.
        root.bind_class("V4Desk", "<Control-z>", lambda _: self.undo())
        root.bind_class("V4Desk", "<Control-y>", lambda _: self.redo())
        root.bind_class("V4Desk", "<Control-Z>", lambda _: self.redo())
        root.bind_class("V4Desk", "<Button-1>", lambda e: e.widget is self.app.root.focus_get() or self.commit())
        todo = [self.frame]
        while todo:
            widget = todo.pop()
            widget.bindtags((*widget.bindtags(), "V4Desk"))
            todo += widget.winfo_children()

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
        """Show these connected devices. Call it again when one is plugged in or removed."""
        self.known = {device.id: device for device in devices}
        for name in [n for n, d in self.drawings.items() if self.known.get(n) != d.device]:
            self.view.delete(self.drawings.pop(name).tag)
        before = self.snapshot()
        fill(self.now, devices)
        if self.snapshot() != before:
            self.app.save()  # not an undo step: the user did nothing
        for name, device in self.known.items():
            if name not in self.drawings:
                self.drawings[name] = Drawing(self, device)
        if self.selected not in self.known:
            self.drag = None
            self.selected = next((e["id"] for e in reversed(self.now["devices"]) if e["id"] in self.known), None)
        self.refresh()

    def put(self, group=None, **place):
        e = self.entry
        if e:
            place = {"x": e["x"], "y": e["y"], "angle": e["angle"], **place}
            self.change(lambda: e.update(settle(self.now, self.known[e["id"]], **place)), group and (group, e["id"]))

    def nudge(self, x, y):
        if self.entry:
            self.put("nudge", x=self.entry["x"] + x, y=self.entry["y"] + y)
            self.reveal()

    def turn(self, angle):
        if self.entry:
            self.put("turn" if abs(angle) == 1 else None, angle=self.entry["angle"] + angle)

    def restack(self, front):
        def edit():
            entries, e = self.now["devices"], self.entry
            entries.remove(e)
            entries.insert(len(entries) if front else 0, e)
        if self.entry:
            self.change(edit)

    def toggle_on(self):
        if self.entry:
            self.change(lambda: self.entry.update(on=not self.entry["on"]))

    def reset(self):
        """A sensible arrangement of what is connected. Unplugged devices keep their places."""
        def edit():
            off = {e["id"] for e in self.now["devices"] if not e["on"]}
            self.now["devices"] = [e for e in self.now["devices"] if e["id"] not in self.known]
            fill(self.now, list(self.known.values()))
            for e in self.now["devices"]:
                e["on"] = e["id"] not in off
        self.change(edit)
        self.fit()

    def commit(self):
        """Take over what was typed into a field. Called on Return, on leaving it and before the page closes."""
        for key, (box, shown) in self.fields.items():
            text = box.get()
            if text == shown:
                continue
            text = text.strip().lower().rstrip("°").replace(",", ".")
            unit = next((u for u in ("mm", "in") if text.endswith(u)), self.data["unit"])  # "12 in" works too
            try:
                value = float(text.removesuffix(unit)) * (INCH if unit == "in" and key != "angle" else 1)
            except ValueError:
                value = math.nan
            self.show_fields(True)
            if not _number(value):
                self.app.note("Please enter a number.", self.ui.WARN)
            elif key in ("width", "depth"):
                def edit():
                    self.now[key] = _bounded(value, WIDTHS if key == "width" else DEPTHS, 0, "", [])
                    fill(self.now, list(self.known.values()))
                self.change(edit)
            else:
                self.put(**{key: value})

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
        menu, current = self.menu, self.data["current"]
        menu.delete(0, "end")
        self.choice = self.ui.tk.StringVar(value=current)
        for name in self.data["arrangements"]:
            menu.add_radiobutton(label=name, variable=self.choice, value=name, command=lambda n=name: self.switch(n))
        menu.add_separator()
        menu.add_command(label="New, copied from this one", command=self.add_arrangement,
                         state="normal" if len(self.data["arrangements"]) < 50 else "disabled")
        menu.add_command(label="Rename", command=self.ask_name)
        menu.add_command(label="Delete", command=self.delete_arrangement,
                         state="normal" if len(self.data["arrangements"]) > 1 else "disabled")

    def switch(self, name):
        def edit():
            self.data["current"] = name
            fill(self.now, list(self.known.values()))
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
            fill(self.now, list(self.known.values()))
        self.change(edit)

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
            if not box.winfo_exists():
                return
            name = _name(box.get())
            box.destroy()
            self.names.pack()
            if not keep or name in ("", old):
                return
            if name in self.data["arrangements"]:
                self.app.note(f"There is already an arrangement named {name}.", self.ui.WARN)
                return

            def edit():
                self.data["arrangements"] = {name if k == old else k: v for k, v in self.data["arrangements"].items()}
                self.data["current"] = name
            self.change(edit)
        box.bind("<Return>", lambda _: (finish(True), self.view.focus_set()))
        box.bind("<KP_Enter>", lambda _: (finish(True), self.view.focus_set()))
        box.bind("<Escape>", lambda _: (finish(False), self.view.focus_set()))
        box.bind("<FocusOut>", lambda _: finish(True))

    # Mouse

    def to_view(self, x, y):
        scale, middle_x, middle_y, width, height = self.view_state
        return (x - middle_x) * scale + width / 2, (y - middle_y) * scale + height / 2

    def to_desk(self, x, y):
        scale, middle_x, middle_y, width, height = self.view_state
        return (x - width / 2) / scale + middle_x, (y - height / 2) / scale + middle_y

    def flat(self, points):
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
            device = self.known.get(e["id"])
            if device:
                c, s = math.cos(math.radians(e["angle"])), math.sin(math.radians(e["angle"]))
                a, b = x - e["x"], y - e["y"]
                if abs(a * c + b * s) <= device.width / 2 and abs(b * c - a * s) <= device.height / 2:
                    return e["id"]
        return None

    def on_hover(self, event):
        what = self.under(event.x, event.y)
        cursor = "crosshair" if what is None else "exchange" if what == "turn" else "fleur"
        if self.view["cursor"] != cursor:
            self.view.config(cursor=cursor)

    def on_down(self, event):
        self.view.focus_set()
        self.commit()
        what = self.under(event.x, event.y)
        if what is None:
            self.drag = "press",
            self.send_press(event, True)
            return
        if what != "turn":
            self.select(what)
        self.group = None
        self.drag = "turn" if what == "turn" else "device", event.x, event.y, dict(self.entry), False

    def on_drag(self, event):
        if not self.drag:
            return
        kind, *start = self.drag
        if kind == "press":
            self.send_press(event)
            return
        dx, dy = event.x - start[0], event.y - start[1]
        scale = self.view_state[0]
        if kind == "pan":
            self.middle = start[2][0] - dx / scale, start[2][1] - dy / scale
            self.refresh()
            return
        if not start[3]:
            if math.hypot(dx, dy) < self.app.px(3):
                return  # still a click
            self.drag = (*self.drag[:4], True)
        old, near = start[2], self.app.px(7) / scale
        if kind == "turn":
            x, y = self.to_desk(event.x, event.y)
            angle = math.degrees(math.atan2(x - old["x"], old["y"] - y))
            right = round(angle / 90) * 90
            angle = right if self.data["snap"] and abs(angle - right) < 5 else round(angle)
            self.put("drag", x=old["x"], y=old["y"], angle=angle)
            return
        x, y, lines = old["x"] + dx / scale, old["y"] + dy / scale, []
        if self.data["snap"]:
            x, y, lines = snapped(self.now, self.known, self.known[self.selected], x, y, near)
        self.put("drag", x=x, y=y)
        self.show_guides(lines)

    def on_up(self, event):
        drag, self.drag, self.group = self.drag, None, None
        if drag and drag[0] == "device" and not drag[4]:
            self.send_press(event, True)
        self.show_guides(())

    def send_press(self, event, first=False):
        """A press where the pointer is, and while dragging one every 20 mm."""
        width, depth = size(self.data)
        x, y = self.to_desk(event.x, event.y)
        if abs(x) <= width / 2 and abs(y) <= depth / 2 and (
                first or not self.last_press or math.dist((x, y), self.last_press) >= 20):
            self.last_press, self.ripple = (x, y), time.monotonic()
            self.press(round(x, 2), round(y, 2))

    def press_selected(self):
        if self.entry:
            self.last_press, self.ripple = (self.entry["x"], self.entry["y"]), time.monotonic()
            self.press(*self.last_press)

    def select(self, name):
        self.selected, self.group = name, None
        self.refresh()

    def on_list(self, _):
        chosen = self.list.curselection()
        if chosen:
            self.commit()
            self.select(self.listed[chosen[0]][0])
            self.reveal()

    def blink(self):
        if self.entry:
            self.identify(self.selected)
            self.app.note(f"{self.known[self.selected].name} is blinking for 5 seconds.")

    # View

    def fit(self):
        self.zoom, self.middle = 1., (0, 0)
        self.refresh()

    def magnify(self, factor, x=None, y=None):
        """Zoom, keeping the desk point under the pointer (or the selected device) where it is."""
        if x is None:
            x, y = self.to_view(self.entry["x"], self.entry["y"]) if self.entry else self.to_view(*self.middle)
        point = self.to_desk(x, y)
        self.zoom = min(max(self.zoom * factor, 1.), 12.)
        self.refresh()
        moved = self.to_desk(x, y)
        self.middle = self.middle[0] + point[0] - moved[0], self.middle[1] + point[1] - moved[1]
        self.refresh()

    def reveal(self):
        """Scroll to the selected device if it left the view."""
        x, y = self.to_view(self.entry["x"], self.entry["y"])
        if not (0 < x < self.view_state[3] and 0 < y < self.view_state[4]):
            self.middle = self.entry["x"], self.entry["y"]
            self.refresh()

    def refresh(self):
        """Bring the page in line with the data. Cheap: only what changed is touched."""
        view, ui, px = self.view, self.ui, self.app.px
        width, height = view.winfo_width(), view.winfo_height()
        if width < 50:
            return  # not laid out yet; <Configure> follows
        wide, deep = size(self.data)
        margin = px(26)  # room for the turning handle of a device at the edge
        scale = min((width - 2 * margin) / wide, (height - 2 * margin) / deep) * self.zoom
        limit_x, limit_y = wide / 2 * (1 - 1 / self.zoom), deep / 2 * (1 - 1 / self.zoom)
        self.middle = min(max(self.middle[0], -limit_x), limit_x), min(max(self.middle[1], -limit_y), limit_y)
        self.view_state = scale, *self.middle, width, height
        self.draw_desk(wide, deep)
        entries = [e for e in self.now["devices"] if e["id"] in self.known]
        for e in entries:
            self.drawings[e["id"]].place(self, e)
        listed = [(e["id"], self.known[e["id"]].name + ("" if e["on"] else " (off)")) for e in reversed(entries)]
        if listed != self.listed:
            self.listed = listed
            for e in entries:
                view.tag_raise(self.drawings[e["id"]].tag)
            for item in ("selected", *self.guides, self.ring):
                view.tag_raise(item)
            top = self.list.yview()[0]
            self.list.delete(0, "end")
            self.list.insert("end", *(f" {name}" for _, name in listed))
            self.list.yview_moveto(top)
        self.show_selected()
        self.show_fields()
        self.show_buttons()

    def draw_desk(self, wide, deep):
        view, state = self.view, (wide, deep, self.data["unit"], self.view_state)
        if state == self.grid_state:
            return
        self.grid_state = state
        view.coords(self.desk, self.flat(((-wide / 2, -deep / 2), (wide / 2, deep / 2))))
        step = 100 if self.data["unit"] == "mm" else 4 * INCH
        across, down = (math.ceil(length / 2 / step) - 1 for length in (wide, deep))  # none on the edge itself
        lines = [((x * step, -deep / 2), (x * step, deep / 2)) for x in range(-across, across + 1)]
        lines += [((-wide / 2, y * step), (wide / 2, y * step)) for y in range(-down, down + 1)]
        items = view.find_withtag("grid")
        if len(items) != len(lines):
            view.delete("grid")
            items = [view.create_line(0, 0, 0, 0, fill=self.ui.CARD, tags="grid") for _ in lines]
            view.tag_lower("grid")
            view.tag_lower(self.desk)
        for item, line in zip(items, lines):
            view.coords(item, self.flat(line))
        view.coords(self.empty, self.to_view(0, 0))

    def show_selected(self):
        view, e = self.view, self.entry
        view.itemconfigure("selected", state="normal" if e and not self.touch else "hidden")
        view.itemconfigure(self.empty, state="hidden" if self.known else "normal")
        if not e:
            return
        device, unit = self.known[self.selected], self.app.px(1) / self.view_state[0]
        w, h, out = device.width, device.height, 5 * unit
        shapes = (((-out, -out), (w + out, -out), (w + out, h + out), (-out, h + out)),
                  ((w / 2, -out), (w / 2, -18 * unit)))
        frame = replace(device, leds=tuple(scene.Led(0, 0, s) for s in shapes))
        (_, corners), (_, stem) = scene.on_desk(frame, scene.Place(e["x"], e["y"], e["angle"]))
        view.coords(self.frame_line, self.flat(corners))
        view.coords(self.stem, self.flat(stem))
        (x, y), r = self.to_view(*stem[1]), self.app.px(6)
        view.coords(self.handle, x - r, y - r, x + r, y + r)
        row = next(i for i, (name, _) in enumerate(self.listed) if name == self.selected)
        if self.list.curselection() != (row,):
            self.list.selection_clear(0, "end")
            self.list.selection_set(row)
            self.list.activate(row)
            self.list.see(row)

    def show_fields(self, force=False):
        unit = self.data["unit"]
        for key, title in self.titles.items():
            title.config(text="Angle" if key == "angle" else f"{key.upper()}, {unit}")
        for key, field in self.fields.items():
            box, shown = field
            value = (self.now if key in ("width", "depth") else self.entry or {}).get(key)
            if value is None:
                text = ""
            elif key != "angle" and unit == "in":
                text = f"{value / INCH:.2f}".rstrip("0").rstrip(".")
            else:
                text = f"{value:.1f}".rstrip("0").rstrip(".")
            text = "0" if text == "-0" else text
            if text != shown or force:
                field[1] = text
                box.config(state="normal")
                box.delete(0, "end")
                box.insert(0, text)
                if box is self.app.root.focus_get():
                    box.select_range(0, "end")
            box.config(state="disabled" if value is None else "normal")

    def show_buttons(self):
        ui, e = self.ui, self.entry

        def light(button, on):
            button.config(bg=ui.ACCENT if on else ui.RAISED, fg=ui.DARK if on else ui.TEXT,
                          highlightbackground=ui.ACCENT if on else ui.RAISED, activebackground=ui.ACCENT if on else ui.LINE,
                          activeforeground=ui.DARK if on else ui.TEXT)
        self.names.config(text=self.data["current"] + "  ▾")
        light(self.move_button, not self.touch)
        light(self.touch_button, self.touch)
        light(self.snap_button, self.data["snap"])
        for unit, button in self.units.items():
            light(button, unit == self.data["unit"])
        self.undo_button.config(state="normal" if self.undone else "disabled")
        self.redo_button.config(state="normal" if self.redone else "disabled")
        for button in self.device_buttons:
            button.config(state="normal" if e else "disabled")
        self.device_buttons[-1].config(text="Lights: on" if not e or e["on"] else "Lights: off")
        light(self.device_buttons[-1], bool(e and e["on"]))
        self.hint.config(text="Click or drag anywhere to send a drop" if self.touch else
                         "Arrows move, [ ] and R turn, Space sends a drop")

    def show_guides(self, lines):
        wide, deep = size(self.data)
        found = dict(lines)
        for axis, item in enumerate(self.guides):
            at = found.get(axis)
            self.view.itemconfigure(item, state="hidden" if at is None else "normal")
            if at is not None:
                self.view.coords(item, self.flat(((at, -deep / 2), (at, deep / 2)) if axis == 0 else
                                                 ((-wide / 2, at), (wide / 2, at))))

    def paint(self, colors):
        """Show live colors: {device id: [0xRRGGBB for each LED, in the order of device.leds]}. Missing is unlit."""
        for name, drawing in self.drawings.items():
            drawing.paint(self, colors.get(name))
        if self.ripple and self.last_press and self.view_state:
            age = (time.monotonic() - self.ripple) / .5
            (x, y), r = self.to_view(*self.last_press), self.app.px(4 + 18 * age)
            self.view.coords(self.ring, x - r, y - r, x + r, y + r)
            self.view.itemconfigure(self.ring, state="normal" if age < 1 else "hidden")
            if age >= 1:
                self.ripple = 0.
