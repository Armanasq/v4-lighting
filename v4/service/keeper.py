"""Starts the lighting service again when it crashes, so one fault doesn't leave the lights off until somebody notices.

It runs the service as a process of its own: that also covers a crash in native code and a service that hung and was ended by
its watchdog (loop.py). It gives up after CRASHES crashes in WITHIN seconds, as something that fails every time would go on forever.
"""
import logging
import subprocess
import time
from logging.handlers import RotatingFileHandler

from ..core import ipc, settings

CRASHES, WITHIN = 4, 600
PAUSES = 1, 5, 20  # seconds before the first, second and third new start


def log_to(folder):
    """Write the log there, from the first line on: what fails while starting must be found too. Returns False if that can't be done."""
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        handler = RotatingFileHandler(folder / "status.log", maxBytes=200000, backupCount=2, encoding="utf-8", delay=True)
    except OSError:  # a folder that can't be written is no reason to stay dark
        handler = logging.NullHandler()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=[handler], force=True)
    return not isinstance(handler, logging.NullHandler)


def keep(command, run=subprocess.run, sleep=time.sleep, clock=time.monotonic, errors=None):
    """Run `command` until it ends by itself. Returns its last exit code. `errors`: a file for what it says on stderr."""
    crashes, options = [], {"creationflags": subprocess.CREATE_NO_WINDOW} if ipc.WINDOWS else {}
    if errors:  # without it a process without a console has nowhere to say why it failed
        options.update(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=errors)
    while True:
        code = run(command, **options).returncode
        if not code or (ipc.RUNTIME / "quit").exists():
            return code
        now = clock()
        crashes = [at for at in crashes if now - at < WITHIN] + [now]
        if len(crashes) >= CRASHES:
            logging.error("The lighting service crashed %d times in %d minutes and is not started again (exit code %s)", len(crashes), WITHIN // 60, code)
            return code
        logging.error("The lighting service crashed (exit code %s). Starting it again", code)
        sleep(PAUSES[min(len(crashes), len(PAUSES)) - 1])


def main():
    folder = settings.data()
    log_to(folder)
    try:
        errors = open(folder / "service-errors.log", "a", encoding="utf-8")
    except OSError:
        errors = None
    raise SystemExit(keep(ipc.command("--service", "--worker"), errors=errors))
