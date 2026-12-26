#!/usr/bin/env python3
"""The notes of a release: the part of CHANGELOG.md for its version.

    python packaging/release_notes.py v1.2.3

It fails if the tag is not the version in v4/__init__.py, or if the change log has no dated part for it with something in it.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from v4 import __version__  # noqa: E402


def notes(tag, version, changelog):
    if tag != f"v{version}":
        raise ValueError(f"The tag is {tag}, but v4/__init__.py says {version}")
    found = re.search(rf"^## \[{re.escape(version)}\] - (\d{{4}}-\d{{2}}-\d{{2}})[^\n]*\n(.*?)(?=^## |^\[[^\]]+\]: |\Z)", changelog, re.M | re.S)
    if not found or not found[2].strip():
        raise ValueError(f"CHANGELOG.md needs a part '## [{version}] - YYYY-MM-DD' that says what is in this version")
    return found[2].strip() + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        print(notes(sys.argv[1], __version__, (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")), end="")
    except ValueError as error:
        sys.exit(str(error))
