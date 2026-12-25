"""What earlier versions of V4 Lighting have left on this computer. They could get and start OpenRGB, a program of others; this one has its own
drivers and does neither. Only what such a version made itself is touched, never an OpenRGB that the user has installed or started.
"""
import json
import os
import shutil
import signal
import time
from pathlib import Path

from ..core import ipc

DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "v4-lighting"
COPY = DATA / "openrgb"
SETTINGS = DATA / "openrgb-settings", Path.home() / ".var/app/org.openrgb.OpenRGB/config/v4-lighting"  # the second was for the one from Flatpak
RULE = Path("/etc/udev/rules.d/70-v4-openrgb.rules")  # goes away with the job "remove-openrgb" of setup-root.sh
NOTE = ipc.RUNTIME / "openrgb.json"  # the process that such a version started, and when that began


def _born(pid):
    """When a process started, in clock ticks since the computer did, or None if it ended. Tells it from a later one with the same number."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
        return None if fields[0] == "Z" else int(fields[19])
    except (OSError, IndexError, ValueError):
        return None


def end():
    """Stop the server that an earlier version started, if its note says that this very process is it."""
    try:
        note = json.loads(NOTE.read_text())
        pid, born = note["pid"], note["born"]
    except (OSError, ValueError, KeyError, TypeError):
        return
    ours = type(pid) is int and type(born) is int and _born(pid) == born
    for kind, patience in ((signal.SIGTERM, 3), (signal.SIGKILL, 1)) if ours else ():
        try:
            os.killpg(pid, kind)  # it has a session of its own, so this is it and what it started
            until = time.monotonic() + patience
            while time.monotonic() < until:
                os.killpg(pid, 0)  # fails when the last of them is gone
                time.sleep(.02)
        except OSError:
            break
    NOTE.unlink(missing_ok=True)


def remove():
    """End that server, and delete the copy of OpenRGB that was downloaded for this app, with its settings and what is left of a download."""
    end()
    for path in (COPY, DATA / "openrgb.new", *SETTINGS):
        shutil.rmtree(path, ignore_errors=True)  # a link of the user is left alone
    for path in DATA.glob("openrgb-*.part"):
        path.unlink(missing_ok=True)


def rule():
    """Whether the system rule that an earlier version added for OpenRGB is still there. Its first line says whose it is."""
    try:
        return RULE.read_text(errors="replace").startswith("# Installed by V4 Lighting")
    except OSError:
        return False
