"""The live picture of the keyboard and mousepad."""
import tkinter as tk

from ..core import layout
from .theme import BG, CARD, FONT, MUTED, TEXT, UNLIT, hexa, ink


class Preview(tk.Canvas):
    def __init__(self, parent, px, touch):
        """`touch(place)` is called for a key that is clicked."""
        super().__init__(parent, width=px(900), height=px(278), bg=BG, highlightthickness=0)
        self.px, self.touch = px, touch
        self.touched = self.followed = None
        self.shown = None  # function(place, color of the light) giving the color to show instead
        unit, left, top = 35, 34, 30
        self.pad = self.shape(6, 6, 888, 266, 22, fill=CARD, outline=UNLIT, width=self.px(6))
        self.lights, self.legends, self.painted = {}, {}, {}
        for text, row, column, x, width, *_ in layout.KEYS:
            place = row, column
            px, py = left + x * unit, top + row * unit + (8 if row else 0)
            tag = f"key{row}_{column}"
            self.lights[place] = self.shape(px, py, width * unit - 4, unit - 4, 6, fill=UNLIT, outline=UNLIT,
                                            width=self.px(2), tags=tag)
            self.legends[place] = self.create_text(self.px(px + (width * unit - 4) / 2), self.px(py + (unit - 4) / 2),
                                                   text=text, fill=MUTED, font=(FONT, 7), tags=tag)
        self.bind("<Button-1>", self.hit)
        self.bind("<B1-Motion>", self.hit)
        self.bind("<ButtonRelease-1>", lambda _: setattr(self, "touched", None))

    def shape(self, x, y, w, h, radius, **options):
        a, b, r = x + w, y + h, radius
        points = (x + r, y, a - r, y, a, y, a, y + r, a, b - r, a, b, a - r, b, x + r, b, x, b, x, b - r, x, y + r, x, y)
        return self.create_polygon([self.px(p) for p in points], smooth=True, **options)

    def hit(self, event):
        """Report each key once while the mouse is pressed on it or dragged across."""
        found = {tag for item in self.find_overlapping(event.x, event.y, event.x, event.y)
               for tag in self.gettags(item)}
        place = next((place for place in self.lights if "key%d_%d" % place in found), None)
        if place == self.touched:
            return
        self.touched = place
        if place:
            self.touch(place)

    def mark(self, followed, clickable):
        """Outline the key the mousepad follows, and show whether a click does something."""
        self.followed = followed
        self.config(cursor="hand2" if clickable else "")
        self.painted.clear()

    def paint(self, place, value):
        if self.shown:
            value = self.shown(place, value)
        if self.painted.get(place, "") == value:
            return
        self.painted[place] = value
        color = UNLIT if value is None else hexa(value)
        self.itemconfigure(self.lights[place], fill=color, outline=TEXT if place == self.followed else color)
        self.itemconfigure(self.legends[place], fill=MUTED if not value else ink(value))

    def draw(self, keys, pad):
        for row, column in self.lights:
            self.paint((row, column), keys[row][column])
        self.itemconfigure(self.pad, outline="#%02x%02x%02x" % tuple(pad))

    def blank(self):
        for place in self.lights:
            self.paint(place, None)
        self.itemconfigure(self.pad, outline=UNLIT)
