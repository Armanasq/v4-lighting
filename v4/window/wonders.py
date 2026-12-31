"""What the page of two effects shows and can do, under the name `Q`: the last songs of What the Music Leaves, and the letter of The Sealed Letter. See core/keepsakes.py.
And what each of the wonders waits for: some are dark or stand still until then, which looks broken to who has just chosen one."""
import datetime
import json

import numpy as np
from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import ipc, keepsakes
from ..engine import native, samples, silence

WHERE = "at the beginning", "in the first half", "in the middle", "in the second half", "at the end"
LONGEST = 60  # days until a letter opens
WAITS = {"sea": "Press some keys, and each throws up a wave.",
         "drummer": "Play some music. It is dark until then.",
         "unsent": "It stands still until you begin.",
         "silence": f"Play a song for at least {silence.ENOUGH:.0f} seconds, then press pause.",
         "elsewhere": "It stands still until you type or use the mouse. Then it moves too slowly to see.",
         "sealed": "Type or move the mouse, and watch where the blue light goes.",
         "being": "Stop typing for a moment, and it comes out.",
         "dream": "It dreams in the evening, when nobody has used the computer for 10 minutes. By day you see your screen."}


def told(look):
    """What it is and what it waits for, if this profile shows a wonder: {"pattern", "about", "waits"}, or {}. The upper one, if there are two."""
    pattern = next((layer["pattern"] for layer in reversed(look["layers"]) if layer["pattern"] in WAITS and layer.get("on", True)), "")
    if not pattern:
        return {}
    known = [sample for sample in samples.SAMPLES if sample["category"] == "Wonders" and pattern in (layer["pattern"] for layer in sample["look"].get("layers", (sample["look"],)))]
    return {"pattern": pattern, "waits": WAITS[pattern], "about": max(known, key=lambda sample: sample["name"] == look["name"])["about"]}


class Wonders(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.stamp, self.data, self.asking = bridge, -1, {"songs": [], "letter": None}, False  # asking: the letter may be opened now, and the guess comes first
        bridge.ticked.connect(self.look)
        self.look()

    def look(self):
        stamp = keepsakes.stamp()
        if stamp != self.stamp:
            self.stamp, self.data = stamp, keepsakes.read()
            self.changed.emit()

    @Property("QVariantList", notify=changed)
    def songs(self):
        """The latest first."""
        palette = np.array([[c >> 16 & 255, c >> 8 & 255, c & 255] for c in native.patterns()["silence"].colors]) / 255
        count = len(self.data["songs"])
        return [{"number": n, "colors": ["#" + bytes(np.round(255 * color).astype(np.uint8)).hex() for color in silence.row(song, palette)],
                 "name": f"Song {count - n} of {count}, the latest first. It was loudest {WHERE[int(np.argmax(song['loud'])) * 5 // keepsakes.COLUMNS]}."}
                for n, song in reversed(list(enumerate(self.data["songs"])))]

    @Slot(int)
    def again(self, number):
        ipc.leave("wonder", json.dumps({"pattern": "silence", "again": number}))

    @Slot()
    def forget(self):
        keepsakes.forget()
        self.look()

    @Property("QVariantMap", notify=changed)
    def letter(self):
        """{} if none is sealed yet: the light does that when it shows."""
        letter = self.data["letter"]
        if not letter:
            return {}
        left, calls = letter["opens"] - keepsakes.today(), letter["won"] + letter["lost"]
        day = datetime.date(1970, 1, 1) + datetime.timedelta(days=letter["opens"])
        found = {"proof": f"Write down {keepsakes.sign(letter)}: when the letter opens, it shows what this code was made from, and that fits only the letter that was sealed.",
                 "left": max(left, 0), "day": f"{day.day} {day:%B %Y}", "calls": calls, "opened": letter["opened"], "ready": left <= 0 or self.asking,
                 "choices": [{"name": name, "label": label} for name, label in keepsakes.SIGNALS.items()]}
        if letter["opened"]:
            guess, truth, likely = keepsakes.SIGNALS.get(letter["guess"]), keepsakes.SIGNALS[letter["signal"]], keepsakes.luck(letter["won"], letter["lost"])
            found["truth"] = f"It followed {truth[0].lower() + truth[1:]}."
            found["said"] = "You guessed right." if letter["guess"] == letter["signal"] else f"Your guess was: {guess[0].lower() + guess[1:]}." if guess else "You did not guess."
            found["score"] = (f"Of {calls} calls the light came to the amber place first in {letter['won']}, and to a hidden place somewhere else in {letter['lost']}. " +
                              ("That is too few to tell skill from luck." if calls < 10 else "Luck alone would hardly do that. You can steer it." if likely < .01 else
                               "Luck alone does as well quite often, so there is no sign that you could steer it.")) if calls else "No call was answered."
            found["proof"] = f"The code {keepsakes.sign(letter)}, which was here from the first day, is how the SHA-256 of {letter['salt']}{letter['signal']} begins."
        return found

    @Slot(int)
    def setDays(self, days):
        """How many days from now it opens."""
        if self.data["letter"] and not self.data["letter"]["opened"]:
            keepsakes.mark(opens=keepsakes.today() + min(max(days, 1), LONGEST))
            self.look()

    @Slot()
    def now(self):
        """Do not wait for the day."""
        self.asking = True
        self.changed.emit()

    @Slot(str)
    def open(self, guess):
        """`guess`: one of keepsakes.SIGNALS, or "" for who does not know."""
        if guess in ("", *keepsakes.SIGNALS) and self.letter.get("ready"):
            self.asking = False
            keepsakes.mark(guess=guess, opened=True)
            self.look()

    @Slot()
    def another(self):
        keepsakes.tear()
        self.asking = False
        self.look()
