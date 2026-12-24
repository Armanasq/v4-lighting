"""What the lights of the network and of Bluetooth say about themselves, and what only their user can tell the app.

All of it comes from `python -m v4.devices.network`, one process for each question, so that a light that does not answer
can never stop the window.
"""
import json
import logging
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, Signal

from ..core import settings


class Lamps(QObject):
    changed, failed, answered = Signal(), Signal(str), Signal(dict, dict)  # answered: a question with "do" and the rest, and what came back

    def __init__(self):
        super().__init__()
        self.known, self.questions, self.asking = {}, [{"do": "lights"}], None  # known: {id: an entry of "lights" in manage.py}
        self.families = {}  # as manage.py describes them

    def ask(self, **question):
        """See manage.py for the questions. They go out one after the other; `changed` or `failed` follow.
        A question replaces one of its kind for the same light that still waits, as while a slider is dragged."""
        same = [q for q in self.questions if (q["do"], q.get("id")) == (question["do"], question.get("id"))]
        for old in same:
            self.questions.remove(old)
        self.questions.append({**(same[-1] if same else {}), **question})

    def effects(self, id):
        return self.known.get(id, {}).get("effects", [])

    def own(self, id):
        """The effect of its own that a light runs whatever the profile says: name, speed 1 to 10, brightness in percent. Or None."""
        own, names = self.known.get(id, {}).get("own"), self.effects(id)
        if not own or own["effect"] > len(names):
            return None
        return {"name": names[own["effect"] - 1], "speed": own["speed"], "brightness": round(own["brightness"] / 2.55)}

    def play(self, id, own):
        """The same back: let the light run it, or None for the profile again."""
        told = own and {"effect": self.effects(id).index(own["name"]) + 1, "speed": own["speed"], "brightness": round(own["brightness"] * 2.55)}
        self.known[id] = {**self.known[id], "own": told}  # shown at once
        self.ask(do="play", id=id, **(told or {"effect": None}))
        self.changed.emit()

    def poll(self):
        """Take over an answer that has come, and ask the next question. Called with every picture."""
        if self.asking and not self.asking[0].is_alive():
            (_, answer, question), self.asking = self.asking, None
            if "lights" in answer:
                self.families = answer["families"]
                if not self.questions:  # else the answer is older than what the user has just chosen
                    self.known = {light["id"]: {**light, "effects": answer["families"][light["family"]]["effects"]} for light in answer["lights"]}
                    self.changed.emit()
            if "error" in answer:
                self.failed.emit(answer["error"])
            self.answered.emit(question, answer)
        if self.questions and not self.asking:
            answer, question = {}, self.questions.pop(0)
            self.asking = threading.Thread(target=self._talk, args=(question, answer), daemon=True), answer, question
            self.asking[0].start()

    @staticmethod
    def _talk(question, answer):
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        try:
            told = subprocess.run([sys.executable, "-m", "v4.devices.network"], input=json.dumps(question), capture_output=True,
                                  text=True, timeout=30, cwd=settings.FOLDER, **options).stdout
            answer.update(json.loads(told))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            logging.warning("The helper for network lights: %s", type(error).__name__)
            answer["error"] = "The lights of the network did not answer. Try again."
