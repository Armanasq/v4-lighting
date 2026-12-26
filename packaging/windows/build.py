#!/usr/bin/env python3
"""Build the Windows packages of V4 Lighting from this checkout.

    python -m pip install --require-hashes -r requirements-windows.lock -r packaging/windows/requirements-build.lock
    python packaging/windows/build.py [--out FOLDER] [--installer]

It makes the program with PyInstaller, runs its self-test, and writes a portable zip, with Inno Setup also the installer, the list of what is
inside (CycloneDX) and their checksums into FOLDER (default: dist). --installer: fail if Inno Setup is not there, as a release needs it.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from v4 import __version__  # noqa: E402

VERSION_RESOURCE = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={four}, prodvers={four}, OS=0x40004, fileType=0x1),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Arman Asgharpoor Golroudbari'), StringStruct('FileDescription', 'V4 Lighting'),
      StringStruct('FileVersion', '{version}'), StringStruct('ProductName', 'V4 Lighting'), StringStruct('ProductVersion', '{version}'),
      StringStruct('LegalCopyright', 'GPL-3.0-or-later')])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""


def icon(path):
    """The committed icon with all its sizes, drawn by packaging/screenshots.py."""
    shutil.copyfile(ROOT / "v4/assets/icon.ico", path)


def packed_in():
    """The packages of others that the program carries."""
    names = re.findall(r"^([\w.-]+)==", (ROOT / "requirements-windows.lock").read_text(encoding="utf-8"), re.M)  # with what they need
    for name in [*names, "pyinstaller"]:  # pyinstaller: its start program is the .exe
        try:
            yield importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            sys.exit(f"{name} is not installed, so it can't be packed in")


def bill(path):
    """The list of what is inside, in the CycloneDX format, so that others can check it against known faults."""
    parts = [{"type": "library", "name": name, "version": version, "purl": f"pkg:{kind}/{name}@{version}"} for kind, name, version in
             [("generic", "cpython", sys.version.split()[0]), *(("pypi", d.metadata["Name"].lower(), d.version) for d in packed_in())]]
    path.write_text(json.dumps({"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
                                "metadata": {"component": {"type": "application", "name": "v4-lighting", "version": __version__,
                                                           "licenses": [{"license": {"id": "GPL-3.0-or-later"}}]}},
                                "components": parts}, indent=1) + "\n", encoding="utf-8", newline="\n")


def licenses(folder):
    """The license texts of everything that is packed in, as their licenses ask for."""
    folder.mkdir(parents=True, exist_ok=True)
    for found in packed_in():
        texts = [file for file in found.files or () if any(word in file.name.upper() for word in ("LICENSE", "LICENCE", "COPYING", "NOTICE"))]
        said = found.metadata.get("License-Expression") or found.metadata.get("License") or ""
        out = [f"{found.metadata['Name']} {found.version}", said.strip(), found.metadata.get("Home-page") or ""]
        out += [f"\n----- {file} -----\n{file.locate().read_text(encoding='utf-8', errors='replace')}" for file in texts
                if Path(file.locate()).is_file() and file.suffix not in (".py", ".pyc")]
        (folder / f"{found.metadata['Name']}.txt").write_text("\n".join(out), encoding="utf-8")
    python = Path(sysconfig.get_paths()["data"]) / "LICENSE.txt"
    python = python if python.is_file() else Path(sys.base_prefix) / "LICENSE.txt"
    if python.is_file():
        shutil.copyfile(python, folder / "Python.txt")
    shutil.copyfile(ROOT / "THIRD-PARTY-NOTICES.md", folder / "THIRD-PARTY-NOTICES.md")


def compiler():
    found = os.environ.get("ISCC") or shutil.which("iscc")
    roots = [Path(os.environ.get(name, "")) for name in ("ProgramFiles(x86)", "ProgramFiles")] + [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs"]
    places = [root / f"Inno Setup {major}/ISCC.exe" for major in (7, 6) for root in roots]
    return found or next((str(path) for path in places if path.is_file()), "")


def run(*command, **options):
    print(">", *command, flush=True)
    subprocess.run(command, check=True, **options)


def smoke(packed, work):
    """Run the built program the ways it runs itself: a command, the helper process of the network lights, and the window. The lock of the
    service is held meanwhile, so a service that the window starts ends at once and no device is touched."""
    name, data = f"build-{os.getpid()}", work / "smoke"
    data.mkdir()
    environment = {**os.environ, "V4_INSTANCE": name, "V4_DATA": str(data), "V4_SHARED": str(data), "QT_QPA_PLATFORM": "offscreen",
                   "LOCALAPPDATA": str(data)}
    os.environ["V4_INSTANCE"] = name  # before ipc is imported, which names its locks by it
    from v4.core import ipc
    lock = ipc.single_instance("Controller")
    cli = str(packed / "v4lighting-cli.exe")
    said = subprocess.run([cli, "--version"], env=environment, capture_output=True, text=True, timeout=120, check=True).stdout.strip()
    helper = subprocess.run([cli, "--helper", "v4.devices.network"], input="{}", env=environment, capture_output=True, text=True, timeout=120,
                            check=True).stdout.strip()
    if not lock or said != f"V4 Lighting {__version__}" or not helper.startswith("{"):
        sys.exit(f"The built program answered {said!r} and {helper!r}")
    with open(data / "window.txt", "w", encoding="utf-8") as errors:
        window = subprocess.Popen([cli], env=environment, stdout=errors, stderr=errors)
        try:
            window.wait(timeout=25)
        except subprocess.TimeoutExpired:
            pass
        ended = window.poll()
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(window.pid)], capture_output=True, check=False)  # ours, with what it started
        window.wait(timeout=30)
    text = (data / "window.txt").read_text(encoding="utf-8", errors="replace")
    if ended is not None or "Traceback" in text:
        sys.exit(f"The window of the built program failed (exit code {ended}):\n{text[-3000:]}")
    print(f"ok    {said}: a command, the helper process and the window run")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--installer", action="store_true")
    args = parser.parse_args()
    if sys.platform != "win32":
        sys.exit("The Windows packages are built on Windows")
    out = args.out.resolve()
    work, packed = out / "work", out / "V4 Lighting"
    for old in (work, packed):
        shutil.rmtree(old, ignore_errors=True)
    work.mkdir(parents=True)
    icon(work / "icon.ico")
    numbers = ([int(part) for part in __version__.split("-")[0].split(".")] + [0])[:4]
    (work / "version.txt").write_text(VERSION_RESOURCE.format(four=tuple(numbers[:4]), version=__version__), encoding="utf-8")
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "V4_BUILD": str(work)}
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", str(out), "--workpath", str(work / "pyinstaller"),
        str(HERE / "v4lighting.spec"), env=environment)
    licenses(packed / "licenses")
    run(str(packed / "v4lighting-cli.exe"), "--selftest", env=environment)
    smoke(packed, work)
    name = f"v4-lighting-{__version__}-windows-x64"
    made = [Path(shutil.make_archive(str(out / f"{name}-portable"), "zip", out, "V4 Lighting"))]
    iscc = compiler()
    if iscc:
        run(iscc, "/Qp", f"/DVersion={__version__}", f"/DNumbers={'.'.join(map(str, numbers[:4]))}", f"/DDist={packed}", f"/DOut={out}", f"/DIcon={work / 'icon.ico'}", str(HERE / "installer.iss"))
        made.append(out / f"{name}-setup.exe")
    elif args.installer:
        sys.exit("Inno Setup was not found, so there is no installer. Set ISCC to its ISCC.exe")
    else:
        print("Inno Setup was not found: no installer, only the portable zip")
    made.append(out / f"{name}.cdx.json")
    bill(made[-1])
    sums = "".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in made)
    (out / "SHA256SUMS-windows.txt").write_text(sums, encoding="utf-8", newline="\n")
    print(sums, end="")


if __name__ == "__main__":
    main()
