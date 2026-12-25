"""The window. It edits settings and shows live frames; the service drives the lights."""
import sys
import threading
import time
import tkinter as tk

from ..core import ipc, scene, settings
from ..system import setup
from .preview import Preview
from .theme import (  # noqa: F401  pages may import their colors from here too
    ACCENT, BG, CARD, DARK, FONT, LINE, MUTED, RAISED, SIDE, TEXT, UNLIT, WARN)
from .widgets import Widgets, tree


class App(Widgets):
    def __init__(self, root):
        self.root = root
        self.scale = root.winfo_fpixels("1i") / 96
        self.stamp = settings.stamp()
        self.data, problems = settings.load()
        self.live, self.presses = ipc.Live(), ipc.Presses()
        self.page = self.shown = None
        self.pending = None
        self.turned = {}  # which part of a long list is shown
        self.started, self.status_text = 0., None
        self.fix = self.working = self.next = None
        root.title("V4 Lighting")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.icon = tk.PhotoImage(file=str(settings.FOLDER / "v4/assets/icon.png"))
        root.iconphoto(True, self.icon)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.style_lists()
        from .demos import Demos  # here, because a page may import from this module
        from .pages.apps import Apps
        from .pages.desk import Desk
        from .pages.devices import Devices
        from .pages.profiles import Profiles
        from .pages.settings import Settings
        from .pages.styles import Styles
        from .pages.tester import Page as Tester
        self.styles, self.profiles, self.apps = Styles(self), Profiles(self), Apps(self)
        self.devices, self.settings, self.demos = Devices(self), Settings(self), Demos(self)
        self.desk = Desk(self, lambda x, y: self.presses.send((x, y), on_desk=True), self.identify)

        def test():
            self.tester = Tester(self)
            self.preview.shown = self.tester.color
        self.pages = {
            "profiles": ("Profiles", "Save complete looks and switch between them.", self.profiles.show),
            "apps": ("Apps", "Give an app its own lights. They change when its window comes to the front.", self.apps.show),
            "desk": ("Desk", "Arrange your devices the way they stand, and switch each one's lights on or off.", self.desk.page),
            "tester": ("Key tester", "Press the real keys. They don't work this window while this page is open.", test),
            "devices": ("Devices", "Keyboards, mice and light controllers connected to this computer.", self.devices.page),
            "settings": ("Settings", "These apply to every style.", self.settings.show),
        }
        self.build()
        self.show(settings.selected())
        if problems:
            self.note_problems()
        self.tick()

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

    def identify(self, device):
        if self.shown == "off":
            self.note("The lights are released. Pick a style first.", WARN)
        else:
            ipc.leave("identify", device)

    def close(self):
        self.desk.leave()
        if self.pending:
            self.flush()
        if self.next:
            self.root.after_cancel(self.next)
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
            tab(page, name, lambda p=page: self.page == p == "tester" or self.show(p)).pack(side="bottom", fill="x", pady=(0, px(4)))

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
        self.preview = Preview(main, self.px, self.touch)
        self.preview.pack()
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
        action, explanation = setup.about(job)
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
        self.desk.leave()
        self.preview.shown = None
        if page != self.page:
            self.note("")  # it was about the page before
        self.page = page
        if page not in self.pages:
            self.shown = page
        for key, button in self.tabs.items():
            on = key == page
            button.config(bg=ACCENT if on else SIDE, fg=DARK if on else TEXT, highlightbackground=ACCENT if on else SIDE,
                          activebackground=ACCENT if on else RAISED, activeforeground=DARK if on else TEXT)
        for child in self.body.winfo_children():
            child.destroy()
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
            self.styles.show()
        if place is not None:
            widgets = list(tree(self.body))
            widgets[min(place, len(widgets) - 1)].focus_set()
        self.mark_followed()

    # Live preview

    def touch(self, place):
        """A click on a key in the picture presses it for the lights. Nothing is typed anywhere."""
        self.presses.send(place)
        self.follow(place)
        if self.page in settings.STYLES and self.page != "drop" and not self.preview.followed:
            color = self.preview.painted.get(place)
            self.note(f"{self.preview.itemcget(self.preview.legends[place], 'text') or 'Space'}: "
                      f"{'no light' if color is None else '#%06X' % color}. "
                      "This style does not react to keys. Water Drop does.")

    def follow(self, place):
        if self.page == "aurora" and self.data["aurora"]["pad"]["mode"] == "key" and place[1] < 22:
            self.set(self.data["aurora"]["pad"], "key", list(place))
            self.mark_followed()

    def mark_followed(self):
        pad = self.data["aurora"]["pad"]
        active = self.page == "aurora" and pad["mode"] == "key"
        self.preview.mark(tuple(pad["key"]) if active else None, active or self.page == "drop")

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
            self.preview.blank()
        self.devices.follow(frame)
        self.desk.follow([scene.BLACKWIDOW_V4, scene.GOLIATHUS], self.desk_colors(frame))
        self.next = self.root.after(33, self.tick)

    def desk_colors(self, frame):
        """{device id: color of each LED, None if unknown}. Empty without a fresh frame, which shows all as off."""
        if not frame or frame["style"] == "off" or time.monotonic() - frame["stamp"] > 2:
            return {}
        (r, g, b), keys = frame["pad"], {(r, c): v for r, row in enumerate(frame["keys"]) for c, v in enumerate(row)}
        return {scene.BLACKWIDOW_V4.id: [keys.get((led.row, led.column)) for led in scene.BLACKWIDOW_V4.leds],
                scene.GOLIATHUS.id: [r << 16 | g << 8 | b]}

    def come_forward(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def draw(self, frame):
        if frame["style"] == "off":
            self.status_text = None
            self.status.config(text="●  Released", fg=MUTED)
            self.show_fix(None, "")
            self.preview.blank()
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
        self.preview.draw(frame["keys"], frame["pad"])
        self.styles.follow(frame)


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
