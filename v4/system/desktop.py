"""Desktop integration: start at sign-in on Linux and Windows, and on Linux the app menu entry and GNOME shortcuts."""
import ast
import http.client
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from ..core.ipc import FROZEN, command, program
from ..core.settings import FOLDER, STYLES
from . import gamefiles

MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
KEY_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
AUTOSTART = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart/v4-lighting.desktop"
MENU = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications/v4-lighting.desktop"
WINDOWS = sys.platform == "win32"
RUN_KEY, RUN_NAME = r"Software\Microsoft\Windows\CurrentVersion\Run", "V4Lighting"  # of the signed-in user: no administrator needed


class InstallError(Exception):
    pass


def _quote(part):
    """For the line Exec, where a string is escaped twice."""
    return '"' + re.sub(r'([\\"`$])', lambda found: "\\\\" + found[1].replace("\\", "\\\\"), str(part)).replace("%", "%%") + '"'


def _entry(path, *arguments):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("[Desktop Entry]\nType=Application\nName=V4 Lighting\n"
                    "Comment=Keyboard and mousepad lighting\nCategories=Settings;HardwareSettings;\n"
                    f"Exec={' '.join(map(_quote, command(*arguments)))}\n"
                    f"Icon={FOLDER / 'v4/assets/icon.png'}\nStartupWMClass=V4-lighting\n", encoding="utf-8")


def _run_line():
    """The command that Windows runs at sign-in: without a console window, and with the Python that runs now."""
    if FROZEN:
        return subprocess.list2cmdline([str(program()), "--service"])
    python = Path(sys.executable)
    quiet = python.with_name("pythonw.exe")
    return subprocess.list2cmdline([str(quiet if quiet.is_file() else python), *command("--service")[1:]])


def _run_entry():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return str(winreg.QueryValueEx(key, RUN_NAME)[0])
    except OSError:
        return ""


def starts_at_login():
    """Whether this app does. An older program may have left an entry with the same file name."""
    if WINDOWS:
        return str(program()).casefold() in _run_entry().casefold()
    try:
        return _quote(FOLDER / "v4lighting.py") in AUTOSTART.read_text(encoding="utf-8")
    except OSError:
        return False


def start_at_login(enabled):
    if WINDOWS:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if enabled:
                winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, _run_line())
            elif starts_at_login():  # not the entry of another copy
                winreg.DeleteValue(key, RUN_NAME)
        return
    if enabled:
        _entry(AUTOSTART, "--service")
    else:
        AUTOSTART.unlink(missing_ok=True)


def _gsettings(action, schema, key, *value):
    try:
        return subprocess.run(["gsettings", action, schema, key, *value], text=True, check=True,
                              capture_output=True).stdout.strip()
    except FileNotFoundError:
        raise InstallError("GNOME settings are not available on this system.") from None
    except subprocess.CalledProcessError as error:
        raise InstallError(f"GNOME refused a setting: {error.stderr.strip()}") from None


def _binding(text):
    parts = text.casefold().replace("<primary>", "<ctrl>")  # GNOME may use either name for Ctrl
    return sorted(re.findall(r"<[^>]+>", parts)), parts.rsplit(">", 1)[-1]


def _shortcuts():
    """(its place in the settings of GNOME, what the program is given, its name, the keys)."""
    yield from ((f"{KEY_PATH}aurora-{style}/", ("--select", style), name, f"<Ctrl><Alt><Shift>{number}")
                for style, (number, name, _) in STYLES.items())
    yield f"{KEY_PATH}aurora-cycle/", ("--select", "next"), "Next style", "<Ctrl>Menu"
    yield f"{KEY_PATH}aurora-stop/", ("--select", "off"), "Release the lights", "<Ctrl><Alt><Shift>0"
    yield f"{KEY_PATH}aurora-saver/", ("--saver",), "Start the screen saver", "<Ctrl><Alt><Shift>9"


def _paths():
    return ast.literal_eval(_gsettings("get", MEDIA_KEYS, "custom-keybindings").removeprefix("@as "))


def _forget_gg():
    """Take the app out of SteelSeries GG's list, if GG runs and knows it."""
    from .steelseries_gg import GAME, address
    try:
        connection = http.client.HTTPConnection(*address(), timeout=2)
        try:
            connection.request("POST", "/remove_game", json.dumps({"game": GAME}), {"Content-Type": "application/json"})
            connection.getresponse().read()
        finally:
            connection.close()
    except (OSError, http.client.HTTPException):
        pass


def install():
    """Add the menu entry, login start and shortcuts. Stops before any change if a shortcut is taken. Returns what to tell the user."""
    if WINDOWS:
        try:
            start_at_login(True)
        except OSError as error:
            raise InstallError(f"Windows refused the sign-in entry: {error.strerror}") from None
        return ""
    try:
        own, existing, missing = list(_shortcuts()), _paths(), ""
    except InstallError:  # another desktop. The menu and the login work the same there
        own, existing, missing = [], [], "The shortcuts need GNOME. Here, set them in the keyboard settings of your system, with the commands in README.md.\n"
    for path in set(existing) - {entry[0] for entry in own}:
        schema = f"{MEDIA_KEYS}.custom-keybinding:{path}"
        taken = _binding(ast.literal_eval(_gsettings("get", schema, "binding")))
        for *_, keys in own:
            if taken == _binding(keys):
                name = ast.literal_eval(_gsettings("get", schema, "name"))
                raise InstallError(f"{keys} is already used by {name}. Nothing was changed.")
    for path, words, name, keys in own:
        schema = f"{MEDIA_KEYS}.custom-keybinding:{path}"
        for key, value in (("name", f"V4 Lighting: {name}"), ("binding", keys),
                           ("command", shlex.join(command(*words)))):
            _gsettings("set", schema, key, repr(value))
    if own:
        _gsettings("set", MEDIA_KEYS, "custom-keybindings",
                   repr(existing + [entry[0] for entry in own if entry[0] not in existing]))
    try:
        _entry(MENU)
        start_at_login(True)
    except OSError as error:
        raise InstallError(f"{error.filename} can't be written: {error.strerror}") from None
    return missing


def uninstall():
    """Remove what install() added, and the files that the app wrote into games. On Windows also the entry in SteelSeries GG. The presets stay."""
    gamefiles.remove_all()
    if WINDOWS:
        start_at_login(False)
        _forget_gg()
        return
    MENU.unlink(missing_ok=True)
    start_at_login(False)
    try:
        existing = _paths()
    except InstallError:
        return  # without GNOME's settings there are no shortcuts of ours
    own = {entry[0] for entry in _shortcuts()}
    for path in own:
        subprocess.run(["gsettings", "reset-recursively", f"{MEDIA_KEYS}.custom-keybinding:{path}"], check=False)
    _gsettings("set", MEDIA_KEYS, "custom-keybindings", repr([path for path in existing if path not in own]))
