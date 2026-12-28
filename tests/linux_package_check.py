#!/usr/bin/env python3
"""Checks what of the Linux package (packaging/linux) can be checked without Linux. The package itself is built, installed and removed in CI.

    python tests/linux_package_check.py

  version   what dpkg sorts by: a release candidate before its release, and no "~" in the name of the file
  qt        the wheels in requirements-linux.lock are the ones that the app downloads itself, and only what the window needs is taken of them
  drivers   every driver that a device or a backend asks for is built into the package
  root      setup-root.sh builds the two programs into a folder of the build, their polkit rules allow the package's copies, and the app
            sees those as installed. The package's scripts run on a made-up system and leave the count of writes to the mouse
  texts     the man page names every option, the menu entry and the software centre entry are complete, the license file has every text
  others    the .rpm and the package for Arch are made of the same files, without those that only Debian knows, and their scripts run the .deb's
            with the words that dpkg would say. packaging/linux/try_package.sh installs all three, in CI
  source    the archive holds no file of the user, and the same files give the same bytes
"""
import importlib.util
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from v4 import __version__  # noqa: E402
from v4.devices.products import families  # noqa: E402
from v4.system import qt, setup  # noqa: E402

spec = importlib.util.spec_from_file_location("linux_build", ROOT / "packaging/linux/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

WORK = Path(tempfile.mkdtemp(prefix="v4-package-"))
SCRIPT = (ROOT / "v4/system/setup-root.sh").read_text(encoding="utf-8")
bad = []


def check(name, ok, detail=""):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}")


def shell():
    """A POSIX shell: on Windows the one that comes with Git."""
    if sys.platform != "win32":
        return "/bin/sh"
    git = shutil.which("git")
    found = [Path(git).parents[1] / place for place in ("usr/bin/sh.exe", "bin/sh.exe")] if git else []
    return next((str(path) for path in found if path.is_file()), shutil.which("sh"))


def version():
    pairs = {given: build.debian_version(given) for given in ("0.1.0", "1.2.0rc1", "1.2.0-rc2", "2.0.0.dev3", "1.0.0b1", "0.1.0-rc.1")}
    check("version", pairs == {"0.1.0": "0.1.0-1", "1.2.0rc1": "1.2.0~rc1-1", "1.2.0-rc2": "1.2.0~rc2-1", "2.0.0.dev3": "2.0.0~dev3-1",
                              "1.0.0b1": "1.0.0~b1-1", "0.1.0-rc.1": "0.1.0~rc.1-1"} and "~" not in build.deb_name("1.2.0rc1"), f"{pairs['1.2.0rc1']}, {build.deb_name()}")


def qt_parts():
    locked = build.locked_wheels()
    wheels = sorted(locked)
    own = {digest for _, digest, _ in qt.PACKAGES["x86_64"][1]}
    check("qt", wheels == ["PySide6_Addons", "PySide6_Essentials", "shiboken6"] and {version for version, *_ in locked.values()} == {qt.VERSION}
          and own <= {digest for _, hashes, _ in locked.values() for digest in hashes}, f"version {qt.VERSION}: {', '.join(wheels)}")
    # what the window imports from QML, what qt.load() asks for and what the Room page draws with
    qml = {found for page in (ROOT / "v4/window/qml").glob("*.qml") for found in re.findall(r"^import (Qt[\w.]+)", page.read_text(encoding="utf-8"), re.M)}
    essential = [module for module in qml if not module.startswith("QtQuick3D")] + [f"QtQuick.{part.replace('/', '.')}" for part in qt.QML]
    left = [module for module in essential if not build.taken("PySide6_Essentials", f"PySide6/Qt/qml/{module.replace('.', '/')}/qmldir")]
    needed = ("PySide6/Qt/plugins/platforms/libqxcb.so", "PySide6/Qt/plugins/platforms/libqwayland.so", "PySide6/Qt/plugins/platforms/libqoffscreen.so",
              "PySide6/Qt/plugins/imageformats/libqsvg.so", "PySide6/Qt/lib/libQt6Quick.so.6", "PySide6/QtWidgets.abi3.so")
    left += [name for name in needed if not build.taken("PySide6_Essentials", name)]
    tools = ("PySide6/assistant", "PySide6/Qt/libexec/moc", "PySide6/include/pyside.h", "PySide6/QtCore.pyi", "PySide6/Qt/lib/libQt6Designer.so.6",
             "PySide6-1.dist-info/METADATA")
    kept = [name for name in tools if build.taken("PySide6_Essentials", name)]
    check("qt", not left and not kept and all(build.taken("PySide6_Addons", name) for name in build.QUICK3D)
          and not build.taken("PySide6_Addons", "PySide6/Qt/lib/libQt6Charts.so.6"), f"left out though needed: {left}; tools taken: {kept}")


def drivers():
    built = set(setup.drivers())
    asked = {family["native"] for family in families().values() if "native" in family and not family.get("helper")}
    asked |= {name for path in (ROOT / "v4").rglob("*.py") for name in re.findall(r'build_driver\("(\w+)"\)', path.read_text(encoding="utf-8"))}
    roots = {PurePosixPath(name).stem for name in (*setup.MOUSE_SOURCES, *setup.LINK_SOURCES, *setup.KEY_SOURCES)}
    check("drivers", asked <= built and len(built) > 30 and not built & {*roots, "engine", "music", "room_light", "hid_windows"},
          f"{len(built)} drivers; asked for and not built: {sorted(asked - built)}")


def run_shell(sh, text, name, *arguments):
    path = WORK / name
    path.write_bytes(text.encode())
    return subprocess.run([sh, str(path), *arguments], capture_output=True, text=True, errors="replace", timeout=60)


def root():
    sh = shell()
    if not sh:
        print("SKIP  root: there is no POSIX shell here")
        return
    work, fake = PurePosixPath((WORK / "build").as_posix()), WORK / "bin"
    fake.mkdir()
    # a stand-in compiler: writes what it was asked to make, so that the real allow_program() runs
    (fake / "cc").write_bytes(b'#!/bin/sh\nwhile [ $# -gt 0 ]; do [ "$1" != -o ] || { echo built > "$2"; exit 0; }; shift; done\nexit 1\n')
    (fake / "udevadm").write_bytes(b"#!/bin/sh\nexit 0\n")
    for name in ("cc", "udevadm"):
        (fake / name).chmod(0o755)
    # setup-root.sh sets PATH itself; here the stand-ins go in front
    path = f'PATH="{fake.as_posix()}:$PATH"'
    if sys.platform == "win32":
        path = f'PATH="$(cygpath -u "{fake.as_posix()}"):/usr/bin:/bin"'
    script = build.helper_script(SCRIPT, PurePosixPath((ROOT / "v4/system").as_posix()), work)
    script, count = re.subn(r"(?m)^PATH=.*$", lambda _: path, script, count=1)
    result = run_shell(sh, script, "helpers.sh")
    folder = WORK / "build"
    policies = {}
    for job, program in (("mouse", "mouse-light"), ("link", "light-link"), ("keys", "key-light")):
        written = folder / f"policies/v4lighting.package.{job}.policy"
        if not written.exists():
            check("root", False, f"no rule for {job}: {result.stderr.strip()[-500:]}")
            return
        action = xml.etree.ElementTree.fromstring(build.package_policy(written.read_text(encoding="utf-8"), work / "helpers")).find("action")
        policies[job] = action.get("id"), action.findtext("annotate"), action.findtext("defaults/allow_active"), action.findtext("defaults/allow_any")
    wanted = {job: (f"v4lighting.package.{job}", f"/usr/libexec/v4-lighting/{program}", "yes", "no")
              for job, program in (("mouse", "mouse-light"), ("link", "light-link"), ("keys", "key-light"))}
    check("root", count == 1 and policies == wanted and (folder / "count").is_dir(), f"{policies}")
    check("root", setup._built_from(folder / "helpers/mouse-light", setup.MOUSE_SOURCES)
          and setup._built_from(folder / "helpers/light-link", setup.LINK_SOURCES)
          and setup._built_from(folder / "helpers/key-light", setup.KEY_SOURCES), "the app sees the programs as built from its sources")

    # the package's scripts, on a made-up system: nothing of this computer is named in what runs
    system = WORK / "system"
    places = {"RULES": "etc/rules", "MOUSE": "local/mouse-light", "MOUSE_RULE": "polkit/mouse", "MOUSE_COUNT": "count", "LINK": "local/light-link",
              "LINK_RULE": "polkit/link", "KEY_LIGHT": "local/key-light", "KEY_LIGHT_RULE": "polkit/keys", "LINK_COUNT": "run/link", "BUS": "local/bus-light", "BUS_RULE": "polkit/bus",
              "BUS_MODULE": "etc/bus-module", "QMK_RULES": "etc/qmk", "OPENRGB_RULES": "etc/openrgb"}
    results = {}
    for name, argument, udev in (("postinst", "configure", False), ("postinst", "configure", True), ("prerm", "upgrade", False),
                                 ("postrm", "upgrade", False), ("postrm", "remove", True), ("postrm", "purge", False)):
        text = build.maintainer_script(name, SCRIPT)
        syntax = subprocess.run([sh, "-n"], input=text.encode(), capture_output=True)
        if name != "prerm":
            text = build.redirect(text, {key: PurePosixPath((system / value).as_posix()) for key, value in places.items()})
            text = text.replace("/sys/class/leds", (system / "leds").as_posix()).replace("/dev/hidraw*", (system / "hidraw*").as_posix())
            text = text.replace("/run/udev", (system / ("run" if udev else "no")).as_posix())
            text = re.sub(r"(?m)^PATH=.*$", lambda _: path, text, count=1)
        else:
            text = text.replace("/usr/lib/v4-lighting", (system / "lib").as_posix()).replace("py3clean", "py3clean-not-here")
        for place in ("etc/rules", "etc/qmk", "local/mouse-light", "local/light-link", "local/key-light", "local/bus-light", "etc/bus-module", "polkit/mouse",
                      "polkit/link", "polkit/keys", "polkit/bus", "run/link", "lib/a/__pycache__/x"):
            (system / place).parent.mkdir(parents=True, exist_ok=True)
            (system / place).write_bytes(b"x")
        result = run_shell(sh, text, name, argument)
        left = sorted(place for place in ("etc/rules", "etc/qmk", "etc/bus-module", "local/mouse-light", "local/light-link", "local/key-light", "local/bus-light", "lib/a/__pycache__/x")
                      if (system / place).exists())
        results[name, argument, udev] = syntax.returncode, result.returncode, left, result.stderr.strip()[-300:]
    every = ["etc/bus-module", "etc/qmk", "etc/rules", "lib/a/__pycache__/x", "local/bus-light", "local/key-light", "local/light-link", "local/mouse-light"]
    for (name, argument, udev), (syntax, code, left, said) in results.items():
        wanted = [] if (name, argument) in (("postrm", "remove"), ("postrm", "purge")) else every
        if name == "prerm":
            wanted = [place for place in every if "__pycache__" not in place]
        if wanted == []:
            wanted = ["lib/a/__pycache__/x"]  # prerm's, not postrm's
        check("root", syntax == 0 and code == 0 and left == wanted and (system / "count").is_dir(),
              f"{name} {argument}{' with udev' if udev else ''}: code {code}, left {left} {said}")


def texts():
    main = (ROOT / "v4lighting.py").read_text(encoding="utf-8")
    options = {name for name, rest in re.findall(r'add_argument\("(--[\w-]+)"(.*)', main) if "argparse.SUPPRESS" not in rest}
    man = (build.HERE / "v4-lighting.1").read_text(encoding="utf-8").replace("\\-", "-")
    lacking = sorted(option for option in options if option not in man)
    check("texts", len(options) > 8 and not lacking, f"man page: {len(options)} options, without {lacking}")
    entry = (build.HERE / "v4-lighting.desktop").read_text(encoding="utf-8")
    store = xml.etree.ElementTree.fromstring(build.filled((build.HERE / f"{build.APPSTREAM_ID}.metainfo.xml").read_text(encoding="utf-8"), 0).encode())
    commands = re.findall(r"^Exec=v4-lighting(?: (--[\w-]+))?", entry, re.M)
    check("texts", "Icon=v4-lighting\n" in entry and "StartupWMClass=V4-lighting\n" in entry and all(one in options | {""} for one in commands)
          and store.findtext("id") == build.APPSTREAM_ID and store.find("releases/release").get("version") == __version__,
          f"menu entry runs {commands}, software centre entry {store.findtext('id')} {store.find('releases/release').get('version')}")
    licenses = build.copyright_file()
    wanted = ("ISC License", "SIL OPEN FONT LICENSE", "Stephan Traub", "Permission is hereby granted", "Unicode, Inc.", "common-licenses/LGPL-3")
    missing = [word for word in wanted if word.casefold() not in licenses.casefold()]
    paragraphs = licenses.split("\n\n")
    broken = [line for paragraph in paragraphs for line in paragraph.splitlines()[1:]
              if not (line.startswith((" ", "\t")) or re.match(r"[\w-]+:", line))]
    check("texts", not missing and not broken and not re.search(r"@\w+@", licenses), f"license file: {len(paragraphs)} parts, missing {missing}, {broken[:2]}")
    log = build.debian_changelog(0)
    depends = build.merged("libc6 (>= 2.34), libx11-6 (>= 2:1.4), libglib2.0-0 (>= 2.12), libdbus-1-3 (>= 1.9)")
    control = build.control(depends, 1)
    check("texts", log.startswith(f"v4-lighting ({build.debian_version()}) jammy;") and "  Thu, 01 Jan 1970 00:00:00 +0000" in log
          and "libx11-6 (>= 2:1.4)" in depends and "libx11-6" not in depends and "python3 (>= 3.10)" in depends
          and len(depends) == len({one for one in depends}) and all(line.startswith(" ") or ":" in line for line in control.splitlines()),
          f"depends on {len(depends)} packages")


def others():
    stage = WORK / "others/stage"
    for name in ("DEBIAN/control", "usr/share/lintian/overrides/x", f"{build.DOC}/changelog.Debian.gz", f"{build.DOC}/copyright", f"{build.APP}/v4/a b.py", "usr/bin/v4-lighting"):
        build.put(stage, name, "x")
    folder = build.shared_stage(stage, WORK / "others")
    left = sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())
    listed = build.rpm_spec(folder, WORK / "scripts").partition("%files")[2]
    check("others", left == sorted([f"{build.APP}/v4/a b.py", "usr/bin/v4-lighting", f"{build.DOC}/copyright"]) and all(f'"/{name}"' in listed for name in left)
          and f'%dir "/{build.APP}/v4"' in listed and '%dir "/usr' not in listed.replace(f'%dir "/{build.APP}', "") and "/usr/bin\"" not in listed, f"{left}")
    scripts, info = build.arch_scripts(SCRIPT), build.arch_info(5, 7)
    code = f"{scripts}\nfor one in post_install post_upgrade pre_remove post_remove; do type $one >/dev/null || exit 1; done"
    fine = sys.platform == "win32" or not subprocess.run(["bash", "-c", code]).returncode
    check("others", fine and scripts.count("set -- configure\n") == scripts.count("set -- remove\n") == 2 and build.arch_version("1.2.0-rc.1") == "1.2.0rc.1"
          and "-" not in build.arch_version() and all(" = " in line for line in info.splitlines()) and info.count("depend = ") > 20, info.splitlines()[2])


def source():
    made = []
    for name in ("one", "two"):
        (WORK / name).mkdir()
        made.append(build.source_archive(WORK / name, 1000000000))
    with tarfile.open(made[0]) as archive:
        entries = archive.getmembers()
    names = [entry.name.partition("/")[2] for entry in entries]
    private = [name for name in names if re.fullmatch(r"(looks|history|profiles|window|lights)[\w.]*\.json|style\.txt|.*\.(log|ChromaEffects)", name)]
    check("source", made[0].read_bytes() == made[1].read_bytes() and names == sorted(names) and not private
          and {"v4lighting.py", "packaging/linux/build.py", "LICENSE", "v4/system/setup-root.sh"} <= set(names)
          and {(entry.uid, entry.gid, entry.mtime, entry.uname) for entry in entries} == {(0, 0, 1000000000, "root")}
          and {entry.mode for entry in entries if entry.name.endswith("/v4lighting.py")} == {0o755}, f"{len(names)} files, {private}")
    # as unpacked from that archive, after the app ran there: without Git, what it ignores still stays out
    tree = WORK / "tree"
    for name in (".gitignore", "v4lighting.py", "v4/a.py", "v4/__pycache__/a.pyc", "looks.json", "history.json", "status.log.1", "dist/x.deb"):
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_bytes((ROOT / name).read_bytes() if name == ".gitignore" else b"x")
    found = build.source_files(tree)
    check("source", found == [".gitignore", "v4/a.py", "v4lighting.py"], f"without Git: {found}")


try:
    for part in (version, qt_parts, drivers, root, texts, others, source):
        try:
            part()
        except Exception as error:
            check(part.__name__, False, f"{type(error).__name__}: {error}")
finally:
    shutil.rmtree(WORK, ignore_errors=True)
print("Linux package check: " + ("PASS" if not bad else f"FAIL ({', '.join(sorted(set(bad)))})"))
sys.exit(bool(bad))
