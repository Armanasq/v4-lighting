"""Private files of the user: pairing keys, tokens and the list of smart lights.

They live outside the app's folder, which people copy, share and commit, and only the user may read them.
Windows protects LOCALAPPDATA in the same way by itself.
"""
import json
import os
import sys
from contextlib import suppress
from pathlib import Path


def folder():
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "V4 Lighting"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "v4-lighting"


def read(name):
    """The object saved under this name. {} if there is none or it is damaged."""
    try:
        with open(folder() / name, encoding="utf-8") as file:
            if os.name == "posix" and os.fstat(file.fileno()).st_mode & 0o077:
                os.fchmod(file.fileno(), 0o600)  # loosened by a copy or a backup
            data = json.load(file)
    except (OSError, ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def _keep(name, data):
    """Move the file aside if read() finds nothing in it, or if another version of the app wrote it: `data` was made without what it holds."""
    path = folder() / name
    try:
        old = json.loads(path.read_bytes())
        lost = not isinstance(old, dict) or bool(old) and old.get("version") != data.get("version")
    except FileNotFoundError:
        return
    except (OSError, ValueError, RecursionError):
        lost = True
    if lost:
        with suppress(OSError):
            path.chmod(0o600)
            path.replace(path.with_name(f"{name}.broken.{path.stat().st_mtime_ns}"))


def write(name, data):
    """Replace the file in one step. It is never readable by others, not even for a moment. One that is damaged stays as `name`.broken.<time>."""
    folder().mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder() / name
    temp = path.with_name(f"{name}.{os.getpid()}.tmp")
    temp.unlink(missing_ok=True)
    try:
        with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as file:
            json.dump(data, file, indent=1)
            file.flush()
            os.fsync(file.fileno())
        _keep(name, data)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def stamp(name):
    """Changes whenever the file does."""
    try:
        return (folder() / name).stat().st_mtime_ns
    except OSError:
        return None
