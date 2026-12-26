#!/usr/bin/env python3
"""The notes of a release: the part of CHANGELOG.md for its version.

    python packaging/release_notes.py v1.2.3

The part is followed by which file to take and how to check it. It fails if the tag is not the version in v4/__init__.py, or if the change
log has no dated part for it with something in it. A pre-release (1.2.0-rc.1) takes the part of 1.2.0, which need not be dated yet.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from v4 import __version__  # noqa: E402


REPOSITORY = "https://github.com/Armanasq/v4-lighting"


def notes(tag, version, changelog):
    if tag != f"v{version}":
        raise ValueError(f"The tag is {tag}, but v4/__init__.py says {version}")
    base, early = version.split("-")[0], "-" in version
    dated = r"[^\n]*" if early else r"\d{4}-\d{2}-\d{2}[^\n]*"
    found = re.search(rf"^## \[{re.escape(base)}\] - {dated}\n(.*?)(?=^## |^\[[^\]]+\]: |\Z)", changelog, re.M | re.S)
    if not found or not found[1].strip():
        raise ValueError(f"CHANGELOG.md needs a part '## [{base}] - {'...' if early else 'YYYY-MM-DD'}' that says what is in this version")
    return found[1].strip() + "\n"


def downloads(version):
    """What every release page says under the changes."""
    guide = f"{REPOSITORY}/blob/v{version}/docs"
    return f"""
## Downloads

| System | File |
|---|---|
| Windows 10 and 11, 64-bit | `v4-lighting-{version}-windows-x64-setup.exe`, or `...-portable.zip` without installing. [How]({guide}/INSTALL_WINDOWS.md) |
| Ubuntu 22.04, 64-bit | `v4-lighting_{version.replace('-', '.')}-1_amd64.deb`. [How]({guide}/INSTALL_LINUX.md) |
| Other Linux | `v4-lighting-{version}.tar.gz`. [How]({guide}/INSTALL_LINUX.md) |

**Check a download:** each file's SHA-256 is in `SHA256SUMS`. Linux: `sha256sum -c SHA256SUMS --ignore-missing`. Windows PowerShell:
`Get-FileHash <file>` shows it.

The Windows files are not signed yet, so SmartScreen may warn: **More info**, then **Run anyway**, after you have checked the file.
"""


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        print(notes(sys.argv[1], __version__, (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")) + downloads(__version__), end="")
    except ValueError as error:
        sys.exit(str(error))
