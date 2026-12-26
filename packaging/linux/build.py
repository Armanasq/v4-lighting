#!/usr/bin/env python3
"""Builds the Linux release files of V4 Lighting from this checkout into FOLDER (default: dist): a .deb for Ubuntu 22.04 on x86_64, the source
archive and SHA256SUMS-linux.txt.

    python3 packaging/linux/build.py [--out FOLDER] [--wheels FOLDER]
    python3 packaging/linux/build.py --source-only       only the source archive, on any system

The .deb needs gcc, libc6-dev, binutils, dpkg-dev, python3-pip, python3-numpy and the libraries that Qt takes, see the package-linux job in .github/workflows/ci.yml. Qt is downloaded
from PyPI and checked against requirements-linux.lock, or taken from --wheels. It fails unless the self-test of what goes into the package
passes. Every time inside the files is SOURCE_DATE_EPOCH, else that of the last commit.

What is in the package:

    /usr/lib/v4-lighting/        the app, the light engine and USB drivers ready-built, and in qt/ a copy of Qt that only it uses
    /usr/libexec/v4-lighting/    the two programs that run as root, built and allowed by the functions of v4/system/setup-root.sh
    /usr/lib/udev/rules.d/       the rule for the lights, as that script writes it
"""
import argparse
import fnmatch
import gzip
import hashlib
import io
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from v4 import __version__  # noqa: E402
from v4.system import qt  # noqa: E402

PACKAGE, ARCHITECTURE, REVISION = "v4-lighting", "amd64", "1"
APP, LIBEXEC, DOC = f"usr/lib/{PACKAGE}", f"usr/libexec/{PACKAGE}", f"usr/share/doc/{PACKAGE}"
APPSTREAM_ID = "io.github.armanasq.v4_lighting"
HOMEPAGE = "https://github.com/Armanasq/v4-lighting"
MAINTAINER = "Arman Asgharpoor Golroudbari <60850934+Armanasq@users.noreply.github.com>"
SYSTEM_PYTHON = "/usr/bin/python3"

# What is not taken from the two wheels of Qt: tools and files for developers, and parts that the window has no use for or that need
# libraries which are in neither wheel.
LEFT_OUT = (
    "PySide6/*.pyi", "PySide6/include/*", "PySide6/typesystems/*", "PySide6/glue/*", "PySide6/scripts/*", "PySide6/doc/*",
    *(f"PySide6/{tool}" for tool in ("assistant", "designer", "linguist", "lrelease", "lupdate", "qmlformat", "qmllint", "qmlls", "svgtoqml")),
    "PySide6/Qt/libexec/*", "PySide6/Qt/metatypes/*", "PySide6/Qt/translations/*", "PySide6/Qt/mkspecs/*", "PySide6/Qt/modules/*",
    *(f"PySide6/{prefix}{part}*" for part in ("Designer", "Help", "UiTools", "Test", "QuickTest", "Sql", "PrintSupport")
      for prefix in ("Qt", "Qt/lib/libQt6")),
    "PySide6/Qt/lib/libQt6QmlLocalStorage.*", "PySide6/Qt/lib/libQt6EglF*", "PySide6/Qt/lib/libQt6WaylandCompositor.*",
    "PySide6/Qt/lib/libQt6WaylandEglCompositorHwIntegration.*",
    *(f"PySide6/Qt/plugins/{kind}/*" for kind in ("designer", "sqldrivers", "qmltooling", "printsupport", "egldeviceintegrations",
                                                  "wayland-graphics-integration-server")),
    *(f"PySide6/Qt/plugins/platforms/libq{name}.so" for name in ("eglfs", "linuxfb", "minimalegl", "vkkhrdisplay", "vnc")),
    "PySide6/Qt/plugins/platforminputcontexts/libqtvirtualkeyboardplugin.so", "PySide6/Qt/plugins/imageformats/libqpdf.so",
    *(f"PySide6/Qt/qml/{module}/*" for module in ("QtTest", "QtQml/StateMachine", "QtQuick/LocalStorage", "QtQuick/VirtualKeyboard", "QtQuick/Pdf",
                                                  "QtQuick/Scene2D", "QtQuick/Scene3D", "QtQuick/Controls/designer", "QtWayland/Compositor")),
)
# All that is taken from the large wheel of add-ons: Qt Quick 3D, which draws the Room page.
QUICK3D = (
    "PySide6/QtQuick3D.abi3.so", "PySide6/Qt/lib/libQt6Quick3D.so.6", "PySide6/Qt/lib/libQt6Quick3DRuntimeRender.so.6",
    "PySide6/Qt/lib/libQt6Quick3DUtils.so.6", "PySide6/Qt/lib/libQt6ShaderTools.so.6",
    *(f"PySide6/Qt/qml/QtQuick3D/{name}" for name in ("qmldir", "Quick3D.qmltypes", "libqquick3dplugin.so", "LightmapperOutputWindow.qml")),
)
# It draws Qt's windows the way GTK does where GTK is there, so GTK is recommended and not required.
OPTIONAL_PLUGIN = "libqgtk3.so"
# Besides what the libraries of the package need, which dpkg-shlibdeps finds. The last three are loaded by the app while it runs.
DEPENDS = (f"python3 (>= {'.'.join(map(str, qt.PYTHON[0]))})", f"python3 (<< {'.'.join(map(str, qt.PYTHON[1]))})", "python3-numpy", "udev",
           "pkexec | policykit-1", "libx11-6", "libxi6", "libglib2.0-0")
RECOMMENDS = "libglib2.0-bin", "libgtk-3-0", "libnotify-bin", "libxss1", "pulseaudio-utils"
SUGGESTS = "gnome-shell-extension-appindicator", "openrazer-meta"
DESCRIPTION = """lighting effects for keyboards, mice and other RGB devices
 V4 Lighting treats the keys, the mousepad, the mouse and the light strips of a
 desk as points of one picture: it knows where each light is, and an effect moves
 across all of them at its real speed.
 .
 It drives many USB devices with drivers of its own, devices that follow the HID
 LampArray standard, network and Bluetooth lights, and works with OpenRazer
 where that is installed. A list of looks can be changed in layers, with a look
 of its own for each program."""
# The parts of setup-root.sh that the scripts of the package take over, so that what gets removed is not written down twice
ROOT_VARIABLES = "RULES", "MOUSE", "MOUSE_RULE", "MOUSE_COUNT", "LINK", "LINK_RULE", "LINK_COUNT", "QMK_RULES", "OPENRGB_RULES", "LEDS"
ROOT_FUNCTIONS = "fail", "reload_rules", "given", "remove_openrgb", "remove_access", "remove_mouse", "remove_link"


def run(*command, **options):
    print(">", *command, flush=True)
    return subprocess.run(command, check=True, **options)


def debian_version(version=__version__):
    """As dpkg sorts it: what comes before a release, such as 1.0.0rc1, sorts before 1.0.0 only with a "~"."""
    return re.sub(r"(?:[-.]|(?<=\d))(?=(?:alpha|beta|rc|dev|a|b)\.?\d)", "~", version) + f"-{REVISION}"


def deb_name(version=__version__):
    return f"{PACKAGE}_{debian_version(version).replace('~', '.')}_{ARCHITECTURE}.deb"  # GitHub would change a "~" in the name of a file


def epoch():
    said = os.environ.get("SOURCE_DATE_EPOCH")
    if said:
        return int(said)
    try:
        return int(subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%ct"], capture_output=True, text=True, check=True).stdout)
    except (OSError, subprocess.CalledProcessError, ValueError):
        sys.exit("Set SOURCE_DATE_EPOCH: this is not a Git checkout, so there is no date of a last commit")


def source_files(root=ROOT):
    """The files of the project, as paths with "/". Never what Git ignores: there the app keeps the user's looks when it runs from here."""
    try:
        if not (root / ".git").exists():
            raise OSError("not a checkout")
        listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                capture_output=True, check=True).stdout.decode()
        names = listed.split("\0")
    except (OSError, subprocess.CalledProcessError):  # unpacked from the source archive, where the app may have run since
        rules = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
        ignored = [".git", *(rule.strip().rstrip("/") for rule in rules if rule.strip() and not rule.startswith("#"))]
        names = [path.relative_to(root).as_posix() for path in root.rglob("*")
                 if not any(fnmatch.fnmatchcase(part, rule) for part in path.relative_to(root).parts for rule in ignored)]
    return sorted(name for name in set(names) if name and (root / name).is_file())  # a deleted file can still be listed


def source_archive(out, date):
    """The same files give the same bytes: sorted, one date, no names of users."""
    top = f"{PACKAGE}-{__version__}"
    path = out / f"{top}.tar.gz"
    with open(path, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as packed:
        with tarfile.open(fileobj=packed, mode="w", format=tarfile.GNU_FORMAT) as archive:
            for name in source_files():
                data = (ROOT / name).read_bytes()
                entry = tarfile.TarInfo(f"{top}/{name}")
                entry.size, entry.mtime, entry.uname, entry.gname = len(data), date, "root", "root"
                entry.mode = 0o755 if data.startswith(b"#!") else 0o644  # from the content: Windows keeps no such mark
                archive.addfile(entry, io.BytesIO(data))
    return path


def app_files():
    """What of the source the package installs."""
    return [name for name in source_files() if (name == "v4lighting.py" or name.startswith("v4/"))
            and not name.startswith("v4/native/prebuilt/") and not name.endswith((".dll", ".ico", ".pyc"))]


def locked_wheels():
    """{name: (version, hashes, the lines)} of Qt's wheels in requirements-linux.lock, the one place that says which are used."""
    text = (ROOT / "requirements-linux.lock").read_text(encoding="utf-8")
    found = re.finditer(r"^((?:PySide6_\w+|shiboken6))==(\S+)((?: *\\\n +--hash=sha256:[0-9a-f]{64})+)", text, re.M)
    return {one[1]: (one[2], re.findall(r"sha256:(\w{64})", one[3]), one[0]) for one in found}


def wheels(folder, work):
    """The three wheels, with their hashes checked."""
    locked = locked_wheels()
    if sorted(locked) != ["PySide6_Addons", "PySide6_Essentials", "shiboken6"]:
        sys.exit(f"requirements-linux.lock should pin Qt's three wheels, it has: {', '.join(locked)}")
    if not folder:
        folder = work / "wheels"
        folder.mkdir()
        (work / "qt.lock").write_text("".join(lines + "\n" for *_, lines in locked.values()), encoding="utf-8")
        run(sys.executable, "-m", "pip", "download", "--require-hashes", "--no-deps", "--only-binary=:all:", "--implementation", "cp",
            "--python-version", ".".join(map(str, qt.PYTHON[0])), "--abi", "abi3", "--platform", "manylinux_2_34_x86_64",
            "--dest", str(folder), "--requirement", str(work / "qt.lock"))
    found = {}
    for name, (version, hashes, _) in locked.items():
        matches = [path for path in Path(folder).glob("*.whl") if path.name.lower().startswith(f"{name.lower()}-{version}-")
                   and hashlib.sha256(path.read_bytes()).hexdigest() in hashes]
        if not matches:
            sys.exit(f"{folder} has no wheel of {name} {version} with the hash that requirements-linux.lock gives")
        found[name] = matches[0]
    return found


def taken(wheel_name, member):
    """Whether this file of one of Qt's wheels goes into the package."""
    if member.endswith("/") or not member.startswith(("PySide6/", "shiboken6/")):
        return False
    if wheel_name == "PySide6_Addons":
        return member in QUICK3D
    return not any(fnmatch.fnmatchcase(member, pattern) for pattern in LEFT_OUT)


def unpack_qt(found, qt_folder, records):
    """Qt into qt_folder, and the lists of what Qt is made of into `records`."""
    records.mkdir(parents=True, exist_ok=True)
    for name, wheel in found.items():
        with zipfile.ZipFile(wheel) as archive:
            for member in archive.namelist():
                if ".dist-info/sboms/" in member and member.endswith(".spdx") and "-tools-" not in member:
                    (records / (member.rsplit("/", 1)[1] + ".gz")).write_bytes(gzip.compress(archive.read(member), 9, mtime=0))
                elif taken(name, member):
                    target = qt_folder / member
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(member))
        absent = [member for member in QUICK3D if name == "PySide6_Addons" and not (qt_folder / member).is_file()]
        if absent:
            sys.exit(f"{wheel.name} no longer has {', '.join(absent)}: see QUICK3D in {Path(__file__).name}")


def redirect(script, places):
    """setup-root.sh with other values for some of its variables."""
    for name, value in places.items():
        script, count = re.subn(rf"(?m)^{name}=[^\s]+", lambda _: f"{name}={shlex.quote(str(value))}", script)
        if count != 1:
            raise ValueError(f"setup-root.sh sets {name} {count} times, not once")
    return script


def helper_script(script, system, work):
    """A shell script that builds the two programs for root, and writes their polkit rules, into `work` instead of the system: the text of
    setup-root.sh with its own functions called in place of its main."""
    places = {"MOUSE": work / "helpers/mouse-light", "LINK": work / "helpers/light-link", "MOUSE_COUNT": work / "count",
              "MOUSE_RULE": work / "policies/v4lighting.package.mouse.policy", "LINK_RULE": work / "policies/v4lighting.package.link.policy"}
    if not script.endswith('\nmain "$@"\n'):
        raise ValueError('setup-root.sh no longer ends with main "$@"')
    calls = "".join(f"allow_{job} {shlex.quote(str(system))}\n" for job in ("mouse", "link"))
    return redirect(script, places).removesuffix('main "$@"\n') + calls


def package_policy(text, built):
    """A polkit rule as allow_program() wrote it, for the package's program. Its action has a name of its own, so that the rules of a copy
    that runs from its own folder, for its own programs, stay as they are."""
    text = text.replace(f"{built}/", f"/{LIBEXEC}/").replace('<action id="v4lighting.', '<action id="v4lighting.package.')
    text, count = re.subn(r"<!-- Installed by V4 Lighting\..*?-->", f"<!-- Part of the package {PACKAGE} -->", text)
    if count != 1 or str(built) in text:
        raise ValueError("The polkit rule of setup-root.sh looks different from what build.py knows")
    return text


def shell_parts(script, names):
    """The lines of a shell script that set these variables and define these functions."""
    parts = []
    for name in names:
        found = (re.search(rf"(?m)^{name}\(\) \{{.*\}}[^\n]*$", script)              # a function on one line
                 or re.search(rf"(?ms)^{name}\(\) \{{[^\n]*\n.*?^\}}$", script)    # one on more
                 or re.search(rf"(?m)^{name}='[^']*'", script)                     # a list in quotes
                 or re.search(rf"(?m)^{name}=[^'\s]+", script))
        if not found:
            raise ValueError(f"setup-root.sh has no {name}")
        parts.append(found[0])
    return "\n".join(parts) + "\n"


def maintainer_script(name, script):
    """postinst, prerm or postrm, with the parts of setup-root.sh that it asks for."""
    text = (HERE / name).read_text(encoding="utf-8")
    return text.replace("# @SETUP-ROOT@\n", shell_parts(script, (*ROOT_VARIABLES, *ROOT_FUNCTIONS)))


def filled(text, date):
    day = datetime.fromtimestamp(date, timezone.utc)
    return text.replace("@VERSION@", __version__).replace("@DATE@", day.strftime("%Y-%m-%d"))


def debian_changelog(date):
    when = datetime.fromtimestamp(date, timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    return (f"{PACKAGE} ({debian_version()}) jammy; urgency=medium\n\n"
            f"  * V4 Lighting {__version__}, packaged for Ubuntu 22.04. What changed is in changelog.gz.\n\n"
            f" -- {MAINTAINER}  {when}\n")


def copyright_file():
    """Debian's form, with the texts of the licenses of what is inside taken from where the project keeps them."""
    def block(path):
        return "\n".join(f" {line}".rstrip() if line.strip() else " ." for line in (ROOT / path).read_text(encoding="utf-8").strip().splitlines())
    text = (HERE / "copyright").read_text(encoding="utf-8")
    for mark, path in (("@ISC@", "v4/window/icons/LICENSE"), ("@OFL@", "v4/window/fonts/OFL.txt"), ("@MIT@", "v4/devices/network/NOTICES"),
                       ("@ICU@", "packaging/linux/ICU-LICENSE")):
        text = text.replace(f" {mark}", block(path))
    return text


def control(depends, size):
    return (f"Package: {PACKAGE}\nVersion: {debian_version()}\nArchitecture: {ARCHITECTURE}\nMaintainer: {MAINTAINER}\n"
            f"Installed-Size: {size}\nDepends: {', '.join(depends)}\nRecommends: {', '.join(RECOMMENDS)}\nSuggests: {', '.join(SUGGESTS)}\n"
            f"Section: utils\nPriority: optional\nHomepage: {HOMEPAGE}\nDescription: {DESCRIPTION}\n")


def merged(shlibs):
    """DEPENDS and what dpkg-shlibdeps found, each package once. Of the two, the one with a version says more."""
    found = {}
    for one in [*DEPENDS, *filter(None, (part.strip() for part in shlibs.split(",")))]:
        name = one.split(" (")[0]
        if name == "python3":
            found[one] = one  # it has a lower and an upper limit
        elif name not in found or "(" in one:
            found[name] = one
    return list(found.values())


def put(stage, name, content, executable=False):
    path = stage / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode())
    if executable:
        path.chmod(0o755)
    return path


def elf(path):
    with open(path, "rb") as file:
        return file.read(4) == b"\x7fELF"


def compile_drivers(app, work):
    """The engine and every driver, built from the staged sources by the app's own functions, under the names that it looks for."""
    code = ("from v4.system import setup\nfrom v4.engine import native, room_light\n"
            "built = [setup.build_driver(name) for name in setup.drivers()]\n"
            "built += [native.build(), native.build(sources=room_light.SOURCES)]\n"
            "print(*built, sep='\\n')\n")
    environment = {**os.environ, "XDG_CACHE_HOME": str(work / "cache"), "PYTHONDONTWRITEBYTECODE": "1"}
    said = run(SYSTEM_PYTHON, "-c", code, cwd=app, env=environment, capture_output=True, text=True).stdout
    for built in map(Path, said.split()):
        put(app, f"v4/native/prebuilt/{built.name}", built.read_bytes())


def build_helpers(stage, work):
    script = (ROOT / "v4/system/setup-root.sh").read_text(encoding="utf-8")
    put(work, "helpers.sh", helper_script(script, stage / APP / "v4/system", work))
    run("sh", str(work / "helpers.sh"))
    for name in ("mouse-light", "light-link"):
        put(stage, f"{LIBEXEC}/{name}", (work / "helpers" / name).read_bytes(), executable=True)
        put(stage, f"{LIBEXEC}/{name}.source", (work / "helpers" / f"{name}.source").read_bytes())
    for policy in sorted((work / "policies").glob("*.policy")):
        put(stage, f"usr/share/polkit-1/actions/{policy.name}", package_policy(policy.read_text(encoding="utf-8"), work / "helpers"))
    rule = run("sh", str(ROOT / "v4/system/setup-root.sh"), "--rule", "access", capture_output=True, text=True).stdout
    put(stage, "usr/lib/udev/rules.d/70-v4-lighting.rules", f"# Part of the package {PACKAGE}.\n" + rule.partition("\n")[2])


def add_texts(stage, date):
    """The menu entry, icons, man page and what Debian wants beside them."""
    put(stage, f"usr/bin/{PACKAGE}", f'#!/bin/sh\nexec {SYSTEM_PYTHON} /{APP}/v4lighting.py "$@"\n', executable=True)
    put(stage, f"usr/share/applications/{PACKAGE}.desktop", (HERE / f"{PACKAGE}.desktop").read_bytes())
    put(stage, f"usr/share/metainfo/{APPSTREAM_ID}.metainfo.xml", filled((HERE / f"{APPSTREAM_ID}.metainfo.xml").read_text(encoding="utf-8"), date))
    for folder, source in (("scalable", "icon.svg"), ("256x256", "icon.png"),
                           *((f"{size}x{size}", "icon-small.svg") for size in (16, 22, 24))):
        put(stage, f"usr/share/icons/hicolor/{folder}/apps/{PACKAGE}{Path(source).suffix}", (ROOT / "v4/assets" / source).read_bytes())
    for name, text in ((f"usr/share/man/man1/{PACKAGE}.1.gz", filled((HERE / f"{PACKAGE}.1").read_text(encoding="utf-8"), date)),
                       (f"{DOC}/changelog.Debian.gz", debian_changelog(date)),
                       (f"{DOC}/changelog.gz", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))):
        put(stage, name, gzip.compress(text.encode(), 9, mtime=0))
    put(stage, f"{DOC}/copyright", copyright_file())
    for name in ("THIRD-PARTY-NOTICES.md", "docs/INSTALL_LINUX.md"):
        put(stage, f"{DOC}/{Path(name).name}", (ROOT / name).read_bytes())
    put(stage, f"usr/share/lintian/overrides/{PACKAGE}", (HERE / "lintian-overrides").read_bytes())


def self_test(app):
    """Of what goes into the package, as the package runs it: every module, library, driver and page of the window."""
    environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    environment.pop("PYTHONPATH", None)
    run(SYSTEM_PYTHON, str(app / "v4lighting.py"), "--selftest", env=environment)
    said = run(SYSTEM_PYTHON, str(app / "v4lighting.py"), "--version", env=environment, capture_output=True, text=True).stdout.strip()
    if said != f"V4 Lighting {__version__}":
        sys.exit(f"The packaged app says it is {said!r}")


def shared_libraries(stage, work):
    """The packages that the compiled files of the package need, as Debian's own tool finds them."""
    qt_folder = stage / APP / "qt"
    files = [path.relative_to(work) for path in sorted(stage.rglob("*")) if path.is_file() and path.name != OPTIONAL_PLUGIN and elf(path)]
    put(work, "debian/control", f"Source: {PACKAGE}\n\nPackage: {PACKAGE}\nArchitecture: {ARCHITECTURE}\n")
    libraries = [f"-l{qt_folder / name}" for name in ("PySide6/Qt/lib", "PySide6", "shiboken6")]
    said = run("dpkg-shlibdeps", "-O", "--ignore-missing-info", *libraries, *map(str, files), cwd=work, capture_output=True, text=True).stdout
    found = re.search(r"^shlibs:Depends=(.*)$", said, re.M)
    if not found:
        sys.exit("dpkg-shlibdeps named no libraries")
    return found[1]


def build_deb(out, work, found, date):
    stage = work / "debian" / PACKAGE  # where dpkg-shlibdeps looks for the files of this package
    app = stage / APP
    for name in app_files():
        data = (ROOT / name).read_bytes()
        put(app, name, data, executable=data.startswith(b"#!"))
    unpack_qt(found, app / "qt", stage / DOC / "qt-records")
    compile_drivers(app, work)
    build_helpers(stage, work)
    add_texts(stage, date)
    self_test(app)
    for folder in list(stage.rglob("__pycache__")):
        shutil.rmtree(folder)
    for path in sorted(stage.rglob("*")):
        if path.is_file() and elf(path):
            run("strip", "--strip-unneeded", str(path))
    depends = merged(shared_libraries(stage, work))

    size = sum((path.stat().st_size + 1023) // 1024 if path.is_file() else 1 for path in stage.rglob("*"))
    sums = "".join(f"{hashlib.md5(path.read_bytes()).hexdigest()}  {path.relative_to(stage).as_posix()}\n"
                   for path in sorted(stage.rglob("*")) if path.is_file())
    put(stage, "DEBIAN/control", control(depends, size))
    put(stage, "DEBIAN/md5sums", sums)
    script = (ROOT / "v4/system/setup-root.sh").read_text(encoding="utf-8")
    for name in ("postinst", "prerm", "postrm"):
        put(stage, f"DEBIAN/{name}", maintainer_script(name, script), executable=True)
        run("sh", "-n", str(stage / "DEBIAN" / name))
    for path in [stage, *stage.rglob("*")]:  # whatever the umask of who builds, or the source tree, says
        runs = path.is_dir() or path.stat().st_mode & 0o100 and ".so" not in path.name
        path.chmod(0o755 if runs else 0o644)
    for path in [*sorted(stage.rglob("*"), reverse=True), stage]:
        os.utime(path, (date, date))
    deb = out / deb_name()
    run("dpkg-deb", "--build", "--root-owner-group", "-Zxz", str(stage), str(deb), env={**os.environ, "SOURCE_DATE_EPOCH": str(date)})
    return deb


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--wheels", type=Path, help="Qt's wheels, downloaded before")
    parser.add_argument("--source-only", action="store_true")
    args = parser.parse_args()
    if not args.source_only and (sys.platform != "linux" or os.uname().machine != "x86_64" or not shutil.which("dpkg-deb")):
        sys.exit("The .deb is built on x86_64 Linux with dpkg. --source-only makes the source archive on any system")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    date = epoch()
    os.umask(0o022)
    made = [source_archive(out, date)]
    if not args.source_only:
        work = out / "work-linux"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        made.insert(0, build_deb(out, work, wheels(args.wheels and args.wheels.resolve(), work), date))
    sums = "".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in made)
    (out / "SHA256SUMS-linux.txt").write_text(sums, encoding="utf-8", newline="\n")
    print(sums, end="")


if __name__ == "__main__":
    main()
