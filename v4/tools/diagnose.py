"""`v4lighting.py --diagnose`: what a problem report needs, as text to read before it is sent anywhere.

It names the version, the system, the connected USB lights by their model numbers and the last lines of the log, on Linux also what was
installed for them and whether this user can use them. Serial numbers, addresses of network lights and the name of the user are taken out.
It sends nothing and opens no device.
"""
import importlib.util
import os
import platform
import re
import shutil
import sys
from pathlib import Path

from .. import __version__
from ..core import settings

LINES = 60
PRIVATE = ((re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b"), "<address>"),     # Bluetooth and network cards
           (re.compile(r"dev_(?:[0-9A-Fa-f]{2}_){5}[0-9A-Fa-f]{2}"), "dev_<address>"),    # as BlueZ names a Bluetooth device
           (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<address>"),                      # network lights
           (re.compile(r"(banlanx|elk|sp6xx|hue|nanoleaf|wled|lifx|kasa|yeelight|twinkly|govee|homeassistant):[\w.-]+"), r"\1:<id>"))


def clean(text):
    """The text without what says whose computer it is."""
    for found, instead in PRIVATE:
        text = found.sub(instead, text)
    home = str(Path.home())
    for part in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        text = re.sub(re.escape(part), "~", text, flags=re.IGNORECASE)
    user = os.environ.get("USERNAME") or os.environ.get("USER") or os.environ.get("LOGNAME")
    return re.sub(rf"\b{re.escape(user)}\b", "<user>", text, flags=re.IGNORECASE) if user and len(user) > 2 else text


def _usb():
    try:
        from ..devices import detect
        return sorted({f"{found.id}  {found.kind}  {found.name}" for found in detect.search() if found.link == "USB"}) or ["none found"]
    except Exception as error:  # a report with a gap is better than none
        return [f"could not be listed: {type(error).__name__}"]


def _log(name):
    try:
        lines = (settings.data() / name).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ["(none)"]
    return lines[-LINES:] or ["(empty)"]


def _linux():
    """What only Linux has: what the package or a password installed, and which lights this user can use."""
    try:
        from ..devices import inside
        from ..system import qt, setup
        try:
            name = platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
        except OSError:
            name = "Linux"
        lines = [f"{name}, {os.environ.get('XDG_SESSION_TYPE') or 'unknown'} session, desktop {os.environ.get('XDG_CURRENT_DESKTOP') or 'unknown'}",
                 f"The app is in {setup.PACKAGE.parent}", f"Qt: {qt.problem() or 'can be used'}"]
        for what, paths in (("Device rules", (setup.RULES, setup.PACKAGED_RULES, setup.QMK_RULES)), ("Programs that run as root", (setup.MOUSE, setup.LINK, setup.KEY_LIGHT, setup.BUS))):
            lines.append(f"{what}: {', '.join(str(path) for path in paths if path.exists()) or 'none'}")
        lines += [f"parec, for music: {'there' if shutil.which('parec') else 'missing'}", f"OpenRazer: {'there' if importlib.util.find_spec('openrazer') else 'not installed'}",
                  f"Missing: {', '.join(setup.missing()) or 'nothing'}", "Lights with a driver of this app:"]
        nodes = [f"  {light}: {'can be used' if os.access(node, os.R_OK | os.W_OK) else 'no access'}" for light, node in setup.all_light_nodes()]
        return lines + (nodes or ["  none found"]) + ["Memory modules that Linux shows:", *(f"  {one}" for one in inside.told() or ["none"])]
    except Exception as error:
        return [f"could not be read: {type(error).__name__}: {error}"]


def report():
    lines = [f"V4 Lighting {__version__}{' (ready-built)' if getattr(sys, 'frozen', False) else ''}",
             f"{platform.system()} {platform.release()} {platform.version()}, {platform.machine()}, Python {platform.python_version()}",
             *(() if sys.platform == "win32" else ("", *_linux())),
             "", "USB devices:", *(f"  {line}" for line in _usb()),
             "", "The last lines of the log:", *_log("status.log"),
             "", "What the service said when it failed:", *_log("service-errors.log")]
    return clean("\n".join(lines))
