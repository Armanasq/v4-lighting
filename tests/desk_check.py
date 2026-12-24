#!/usr/bin/env python3
"""Check the desk page: real mouse and keys on private displays, at 96 and 192 dpi, in parts that run at once.

    /usr/bin/python3 tests/desk_check.py            all parts (V4_SHOTS=folder keeps screenshots)
    /usr/bin/python3 tests/desk_check.py window96   one part: data, window96, window192, speed

Needs numpy, tk, xvfb, xdotool and ImageMagick's import. No service runs and no device is opened.
Host below is a small window that makes the same calls as the app's.

Pass criteria, written before the first run. Expected values are worked out by hand here and never
come from v4/desk.py. "Measured" means read from the pixels of a screenshot.
data
  hostile   NaN, infinite, huge, wrong types, duplicates and junk names never raise; the result has only
            finite numbers on the desk, passes through JSON and cleaning again unchanged, and the good
            entry beside the bad ones is kept as it was
  unknown   a device nobody knows is kept for later and not shown to the lights; unplugging keeps the place
  new       with no saved data the keyboard and mousepad stand where scene.DESK says; eight more devices
            each get a spot that touches nothing (mousepads aside), wholly on the desk
  blink     an identified device lights up at most 2 times in any second, and stops by itself
window (at both scalings)
  layout    every widget gets the size it asks for, inside 900 x 448 units
  scale     the measured desk outline is 1400:700, and 1400 mm = body width - side panel - margins
  drag      dragged by 100 and 40 units' worth of pixels, the device moves pixels / measured scale, +-1 mm
  undo      Ctrl+Z gives back exactly the data from before, Ctrl+Y exactly the data after
  turn      an LED 40 mm right of the center of a device at (300, -100) is, after R, at (300, -60):
            its measured pixels are there, +-1.5 px. Dragging the handle to the right gives 90 degrees
  snap      let go 5 mm right of and 3 mm below the keyboard's top right corner, a 100 x 40 device ends at
            exactly x = -140 + 233 + 50 = 143, y = -40 - 76 + 20 = -96; with Snap off it does not
  point     a click at a known pixel reports (pixel - middle) / scale, +-0.5 mm; zoomed in, a click on the
            measured middle of the LED at (340, -100) reports that point, +-0.5 mm
  touch     dragging over a device in Touch mode sends a line of points and moves nothing
  edge      a device dragged far outside the window stops at x = 700 - 50, y = 350 - 20
  keys      without the mouse: Tab reaches every control; arrows move 1 mm, with Shift 10 mm; a typed
            x is exact; "10" in inches is 254 mm; nonsense changes nothing; Page Down sends to back
  names     a second arrangement, made and named by keyboard, does not change the first
  devices   unplugged and plugged in again: same place. No devices at all: no error
  identify  the button reports the selected device; Lights off darkens it and removes it from places()
  saved     the file written by the page, read and cleaned again, equals the data in memory, no complaints
  errors    no exception in any callback
speed (ten devices with 400 or more LEDs, all changing color in every frame, 192 dpi)
  redraw    median under 10 ms and 95% under 33 ms, counted until the X server has drawn it
  drag      moving the largest device: median under 33 ms
  items     the number of canvas items is the same after 300 redraws and 60 moves
"""
import copy, json, math, os, shutil, subprocess, sys, tempfile, time
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from v4 import desk, scene  # noqa: E402
from v4.scene import BLACKWIDOW_V4 as KEYBOARD, GOLIATHUS as PAD, Device, Led, edge  # noqa: E402

PARTS = ("data", "window96", "window192", "speed")
SMALL = Device("test:small", "Test bar", "other", 100, 40, 1, 1, (Led(0, 0, ((90, 20),)),))
MOUSE = Device("test:mouse", "Basilisk V3", "mouse", 75, 130, 1, 11, tuple(
    Led(0, i, (p,)) for i, p in enumerate([(37, 30), (37, 95), *((x, y) for x in (6, 69) for y in (45, 65, 85, 105)), (37, 124)])))
STRIP = Device("test:strip", "Light Strip", "strip", 600, 12, 1, 30, tuple(Led(0, i, ((10 + 20 * i, 6),)) for i in range(30)))
HEADSET = Device("test:headset", "Headset Stand", "headset", 120, 120, 1, 8, tuple(
    Led(0, i, ((60 + 48 * math.cos(i * math.pi / 4), 60 + 48 * math.sin(i * math.pi / 4)),)) for i in range(8)))
DOCK = Device("test:dock", "Mouse Dock", "other", 80, 80, 1, 4, tuple(
    Led(0, i, edge(80, 80, 16)[4 * i:4 * i + 5]) for i in range(4)))
SIX = [KEYBOARD, PAD, MOUSE, STRIP, HEADSET, DOCK]
TEN = SIX + [replace(KEYBOARD, id="test:keyboard2", name="Second keyboard"),
             replace(KEYBOARD, id="test:keyboard3", name="Third keyboard"),
             replace(PAD, id="test:pad2", name="Small mat", width=300, height=200, leds=(Led(0, 0, edge(300, 200, 24)),)),
             replace(KEYBOARD, id="test:keyboard4", name="Fourth keyboard")]
results, processes = [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


# Data

def on_the_desk(data):
    """Whether data has only the documented fields, with finite numbers on the desk. Written apart from clean()."""
    if set(data) != {"unit", "snap", "current", "arrangements"} or data["unit"] not in ("mm", "in"):
        return False
    if type(data["snap"]) is not bool or data["current"] not in data["arrangements"]:
        return False
    for name, a in data["arrangements"].items():
        ids = [e["id"] for e in a["devices"]]
        if not (name.strip() and len(name) <= 40 and 300 <= a["width"] <= 5000 and 200 <= a["depth"] <= 3000 and len(ids) == len(set(ids))):
            return False
        for e in a["devices"]:
            numbers = [e[k] for k in ("x", "y", "angle")]
            if not (set(e) == {"id", "x", "y", "angle", "on"} and all(type(v) in (int, float) and math.isfinite(v) for v in numbers)
                    and abs(e["x"]) <= a["width"] / 2 and abs(e["y"]) <= a["depth"] / 2 and 0 <= e["angle"] < 360
                    and type(e["on"]) is bool and type(e["id"]) is str):
                return False
    return True


def data():
    good = {"id": "1532:0287", "x": -100.5, "y": 20, "angle": 90, "on": False}
    nan, inf = math.nan, math.inf
    junk = [None, True, 7, nan, inf, -inf, 1e308, 10 ** 400, "x", "", [], {}, [[]], {"a": 1}, "\ud800", b"x"]
    raws = [{"arrangements": {"A": {"devices": [good, {**good, "id": f"d{i}", key: j}]}}, "current": "A"}
            for i, j in enumerate(junk) for key in ("x", "y", "angle", "on", "id")]
    raws += [{"arrangements": {"A": {key: j, "devices": [good]}}, "current": "A"} for j in junk for key in ("width", "depth")]
    raws += [{"arrangements": {"A": {"devices": [good]}}, key: j} for j in junk for key in ("unit", "snap", "current")]
    raws += [{"arrangements": {"A": {"devices": [j, good, good, j]}}} for j in junk]
    crowd = len(raws)  # from here on the good entry is not expected
    raws += [*junk, *({"arrangements": j} for j in junk), *({"arrangements": {"A": j}} for j in junk),
             *({"arrangements": {"A": {"devices": j}}} for j in junk), {"arrangements": {j: {} for j in (" ", "\n", "x" * 999, 5, None)}},
             {"arrangements": {str(i): {} for i in range(999)}},
             {"arrangements": {"A": {"devices": [{**good, "id": str(i)} for i in range(999)]}}}]
    wrong = []
    for i, raw in enumerate(raws):
        try:
            result, problems = desk.clean(raw)
            again = json.loads(json.dumps(result, allow_nan=False))
            fine = on_the_desk(result) and again == result and desk.clean(again) == (result, [])
            fine = fine and (i >= crowd or good in result["arrangements"]["A"]["devices"])
            desk.places(result, SIX), desk.size(result)
        except Exception as error:
            fine = repr(error)
        if fine is not True:
            wrong.append(f"{str(raw)[:80]}: {fine}")
    bad = {"arrangements": {"A": {"devices": [good, {**good, "id": "d", "x": nan}]}}}
    reported = desk.clean(bad)[1] and not desk.clean(None)[1] and not desk.clean({"arrangements": {"A": {"devices": [good]}}})[1]
    check("hostile", not wrong and reported, "; ".join(wrong[:3]) or f"{len(raws)} bad inputs survived, damage is reported")

    stranger = {"id": "nobody:knows", "x": 500, "y": 200, "angle": 45, "on": True}
    kept, _ = desk.clean({"arrangements": {"A": {"devices": [stranger, good]}}})
    alone = desk.places(kept, [PAD])
    check("unknown", kept["arrangements"]["A"]["devices"] == [stranger, good] and set(alone) == {PAD.id}
          and set(desk.places(kept, [PAD, KEYBOARD])) == {PAD.id}, "kept in place, only connected devices that are on get light")

    new, _ = desk.clean(None)
    first = desk.places(new, [KEYBOARD, PAD])
    usual = {k: (p.x, p.y, p.angle) for k, p in first.items()} == {KEYBOARD.id: (-140, -40, 0), PAD.id: (0, 0, 0)}
    spots = desk.places(new, SIX + [replace(MOUSE, id=f"m{i}") for i in range(4)])
    sizes = {d.id: (d.width, d.height) for d in SIX} | {f"m{i}": (75, 130) for i in range(4)}
    box = {k: (p.x - sizes[k][0] / 2, p.y - sizes[k][1] / 2, p.x + sizes[k][0] / 2, p.y + sizes[k][1] / 2) for k, p in spots.items()}
    inside = all(a >= -700 and b >= -350 and c <= 700 and d <= 350 for a, b, c, d in box.values())
    names = [k for k in box if k != PAD.id]
    touching = [(a, b) for i, a in enumerate(names) for b in names[:i] if box[a][0] < box[b][2] and box[b][0] < box[a][2]
                and box[a][1] < box[b][3] and box[b][1] < box[a][3]]
    check("new", usual and inside and not touching and len(spots) == 10, f"usual {usual}, inside {inside}, touching {touching}")

    lit = [bool(desk.blink(i / 100)) for i in range(2000)]
    starts = [i for i in range(1, 2000) if lit[i] and not lit[i - 1]]
    most = max(sum(s <= t < s + 100 for t in starts) for s in range(1900))
    check("blink", lit[0] and most <= 2 and starts and desk.blink(19) is None and desk.blink(-1) is None, f"at most {most} a second")


# Window

def display(dpi):
    r, w = os.pipe()
    size = "2100x1150x24" if dpi == 192 else "1060x600x24"
    processes.append(subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", size, "-dpi", str(dpi)], pass_fds=[w],
                                      stderr=subprocess.DEVNULL))
    os.environ["DISPLAY"] = ":" + os.read(r, 16).decode().strip()


def make_host(devices):
    """The parts of the app's window the page needs, with the same names, body size and calls."""
    import tkinter as tk
    from v4 import gui, settings

    class Host(gui.App):
        def __init__(self, root):
            self.root, self.scale, self.pending = root, root.winfo_fpixels("1i") / 96, None
            self.file = TMP / "desk.json"
            self.data = {"desk": desk.clean(None)[0]}
            self.pressed, self.identified, self.errors, self.history = [], [], [], ([], [])
            root.report_callback_exception = lambda *e: self.errors.append(repr(e[1]))
            root.configure(bg=gui.BG)
            root.geometry("+0+0")
            main = tk.Frame(root, bg=gui.BG, padx=self.px(24), pady=self.px(20))
            main.pack()
            self.body = tk.Frame(main, bg=gui.BG, width=self.px(900), height=self.px(448))
            self.body.pack()
            self.body.grid_propagate(False)
            self.body.columnconfigure((0, 1), weight=1, uniform="half")
            self.saved = self.label(main, "", 9, gui.MUTED)
            self.saved.pack(anchor="w", pady=(self.px(10), 0))
            self.open(devices)

        def open(self, devices):
            for child in self.body.winfo_children():
                child.destroy()
            self.desk = desk.Page(self, self.data["desk"], devices, self.history,
                                  lambda x, y: self.pressed.append((x, y)), self.identified.append)

        def flush(self):
            self.pending = None
            settings.write(self.file, json.dumps(self.data["desk"], indent=2))
            self.note("All changes saved")

        def spin(self, seconds=.05, condition=lambda: False):
            end = time.monotonic() + seconds
            while time.monotonic() < end and not condition():
                self.root.update()
                time.sleep(.004)
            return condition()

        def do(self, *command):
            """Real input through the X server."""
            subprocess.run(["xdotool", *(str(c) for c in command)], check=True)
            self.spin()

        def drag(self, x0, y0, x1, y1, button=1):
            self.do("mousemove", round(x0), round(y0), "mousedown", button)
            for i in range(1, 6):
                self.do("mousemove", round(x0 + (x1 - x0) * i / 5), round(y0 + (y1 - y0) * i / 5))
            self.do("mouseup", button)

        def shot(self, name=None):
            import numpy as np
            self.spin()
            if name and os.environ.get("V4_SHOTS"):
                subprocess.run(["import", "-window", "root", f"{os.environ['V4_SHOTS']}/{name}.png"], check=True)
            raw = subprocess.run(["import", "-window", "root", "-depth", "8", "ppm:-"], check=True, capture_output=True).stdout
            _, wide_high, _, pixels = raw.split(b"\n", 3)
            wide, high = map(int, wide_high.split())
            return np.frombuffer(pixels, np.uint8).reshape(high, wide, 3).astype(int)
    root = tk.Tk(className="V4-lighting")
    host = Host(root)
    host.spin(.3)
    root.focus_force()
    host.spin(.1)
    return host


def rainbow(devices, shift=0.):
    """Colors by place, as an effect would give them."""
    import colorsys
    found = {}
    for n, d in enumerate(devices):
        found[d.id] = [sum(round(v * 255) << s for v, s in zip(colorsys.hsv_to_rgb((led.points[0][0] / 900 + n / 7 + shift) % 1, .85, 1), (16, 8, 0)))
                       for led in d.leds]
    return found


def middle(image, color):
    """Middle of all pixels of one color, as (x, y) in window coordinates, or None."""
    import numpy as np
    rows, columns = np.nonzero((image == color).all(axis=2))
    return (columns.mean() + .5, rows.mean() + .5) if len(rows) else None


def every(widget):
    for child in widget.winfo_children():
        yield child
        yield from every(child)


def window(dpi):
    import numpy as np
    display(dpi)
    k = dpi / 96
    ui = make_host([KEYBOARD, PAD])
    page, view = ui.desk, ui.desk.view
    page.paint(rainbow([KEYBOARD, PAD]))
    ui.shot(f"desk-2-{dpi}")

    cut = [f"{w} {w.winfo_width()}x{w.winfo_height()} of {w.winfo_reqwidth()}x{w.winfo_reqheight()}" for w in every(ui.body)
           if w.winfo_ismapped() and (w.winfo_width() < w.winfo_reqwidth() or w.winfo_height() < w.winfo_reqheight())
           or w.winfo_rootx() + w.winfo_width() > ui.body.winfo_rootx() + ui.body.winfo_width()
           or w.winfo_rooty() + w.winfo_height() > ui.body.winfo_rooty() + ui.body.winfo_height()]
    asked = abs(ui.body.winfo_width() - 900 * k) <= 1 and abs(ui.body.winfo_height() - 448 * k) <= 1
    check("layout", not cut and asked and page.list.winfo_height() > 100 * k, "; ".join(cut) or f"list {page.list.winfo_height() / k:.0f} units high")

    # The desk outline, measured. Its color is LINE, #384152.
    page.set_devices([])
    outline = (ui.shot() == (0x38, 0x41, 0x52)).all(axis=2)
    columns, rows = np.nonzero(outline.sum(axis=0) > 150 * k)[0], np.nonzero(outline.sum(axis=1) > 300 * k)[0]
    left, right, top, bottom = (v + .5 for v in (columns[0], columns[-1], rows[0], rows[-1]))
    scale = (right - left) / 1400
    by_hand = (900 - 262 - 12 - 2 * 26) * k / 1400  # units: body, side panel, gap, margins
    check("scale", abs((bottom - top) - 700 * scale) <= 1.5 and abs(scale - by_hand) * 1400 <= 3 * k,
          f"measured {scale:.4f} px/mm, by hand {by_hand:.4f}")

    def at(x, y):
        """Screen pixel of a desk point, from the measured outline."""
        return left + (x + 700) * scale, top + (y + 350) * scale

    def entry(device=SMALL):
        return next(e for e in ui.data["desk"]["arrangements"][ui.data["desk"]["current"]]["devices"] if e["id"] == device.id)

    def where(device=SMALL):
        return tuple(entry(device)[key] for key in ("x", "y", "angle"))

    def put(x, y, angle=0, device=SMALL):
        entry(device).update(x=x, y=y, angle=angle)
        page.refresh()
        ui.spin()
    page.set_devices([KEYBOARD, PAD, SMALL])
    entry(KEYBOARD).update(x=-140, y=-40)
    page.data["snap"] = False
    put(300, -100)

    before = copy.deepcopy(ui.data["desk"])
    x, y = at(300, -100)
    dx, dy = round(100 * k), round(40 * k)
    ui.drag(x, y, round(x) + dx, round(y) + dy)
    moved = where()[0] - 300, where()[1] + 100
    check("drag", abs(moved[0] - dx / scale) <= 1 and abs(moved[1] - dy / scale) <= 1 and entry(PAD)["x"] == 0,
          f"{dx}, {dy} px moved it {moved[0]:.1f}, {moved[1]:.1f} mm; by hand {dx / scale:.1f}, {dy / scale:.1f}")
    after = copy.deepcopy(ui.data["desk"])
    ui.do("key", "ctrl+z")
    back = json.dumps(ui.data["desk"]) == json.dumps(before)
    ui.do("key", "ctrl+y")
    check("undo", back and ui.data["desk"] == after != before, f"back {back}, forward {ui.data['desk'] == after}")

    red = {SMALL.id: [0xFF0000]}
    put(300, -100)
    page.select(SMALL.id)
    page.paint(red)
    start = middle(ui.shot(), (255, 0, 0))
    ui.do("key", "r")
    page.paint(red)
    turned = middle(ui.shot(f"turned-{dpi}"), (255, 0, 0))
    off = [math.dist(found or (0, 0), at(*spot)) for found, spot in ((start, (340, -100)), (turned, (300, -60)))]
    by_key = where()
    put(300, -100)
    page.data["snap"] = True
    hx, hy = view.coords(page.handle)[0] + 6 * k, view.coords(page.handle)[1] + 6 * k
    cx, cy = at(300, -100)
    ui.drag(view.winfo_rootx() + hx, view.winfo_rooty() + hy, cx + 90 * k, cy + 3 * k)
    check("turn", max(off) <= 1.5 and by_key == (300, -100, 90) and where() == (300, -100, 90),
          f"LED {off[0]:.1f} and {off[1]:.1f} px from its place by hand; key {by_key}, handle {where()}")

    put(300, -100)
    goal = at(143 + 5, -96 + 3)
    ui.drag(*at(300, -100), *goal)
    met = where()
    page.data["snap"] = False
    put(300, -100)
    ui.drag(*at(300, -100), *goal)
    check("snap", met == (143, -96, 0) and where()[:2] != (143, -96), f"on {met[:2]}, off {where()[:2]}")

    put(300, -100)
    ui.pressed.clear()
    worst = 0
    mid_x, mid_y = view.winfo_rootx() + view.winfo_width() / 2, view.winfo_rooty() + view.winfo_height() / 2
    exact = (view.winfo_width() - 2 * round(26 * k)) / 1400
    points = [(-600, -300), (620, 310), (0, 0), (300, -100), (-140, -40)]  # bare desk, mousepad, bar, keyboard
    for point in points:
        px, py = (round(v) for v in at(*point))
        ui.do("mousemove", px, py, "click", 1)
        got = ui.pressed[-1]
        worst = max(worst, abs(got[0] - (px - mid_x) / exact), abs(got[1] - (py - mid_y) / exact))
    count, kept = len(ui.pressed), where()
    page.select(KEYBOARD.id)
    ui.do("mousemove", *(round(v) for v in at(340, -100)), *["click", 4] * 9)
    page.paint(red)
    spot = middle(ui.shot(f"zoomed-{dpi}"), (255, 0, 0))
    ui.do("mousemove", *(round(v) for v in spot or (0, 0)), "click", 1)
    near = math.dist(ui.pressed[-1], (340, -100))
    ui.do("key", "0")
    check("point", worst <= .5 and count == len(points) and near <= .5 and kept == (300, -100, 0),
          f"{count} of {len(points)} clicks, worst {worst:.2f} mm off; on the LED {near:.2f} mm off")

    ui.pressed.clear()
    page.touch_button.invoke()
    ui.drag(*at(200, -100), *at(500, -100))
    page.move_button.invoke()
    line = [p[0] for p in ui.pressed]
    check("touch", len(line) >= 4 and line == sorted(line) and where() == (300, -100, 0), f"{len(line)} points, bar at {where()}")

    ui.drag(*at(300, -100), ui.root.winfo_screenwidth() - 2, ui.root.winfo_screenheight() - 2)
    corner = where()
    page.undo()
    check("edge", corner == (650, 330, 0) and where() == (300, -100, 0), f"stopped at {corner}")

    # Keyboard only from here on.
    page.select(SMALL.id)
    ui.root.focus_force()
    reached = set()
    for _ in range(40):
        ui.do("key", "Tab")
        reached.add(ui.root.focus_get())
    controls = {w for w in every(ui.body) if w.winfo_class() in ("Button", "Menubutton", "Canvas", "Listbox", "Entry")
                and str(w["state"] if w.winfo_class() != "Canvas" else "normal") != "disabled"}

    def tab_to(widget):
        for _ in range(40):
            if ui.root.focus_get() is widget:
                return
            ui.do("key", "Tab")
        raise AssertionError("cannot reach " + str(widget))
    tab_to(view)
    ui.do("key", "Right", "Right", "Up", "shift+Down", "shift+Left")
    arrows = where()  # +2 - 10, -1 + 10
    ui.do("key", "ctrl+z")
    one_step = where()
    tab_to(page.fields["x"][0])
    ui.do("type", "123.5"), ui.do("key", "Return")
    typed = where()[0]
    ui.do("type", "nonsense"), ui.do("key", "Return")
    nonsense = where()[0]
    page.units["in"].invoke()
    ui.do("type", "10"), ui.do("key", "Return")
    inches = where()[0]
    tab_to(view)
    ui.shot(f"inches-{dpi}")
    unchanged = where()[0]
    page.units["mm"].invoke()
    ui.do("key", "Next")
    lowest = ui.data["desk"]["arrangements"]["My desk"]["devices"][0]["id"]
    ui.do("key", "Prior")
    check("keys", controls <= reached and arrows == (292, -91, 0) and one_step == (300, -100, 0) and typed == nonsense == 123.5
          and inches == unchanged == 254 and lowest == SMALL.id,
          f"missed {[w.winfo_class() for w in controls - reached]}, arrows {arrows}, undone {one_step}, typed {typed}, {nonsense}, inches {inches}")

    put(300, -100)
    first = copy.deepcopy(ui.data["desk"]["arrangements"]["My desk"])
    tab_to(page.names)
    keys = subprocess.Popen("sleep .4; xdotool key Down; sleep .2; xdotool key Return", shell=True)
    ui.do("key", "space")
    ui.spin(4, lambda: keys.poll() is not None)
    ui.spin(.2)
    ui.do("type", "Gaming"), ui.do("key", "Return")
    named = ui.data["desk"]["current"]
    tab_to(view)
    ui.do("key", "shift+Right")
    second = where()
    page.switch("My desk")
    check("names", named == "Gaming" and list(ui.data["desk"]["arrangements"]) == ["My desk", "Gaming"] and second == (310, -100, 0)
          and ui.data["desk"]["arrangements"]["My desk"] == first, f"now {named!r}, moved there to {second}, here {where()}")

    page.set_devices([PAD])
    away = where()
    page.set_devices([])
    for key in ("Right", "r", "Next", "space", "plus", "ctrl+z"):
        ui.do("key", key)
    ui.do("mousemove", *(round(v) for v in at(0, 0)), "click", 1)
    page.set_devices([KEYBOARD, PAD, SMALL])
    page.redo()
    check("devices", away == where(), f"unplugged at {away}, back at {where()}")

    page.select(SMALL.id)
    page.paint(red)
    lit = middle(ui.shot(), (255, 0, 0))
    page.device_buttons[4].invoke()
    page.device_buttons[5].invoke()
    page.paint(red)
    dark = middle(ui.shot(), (255, 0, 0))
    without = desk.places(ui.data["desk"], [KEYBOARD, PAD, SMALL])
    check("identify", ui.identified == [SMALL.id] and lit and not dark and set(without) == {KEYBOARD.id, PAD.id},
          f"reported {ui.identified}, lit {bool(lit)}, dark after {not dark}")
    ui.spin(.2)
    loaded = json.loads(ui.file.read_text())
    check("saved", desk.clean(loaded) == (ui.data["desk"], []) and on_the_desk(loaded), f"{len(ui.file.read_text())} bytes")

    ui.data["desk"].update(desk.clean(None)[0])
    ui.open(SIX)
    ui.spin(.2)
    ui.desk.select(MOUSE.id)
    ui.desk.paint(rainbow(SIX))
    ui.shot(f"desk-6-{dpi}")
    ui.root.destroy()
    check("errors", not ui.errors, "; ".join(ui.errors) or "none")


def speed():
    display(192)
    ui = make_host(TEN)
    page = ui.desk
    leds = sum(len(d.leds) for d in TEN)

    def until_drawn(action):
        start = time.perf_counter()
        action()
        ui.root.update()
        ui.root.winfo_pointerxy()  # a question to the X server, answered once it has done the rest
        return (time.perf_counter() - start) * 1000
    frames = [rainbow(TEN, i / 40) for i in range(40)]
    until_drawn(lambda: page.paint(frames[0]))
    items = len(page.view.find_all())
    paints = sorted(until_drawn(lambda: page.paint(frames[i % 40])) for i in range(1, 301))
    check("redraw", leds >= 400 and paints[150] < 10 and paints[285] < 33,
          f"{len(TEN)} devices, {leds} LEDs: median {paints[150]:.1f} ms, 95% {paints[285]:.1f} ms")
    page.select(KEYBOARD.id)
    e = page.entry
    moves = sorted(until_drawn(lambda: page.put("drag", x=e["x"] + (-1) ** i * 7, y=e["y"], angle=i)) for i in range(60))
    check("drag", moves[30] < 33, f"median {moves[30]:.1f} ms")
    check("items", len(page.view.find_all()) == items, f"{items} before, {len(page.view.find_all())} after")
    ui.shot("desk-10-192")
    ui.root.destroy()
    check("errors", not ui.errors, "; ".join(ui.errors) or "none")


def part(name):
    global TMP
    TMP = Path(tempfile.mkdtemp(prefix="v4desk-"))
    for folder in ("rt", "cfg", "cache", "hid"):
        (TMP / folder).mkdir(mode=0o700)
    os.environ.update(XDG_RUNTIME_DIR=str(TMP / "rt"), XDG_CONFIG_HOME=str(TMP / "cfg"), XDG_CACHE_HOME=str(TMP / "cache"),
                      V4_HIDRAW=str(TMP / "hid"))
    os.environ.pop("DISPLAY", None)  # never the user's screen
    try:
        window(int(name[6:])) if name.startswith("window") else globals()[name]()
    finally:
        for process in processes:
            process.terminate()
            process.wait(10)
        shutil.rmtree(TMP)
    return not results or not all(results)


def main():
    running = [(name, subprocess.Popen([sys.executable, __file__, name], text=True, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT)) for name in PARTS]
    failed, limit = [], time.monotonic() + 60
    for name, process in running:
        try:
            text = process.communicate(timeout=max(1, limit - time.monotonic()))[0]
        except subprocess.TimeoutExpired:
            process.terminate()
            text = "FAIL  no result in time\n" + process.communicate()[0]
        print(f"{name}\n{text}")
        if process.returncode:
            failed.append(name)
    print("Desk check:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(part(sys.argv[1]) if len(sys.argv) > 1 else main())
