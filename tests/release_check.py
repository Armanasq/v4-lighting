#!/usr/bin/env python3
"""The release: the notes come from the change log's part for the version, a wrong tag or a missing part stops it, and the one version number is
what the program and the installer say."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "packaging")]
from release_notes import downloads, ending, notes, unwrapped, warning  # noqa: E402
from v4 import __version__  # noqa: E402

LOG = "# Changelog\n\n## [Unreleased]\n\nsoon\n\n## [1.2.0] - 2027-01-02\n\n### Fixed\n\n- A thing.\n\n## [1.1.0] - 2026-12-30\n\nold\n"
assert notes("v1.2.0", "1.2.0", LOG) == "### Fixed\n\n- A thing.\n"
for tag, version in (("v1.2.1", "1.2.0"), ("1.2.0", "1.2.0"), ("v1.3.0", "1.3.0")):
    try:
        notes(tag, version, LOG)
    except ValueError:
        continue
    raise AssertionError((tag, version))
early = LOG.replace("## [1.2.0] - 2027-01-02", "## [1.2.0] - unreleased")
assert notes("v1.2.0-rc.1", "1.2.0-rc.1", early) == "### Fixed\n\n- A thing.\n", "a pre-release takes the part of its version, dated or not"
try:
    notes("v1.2.0", "1.2.0", early)
    raise AssertionError("a release with no date")
except ValueError:
    pass
assert "at your own risk" in warning("1.2.0") and "/blob/v1.2.0/docs/SAFETY.md#disclaimer" in warning("1.2.0")
page = unwrapped(warning("1.2.0") + downloads("1.2.0") + "### Added\n\n- One thing\n  goes on.\n- Two.\n" + ending("1.2.0"))
kinds = ("> ", "- ", "| ", "|-", "#", "!", "**", "All ", "The ")  # how a line of the page starts; another start is a broken sentence
assert "- One thing goes on.\n- Two.\n" in page and "[!WARNING]\n> **Use it" in page and page.count("\n> ") == 2, page  # the quote is its mark and one line
assert all(not line or line.startswith(kinds) for line in page.splitlines()), [line for line in page.splitlines() if line and not line.startswith(kinds)]
assert "\n## Disclaimer\n" in (ROOT / "docs/SAFETY.md").read_text(encoding="utf-8") and "docs/SAFETY.md#disclaimer" in (ROOT / "README.md").read_text(encoding="utf-8")[:4000]
assert "v4-lighting-1.2.0-windows-x64-setup.exe" in downloads("1.2.0") and "SHA256SUMS" in ending("1.2.0")
assert f"## [{__version__.split('-')[0]}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), "the change log has no part for this version"
said = subprocess.run([sys.executable, str(ROOT / "v4lighting.py"), "--version"], capture_output=True, text=True, check=True,
                      env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}).stdout.strip()
assert said == f"V4 Lighting {__version__}", said
print("Release check: PASS")
