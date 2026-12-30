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

from ..core import ipc, settings
from ..devices import power


class Lamps(QObject):
    changed, failed, answered = Signal(), Signal(str), Signal(dict, dict)  # answered: a question with "do" and the rest, and what came back

    def __init__(self):
        super().__init__()
        self.known, self.questions, self.asking = {}, [{"do": "lights"}], None  # known: {id: an entry of "lights" in manage.py}
        self.families = {}  # as manage.py describes them
        self.process, self.unwanted = None, None  # the one that asks now; and (a question that was taken back, the lights before it)

    def ask(self, **question):
        """See manage.py for the questions. They go out one after the other; `changed` or `failed` follow.
        A question replaces one of its kind for the same light that still waits, as while a slider is dragged. Returns what `answered` will name."""
        same = [q for q in self.questions if (q["do"], q.get("id")) == (question["do"], question.get("id"))]
        for old in same:
            self.questions.remove(old)
        self.questions.append({**(same[-1] if same else {}), **question})
        return self.questions[-1]

    def take_back(self, question):
        """The user does not want what this question adds. Its answer is not heard, whenever it comes."""
        waiting = [q for q in self.questions if q is not question]
        if len(waiting) < len(self.questions):
            self.questions[:] = waiting
        elif self.asking and self.asking[2] is question:
            self.unwanted = question, {*self.known}
            if self.process:
                self.process.kill()  # before it has saved anything. If it was faster, poll() removes that again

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

    def feed(self, id, said):
        """What the user says about what feeds a strip, see devices/power.py."""
        self.known[id] = {**self.known[id], "supply": said, "tells": "", "odd": []}  # shown at once, and what follows from it with the answer
        self.ask(do="feed", id=id, **{key: said.get(key) for key in power.ANSWERS})
        self.changed.emit()

    def poll(self):
        """Take over an answer that has come, and ask the next question. Called with every picture."""
        if self.asking and not self.asking[0].is_alive():
            (_, answer, question), self.asking = self.asking, None
            unwanted, self.unwanted = self.unwanted, None
            if unwanted and question is unwanted[0]:
                self.questions.insert(0, {"do": "lights", "without": unwanted})  # first of all: what is new then came from that one
                return
            elif "without" in question and "lights" in answer:
                gone, before = question["without"]
                self.questions[:0] = [{"do": "remove", "id": light["id"]} for light in answer["lights"]
                                      if light["id"] not in before and light["family"] == gone["family"] and light["id"] in gone.get("ids", [light["id"]])]
            if "lights" in answer:
                self.families = answer["families"]
                before = self.known if self.questions else {}  # then the answer is older than what the user has just chosen. Only what is new counts
                self.known = {light["id"]: before.get(light["id"]) or {**light, "effects": answer["families"][light["family"]]["effects"]} for light in answer["lights"]}
                self.changed.emit()
            if "error" in answer:
                self.failed.emit(answer["error"])
            self.answered.emit(question, answer)
        if self.questions and not self.asking:
            answer, question = {}, self.questions.pop(0)
            self.asking = threading.Thread(target=self._talk, args=(question, answer), daemon=True), answer, question
            self.asking[0].start()

    def _talk(self, question, answer):
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        try:
            with subprocess.Popen(ipc.helper("v4.devices.network"), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, cwd=settings.FOLDER, **options) as process:
                self.process = process
                try:
                    if self.unwanted and self.unwanted[0] is question:  # while it was being started
                        process.kill()
                    told = process.communicate(json.dumps({key: value for key, value in question.items() if key != "without"}), timeout=30)[0]
                finally:
                    self.process = None
                    process.kill()
            answer.update(json.loads(told))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            if not (self.unwanted and self.unwanted[0] is question):
                logging.warning("The helper for network lights: %s", type(error).__name__)
            answer["error"] = "The lights of the network did not answer. Try again."
