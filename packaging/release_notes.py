#!/usr/bin/env python3
"""The notes of a release: the part of CHANGELOG.md for its version.

    python packaging/release_notes.py v1.2.3

Before it stand the disclaimer and which file to take, and after it how to check that file. It fails if the tag is not the version in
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
    at = f"{REPOSITORY}/blob/v{version}"
    pictures = [f"![The {name} page]({REPOSITORY}/raw/v{version}/docs/images/screenshot-{file}.jpg)" for name, file in (("Desk", "desk"), ("Room", "room"), ("Profiles", "looks"))]
    return f"""**One picture of light over your keyboard, mousepad, mouse and light strips, on Windows and Linux.**

> [!WARNING]
> **Use it at your own risk.** The makers of your hardware have not checked or approved this app, and a wrong message can damage a device for
> good. Most drivers have only met simulated devices: see [which hardware was tried]({at}/README.md#supported-hardware). It comes without any
> warranty. Flashing light can be a danger to some people. Read the [disclaimer]({at}/docs/SAFETY.md#disclaimer) first.

| Desk | Room | Profiles |
|---|---|---|
| {" | ".join(pictures)} |

"""


def downloads(version):
    """What every release page says before the changes."""
    guide, files = f"{REPOSITORY}/blob/v{version}/docs", f"{REPOSITORY}/releases/download/v{version}"

    def link(file):
        return f"[`{file}`]({files}/{file})"
    rows = [("**Windows** 10 and 11", f"v4-lighting-{version}-windows-x64-setup.exe", "WINDOWS"),
            ("Windows, without installing", f"v4-lighting-{version}-windows-x64-portable.zip", "WINDOWS"),
            ("**Ubuntu** 22.04, **Debian** 12, or newer", f"v4-lighting_{version.replace('-', '.')}-1_amd64.deb", "LINUX"),
            ("**Fedora**, **openSUSE** Tumbleweed", f"v4-lighting-{version.replace('-', '.')}-1.x86_64.rpm", "LINUX"),
            ("**Arch Linux**", f"v4-lighting-{version.replace('-', '')}-1-x86_64.pkg.tar.xz", "LINUX"),
            ("Other Linux, from source", f"v4-lighting-{version}.tar.gz", "LINUX")]
    table = "\n".join(f"| {system} | {link(file)} | [How to install]({guide}/INSTALL_{kind}.md) |" for system, file, kind in rows)
    return f"""## Downloads

| System | File | Guide |
|---|---|---|
{table}

All are for 64-bit Intel and AMD computers. The Windows files are not signed yet, so SmartScreen may warn: check the file as shown at the end of
this page, then choose **More info** and **Run anyway**.

## What is new

"""


def ending(version):
    """What every release page says last."""
    return f"""
## Check your download

The SHA-256 of each file is in [`SHA256SUMS`]({REPOSITORY}/releases/download/v{version}/SHA256SUMS).

- Linux: `sha256sum -c SHA256SUMS --ignore-missing`
- Windows PowerShell: `Get-FileHash <file>`

**Something does not work?** [Report a problem]({REPOSITORY}/issues/new/choose). All versions are in the [changelog]({REPOSITORY}/blob/main/CHANGELOG.md).
"""


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        changes = notes(sys.argv[1], __version__, (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        print(unwrapped(warning(__version__) + downloads(__version__) + changes + ending(__version__)), end="")
    except ValueError as error:
        sys.exit(str(error))
