#!/usr/bin/env python3
"""The notes of a release: the part of CHANGELOG.md for its version.

    python packaging/release_notes.py v1.2.3

Before it stands the disclaimer, and after it which file to take and how to check it. It fails if the tag is not the version in
v4/__init__.py, or if the change log has no dated part for it with something in it. A pre-release (1.2.0-rc.1) takes the part of 1.2.0, which need not be dated yet.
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


def unwrapped(text):
    """Each paragraph, quote and list entry on one line: a release page shows every end of a line as one, unlike a file in the repository."""
    return re.sub(r"(?<=[^\n|\]])\n(?:> | +)?(?![-#|>\n ]|\Z)", " ", text)


def warning(version):
    """What every release page says first, and what the app looks like."""
    return f"""> [!WARNING]
> **Use it at your own risk.** V4 Lighting sends messages to your hardware that its makers have not checked or approved. A wrong message can
> damage a device for good. Most drivers have only met simulated devices: see [which hardware was
> tried]({REPOSITORY}/blob/v{version}/README.md#supported-hardware). It comes without any warranty. Read the
> [disclaimer]({REPOSITORY}/blob/v{version}/docs/SAFETY.md#disclaimer) first, also if flashing light is a danger to you or to somebody near you.

![The Desk page of the app]({REPOSITORY}/raw/v{version}/docs/images/screenshot-desk.jpg)

"""


def downloads(version):
    """What every release page says under the changes."""
    guide = f"{REPOSITORY}/blob/v{version}/docs"
    return f"""
## Downloads

| System | File |
|---|---|
| Windows 10 and 11, 64-bit | `v4-lighting-{version}-windows-x64-setup.exe`, or `...-portable.zip` without installing. [How]({guide}/INSTALL_WINDOWS.md) |
| Ubuntu 22.04 or newer, Debian 12 or newer | `v4-lighting_{version.replace('-', '.')}-1_amd64.deb`. [How]({guide}/INSTALL_LINUX.md) |
| Fedora, openSUSE Tumbleweed | `v4-lighting-{version.replace('-', '.')}-1.x86_64.rpm`. [How]({guide}/INSTALL_LINUX.md) |
| Arch Linux | `v4-lighting-{version.replace('-', '')}-1-x86_64.pkg.tar.xz`. [How]({guide}/INSTALL_LINUX.md) |
| Other Linux | `v4-lighting-{version}.tar.gz`, the source. [How]({guide}/INSTALL_LINUX.md) |

All are for 64-bit Intel and AMD computers. The Linux packages were installed and removed on clean copies of these systems; with real devices,
only Ubuntu 22.04 was used.

**Check a download:** each file's SHA-256 is in `SHA256SUMS`. Linux: `sha256sum -c SHA256SUMS --ignore-missing`. Windows PowerShell:
`Get-FileHash <file>` shows it.

The Windows files are not signed yet, so SmartScreen may warn: **More info**, then **Run anyway**, after you have checked the file.
"""


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        changes = notes(sys.argv[1], __version__, (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        print(unwrapped(warning(__version__) + changes + downloads(__version__)), end="")
    except ValueError as error:
        sys.exit(str(error))
