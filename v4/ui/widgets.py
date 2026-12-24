"""The building blocks every page is made of. App in window.py is made from them, so a page calls them on it."""
import json
import math
import tkinter as tk
from tkinter import colorchooser, filedialog, font, messagebox, ttk

from ..core import settings
from .theme import ACCENT, CARD, DARK, FONT, LINE, MUTED, RAISED, TEXT, WARN, hexa, ink

JSON = [("V4 Lighting settings", "*.json")]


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


class Widgets:
    """Needs from the window: root, scale, body, page, turned, set(), save(), show() and note()."""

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
        field = tk.Entry(parent, textvariable=variable, bg=RAISED, fg=TEXT, insertbackground=TEXT, relief="flat",
                         bd=self.px(6), selectbackground=ACCENT, selectforeground=DARK, font=(FONT, 10),
                         highlightthickness=self.px(1), highlightbackground=LINE, highlightcolor=TEXT, **options)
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
                  foreground=[("disabled", MUTED)], selectbackground=[("readonly", "")],
                  selectforeground=[("readonly", TEXT)])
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

    # Files

    def export_as(self, name, data, done):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", initialfile=name, filetypes=JSON)
        if path:
            try:
                settings.write(path, json.dumps(data, indent=2))
                self.note(done)
            except OSError as error:
                self.note(f"Could not export: {error.strerror}", WARN)

    def ask_file(self, use):
        path = filedialog.askopenfilename(parent=self.root, filetypes=JSON)
        if path:
            use(path)

    def warn_import(self, text, problems):
        if problems:
            more = f" and {len(problems) - 12} more" if len(problems) > 12 else ""
            messagebox.showwarning("Import", f"{text}\n{', '.join(problems[:12])}{more}", parent=self.root)
