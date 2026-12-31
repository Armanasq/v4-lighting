"""When the screen saver comes, and what the lights show meanwhile. The picture is drawn by window/saver.py, a process of its own that is there only as long as the saver.

    saving.step(now, idle, data, battery, away)     with every step of the service
    saving.layer                                    what all lights show instead of their looks, or None

That process says in shared memory ("saver") twice a second what it plays: {"stamp", "saver": {"name", "seed", "stage", "began", ...}}. So a saver begins for the lights when it begins on the
screen, ends with it, also if it crashed (LOST), and none of the two waits for the other. A small one in the app's window only plays there and says nothing here.

It comes after so many minutes without a key or the mouse, by the same clock as every screen saver, and only if system/awake.py finds nothing against it. That is asked shortly before (ASK) and
then every few seconds, on a thread, as the answer takes a while. Once it was ended, the clock begins anew by itself, as something was touched.
"""
import logging
import sys
import threading

from ..core import ipc, savers
from ..system import awake

LOST, HANGS = 3, 20  # seconds without a word after which the process that plays it is gone, and which it may take while it is still there: on a computer with too much to do
ASK, AGAIN = 6, 5  # seconds before it is due that is asked whether it may come, and until it is asked again
STARTS = 20     # seconds that its process may take to begin. After that it is started again when it is due


class Saving:
    def __init__(self, why=awake.why, begin=awake.begin):
        self.live, self.why, self.begin = ipc.Live("saver"), why, begin
        self.layer, self.against, self.asked, self.asking = None, None, -1e9, None   # against: why it may not come now, "" for nothing, None if it was not asked
        self.process, self.started = None, -1e9

    def step(self, now, idle, data, battery=False, away=False, hand=None):
        self.layer = self.playing(now)
        if self.process and self.process.poll() is not None:
            self.process = None
        said = data.get("saver")
        if not isinstance(said, dict) or not said.get("on") or not idle or away or self.layer or battery and not said.get("battery"):
            self.against = None
            return
        seconds = said.get("minutes", savers.USUAL["minutes"]) * 60
        unused = idle()
        if unused < seconds - ASK:
            self.against = None
            return
        if not self.asking and now - self.asked >= AGAIN:
            self.asked, self.against = now, None
            self.asking = threading.Thread(target=self._ask, daemon=True)
            self.asking.start()
        if unused >= seconds and self.against == "" and not self.process and now - self.started > STARTS:
            self.started = now
            logging.info("The screen saver comes")
            self.process = self.begin("idle", hand=hand)

    def _ask(self):
        try:
            found = self.why()
        except Exception as error:  # then rather none than one over a film
            logging.warning("Whether a screen saver may come: %s", error)
            found = "it could not be found out"
        self.against, self.asking = found, None

    def playing(self, now):
        try:
            said = self.live.read()
            there = self.process and self.process.poll() is None
            if 0 <= now - said["stamp"] < (HANGS if there else LOST) and isinstance(said["saver"], dict):
                before = self.layer
                return before if before and before["saver"] == said["saver"] else {"id": "saver", "pattern": "saver", "saver": said["saver"]}
        except (TypeError, KeyError):
            pass
        return None


if __name__ == "__main__":
    print(awake.why() or "Nothing speaks against a screen saver now", file=sys.stderr)
