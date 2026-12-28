"""The one file that lets a game send its values to this app: Valve's Game State Integration. The game reads a small config file in its folder and then
sends JSON by HTTP POST to the address in it, see service/games.py. Nothing is read from a game, and nothing but this file is written into one.

The file is found through Steam's own library list, written only when the user asks, and never over one that isn't this app's.

Where things are is what two independent sources agree on: the folders of Steam from steamlocate (MIT) and protontricks (GPL-3.0), the library list
and appmanifest from those and antonpup's CounterStrike2GSI (GPL-3.0), the folder of CS2 from that and drweissbrot/cs-hud (ISC), the folder of
Dota 2 from antonpup/Dota2GSI, xzion/dota2-gsi (MIT) and MrBean355/admiralbulldog-sounds (Apache-2.0).
"""
import contextlib
import os
import re
import secrets as randomness
import sys
from pathlib import Path

from ..core import secrets

KEY = "games.json"  # in secrets.folder(): {"version", "port", "token", "files": {game: path of the file that was written}}
PORT = 47635        # of 127.0.0.1, where the games send. Another one in games.json counts instead, once the files are written again
NAME = "gamestate_integration_v4lighting.cfg"
OURS = '"V4 Lighting"'  # the first line of our file. A file without it is someone else's
LARGEST = 1_000_000     # bytes of a file of Steam that is read
# key: (name, app id in Steam, folder in the game's folder that has to be there, folder under that for the file, what the game is asked to send)
GAMES = {"cs2": ("Counter-Strike 2", 730, "game/csgo/cfg", "", ("provider", "round", "player_id", "player_state", "player_weapons")),
         "dota": ("Dota 2", 570, "game/dota/cfg", "gamestate_integration", ("provider", "player", "hero"))}


def access():
    """(port, token), made and kept the first time."""
    said = secrets.read(KEY)
    port, token = said.get("port"), said.get("token")
    if type(port) is not int or not 0 < port < 65536 or not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32,}", token):
        port, token = port if type(port) is int and 0 < port < 65536 else PORT, randomness.token_hex(24)
        secrets.write(KEY, {**said, "version": 1, "port": port, "token": token})
    return port, token


def text(game):
    """What the file of this game says."""
    port, token = access()
    data = "".join(f'        "{part}" "1"\n' for part in GAMES[game][4])
    return (f'{OURS}\n{{\n    "uri" "http://127.0.0.1:{port}/"\n    "timeout" "5.0"\n    "buffer" "0.1"\n    "throttle" "0.1"\n    "heartbeat" "5.0"\n'
            f'    "auth"\n    {{\n        "token" "{token}"\n    }}\n    "data"\n    {{\n{data}    }}\n}}\n')


def roots():
    """Folders where Steam itself may be."""
    if sys.platform == "win32":
        import winreg
        found = []
        for key in (r"SOFTWARE\WOW6432Node\Valve\Steam", r"SOFTWARE\Valve\Steam"):
            with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as opened:
                found.append(Path(str(winreg.QueryValueEx(opened, "InstallPath")[0])))
        return found
    return [Path.home() / there for there in (".steam/steam", ".steam/root", ".local/share/Steam",
                                              ".var/app/com.valvesoftware.Steam/.local/share/Steam", "snap/steam/common/.local/share/Steam")]


def _values(path, key):
    """All values of this key in a file of Steam, which has lines like  "path"  "D:\\\\Games". [] if it can't be read."""
    try:
        with open(path, "rb") as file:
            found = file.read(LARGEST).decode("utf-8", "replace")
    except OSError:
        return []
    return [re.sub(r"\\(.)", r"\1", value) for value in re.findall(rf'"{key}"[ \t]+"((?:[^"\\\r\n]|\\.)*)"', found, re.I)]


def folder(game):
    """The folder where the file of this game belongs, or None if the game is not found."""
    _, app, needed, below, _ = GAMES[game]
    for root in roots():
        for library in [root, *map(Path, _values(root / "steamapps/libraryfolders.vdf", "path"))]:
            for name in _values(library / f"steamapps/appmanifest_{app}.acf", "installdir")[:1]:
                if name in ("", ".", "..") or set(name) & set('/\\:\0') or not library.is_absolute():  # one folder inside "common", and nothing else
                    continue
                there = library / "steamapps/common" / name / needed
                with contextlib.suppress(OSError, ValueError):
                    if there.is_dir():
                        return there / below
    return None


def _read(path):
    """What a file holds, None if there is none, "" if it can't be told."""
    try:
        if path.is_symlink() or not path.is_file():
            return "" if os.path.lexists(path) else None
        with open(path, "rb") as file:
            return file.read(LARGEST).decode("utf-8", "replace")
    except OSError:
        return ""


def _ours(found):
    return found is not None and found.startswith(OURS)


def state(game):
    """{"name", "path": where the file goes, "" if the game is not found, "text": what it holds, "below": where that is inside the game's folder,
    "file": "none", "written", "old" (ours, with other contents) or "foreign"}"""
    name, _, needed, below, _ = GAMES[game]
    there, wanted = folder(game), text(game)
    found = _read(there / NAME) if there else None
    file = "none" if found is None else "written" if found == wanted else "old" if _ours(found) else "foreign"
    return {"name": name, "path": str(there / NAME) if there else "", "text": wanted, "below": "/".join(filter(None, (needed, below, NAME))), "file": file}


def write(game):
    """Write the file of this game. Raises ValueError with the reason, or OSError."""
    there = folder(game)
    if not there:
        raise ValueError(f"{GAMES[game][0]} was not found")
    path = there / NAME
    found = _read(path)
    if found is not None and not _ours(found):
        raise ValueError(f"{path} is not a file of this app, so it stays as it is")
    there.mkdir(exist_ok=True)
    temp = there / f"v4lighting.{os.getpid()}.tmp"  # no name that a game reads
    temp.unlink(missing_ok=True)
    try:
        with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", newline="\n") as file:  # the token is for this user
            file.write(text(game))
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    said = secrets.read(KEY)
    secrets.write(KEY, {**said, "files": {**(said.get("files") or {}), game: str(path)}})


def remove(game):
    """Take the file away again, also from where it was written before. Only a file of this app. Raises OSError."""
    said = secrets.read(KEY)
    files = dict(said.get("files") or {})
    there = folder(game)
    for path in filter(None, (files.pop(game, None), there and there / NAME)):
        path = Path(path)
        if path.name == NAME and _ours(_read(path)):
            path.unlink(missing_ok=True)
    if said:
        secrets.write(KEY, {**said, "files": files})


def remove_all():
    """For uninstalling: every file that was written. It looks nowhere else."""
    for path in (secrets.read(KEY).get("files") or {}).values():
        with contextlib.suppress(OSError, TypeError):
            if Path(path).name == NAME and _ours(_read(Path(path))):
                Path(path).unlink()
