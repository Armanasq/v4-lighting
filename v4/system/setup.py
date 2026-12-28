"""Finds what is missing on Linux and installs it, asking for the password in the system's own dialog.

On Windows nothing is installed this way, see REPAIR: every function that the window or the service calls says so there and runs nothing.

Only the standard library is used here, because this also repairs a system without numpy or Qt.
Everything that runs as root is in setup-root.sh, which accepts job names and nothing else, but for a USB number: "qmk-access:3434:0e20".
"""
import ctypes
import functools
import hashlib
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import former, qt
from .fetch import FetchError

WINDOWS = sys.platform == "win32"
# What a Windows window says instead: the engine is shipped with the app, so what can be missing there is a damaged or removed file
REPAIR = ("Get a fresh copy of V4 Lighting, as a file of it may be missing, for example removed by an antivirus program. Or install a compiler "
          "for it with  py -3.13 -m pip install ziglang  and start the app again.")
PACKAGE = Path(__file__).resolve().parents[1]
ROOT_SCRIPT = PACKAGE / "system/setup-root.sh"
RULES = Path("/etc/udev/rules.d/70-v4-lighting.rules")
PACKAGED_RULES = Path("/usr/lib/udev/rules.d/70-v4-lighting.rules")  # of the Linux package, see packaging/linux. One in /etc takes its place
BLUETOOTH_OFF = "Bluetooth is off on this computer"  # why a light can't be reached, for the driver to say and the window to help with
PACKAGED = Path("/usr/libexec/v4-lighting")  # where the package has the programs that root_script's jobs "mouse", "link" and "keys" build
QMK_RULES = Path("/etc/udev/rules.d/70-v4-qmk.rules")
# What root runs and reads. Kept from the start of the app, so that nobody can exchange it between the user's "yes" and the end of setup.
MOUSE_SOURCES = "native/holtek_mouse.h", "native/mouse_light.c"
LINK_SOURCES = "native/light_link.c",
# The drivers that only native/key_light.c has, as root: their devices take colors on a part that also reports keys, or on one without a device file
HELPED = re.findall(r"X\((\w+)\)", re.search(r"^#define FAMILIES\(X\) (.+)$", (PACKAGE / "native/key_light.c").read_text(), re.M)[1])
KEY_SOURCES = tuple(f"native/{name}" for name in ("hid_light.h", "hid_keys.h", "hid_table.h", *(f"{driver}.c" for driver in HELPED), "key_light.c"))
BUS_SOURCES = "native/bus_cards.h", "native/bus_light.c"
FILES = {name: (PACKAGE / name).read_bytes() for name in ("system/setup-root.sh", *MOUSE_SOURCES, *LINK_SOURCES, *KEY_SOURCES, *BUS_SOURCES)}
_SCRIPT = FILES["system/setup-root.sh"].decode()
HIDRAW = Path(os.environ.get("V4_HIDRAW", "/sys/class/hidraw"))  # changed only by the smoke test
USB = HIDRAW / "usb" if "V4_HIDRAW" in os.environ else Path("/sys/bus/usb/devices")  # no check may ever find a real mouse
# (vendor, product, interface): name. From the list in the root script, so the rule and the app can't differ.
LIGHTS = {(vendor, product, interface): name for vendor, product, interface, name in re.findall(r"^(\w{4}) (\w{4}) 0(\w) ([\w-]+)", _SCRIPT, re.M)}
RELEASES = dict(re.findall(r"^\w{4} \w{4} \w\w ([\w-]+) +release=(\w{4}) ", _SCRIPT, re.M))  # name: the only release that is ours
UNTRIED = "razer-"  # how the names begin of those that nobody here has tried
OPENRAZER = "razerkbd", "razermouse", "razeraccessory", "razerkraken"  # its drivers. Linux has one named razer, which is not one of them
KEYS = re.search(r"^KEYS='\*(.+)\*'$", _SCRIPT, re.M)[1].split("*|*")  # what the description of a device with keys has in it: also from there
LEDS = HIDRAW / "leds" if "V4_HIDRAW" in os.environ else Path("/sys/class/leds")
KERNEL_LIGHTS = re.findall(r"^([\w-]+) +(\S+:\S+) +(\w+)$", _SCRIPT, re.M)  # driver, name, file: also from there
OWN_MOUSE = Path(re.search(r"^MOUSE=(\S+)", _SCRIPT, re.M)[1])  # what the job "mouse" installs
MOUSE_ID = "04d9:a31c"
OWN_LINK = Path(re.search(r"^LINK=(\S+)", _SCRIPT, re.M)[1])  # what "link" installs
OWN_KEY_LIGHT = Path(re.search(r"^KEY_LIGHT=(\S+)", _SCRIPT, re.M)[1])  # what "keys" installs
BUS = Path(re.search(r"^BUS=(\S+)", _SCRIPT, re.M)[1])  # what "bus" installs. The Linux package doesn't bring this one: it is a choice


def _built_from(program, sources):
    """Whether this program was built from the sources of this copy of the app."""
    try:
        return Path(f"{program}.source").read_text().split()[0] == hashlib.sha256(b"".join(FILES[name] for name in sources)).hexdigest()
    except (OSError, IndexError):
        return False


def _program(own, sources):
    """The package's program if it is of these very sources, else the one that this copy installs itself."""
    packaged = PACKAGED / own.name
    return packaged if _built_from(packaged, sources) else own


MOUSE = _program(OWN_MOUSE, MOUSE_SOURCES)
LINK = Path(os.environ.get("V4_LINK") or _program(OWN_LINK, LINK_SOURCES))  # the variable is only for tests
KEY_LIGHT = _program(OWN_KEY_LIGHT, KEY_SOURCES)


def _rooted():
    """{job: (the program for root that it installs, what that is built from)}"""
    return {"mouse": (MOUSE, MOUSE_SOURCES), "link": (LINK, LINK_SOURCES), "keys": (KEY_LIGHT, KEY_SOURCES), "bus": (BUS, BUS_SOURCES)}


QMK = "ff60:0061"  # what keyboards with QMK firmware declare for the channel that sets them up
QT_COPY = "It is a download of about 85 MB: a copy from PyPI for this app only."
QT_PACKAGE = "It is your system's own package. With all that belongs to it, that can be a download of 350 MB."  # so much on a new Fedora 45

# job: (button, what will happen)
JOBS = {
    "access": ("Allow access", "This adds one system rule for the light controls of the devices V4 Lighting knows, and of "
                               "those that follow the open LampArray standard. In some of these the maker's own commands go the "
                               "same way, so your programs could send them too. Every program on this computer may then also set the "
                               "color of PlayStation controllers and of the Logitech G13 and G510. It does not give access to what you type. "
                               "The lights and settings of a Razer mouse share a part with its movement, so with such a mouse programs can read that too."),
    "qmk-access": ("Allow access", "This adds one system rule for the keyboard that you switched on, which has QMK, VIA or Vial firmware. V4 Lighting only "
                                   "sets its light. But the same connection sets up the keyboard, so every program that you run can then change what "
                                   "its keys do, and that stays for good, on every computer. It can read and write its macros, which may hold "
                                   "passwords, and with most of these keyboards see which keys are pressed. With some firmware it can also erase all "
                                   "settings, or make the keyboard wait for new firmware. Any keyboard with the same USB number is included. "
                                   "Uninstalling V4 Lighting takes the rule away."),
    "mouse": ("Allow access", "This installs a small program that can only read the light of your MSI mouse and set its color and "
                              "effect. Every program that you run can then start it too, but not send the mouse anything else. The mouse may keep "
                              "each change in a memory that wears out, so the program makes at most 6 in a minute, 50 in a day and 1000 in a year. If this "
                              "system has no C compiler to build it, that is installed as well."),
    "link": ("Make them faster", "This installs a small program that can only do one thing: ask for shorter pauses in the Bluetooth connection to a light. Moving "
                                 "patterns then run in smaller steps. Linux lets no ordinary program do that. Every program that you run can then start it "
                                 "too. It leaves devices alone that are paired, such as keyboards, mice and headsets, and works at most 6 times in a minute. Your lights "
                                 "work without it too. If this system has no C compiler to build it, that is installed as well."),
    "keys": ("Allow access", "This installs a small program for lights that share a part with the keys, and for some that Linux makes no device file for. It gives "
                             "no program the right to read what you type, and can't read it itself: it takes colors, and sends them only to the devices that "
                             "V4 Lighting knows. Every program that you run can then start it too and change these colors. If this system has no C compiler to build "
                             "it, that is installed as well."),
    "bus": ("Allow access", "This installs a small program that can only set the color of the graphics cards and memory modules on its list, and starts the part "
                            "of Linux that it needs for that. Such lights hang on a wire that has other chips too. The program finds the card by its exact model "
                            "and reads the sign of the light chip before each change, and stops if it isn't there. It never writes to the chips that your "
                            "computer needs to start. Every program that you run can then start it too, but not send anything else. Nobody here has such a "
                            "card or module. What can happen: the light stays wrong or goes out until the computer was without power, and with some newer graphics "
                            "cards, which are not on the list, another program's look for lights has made the whole computer stop, so save your work first. The light may keep "
                            "each change in a memory that wears out, so the program makes at most 6 in a minute, 50 in a day and 1000 in a year. If this "
                            "system has no C compiler to build it, that is installed as well."),
    "compiler": ("Install", "This installs the C compiler from your system's own packages, to build the light driver."),
    "sound": ("Install", "This installs the PulseAudio tools from your system's own packages."),
    "numpy": ("Install", "This installs NumPy from your system's own packages."),
    "qt": ("Install (85 MB)", f"This installs Qt, which draws the window. {QT_COPY}"),
}
JOBS["renew"] = "Renew access", ("This puts a newer system rule in the place of the one that you allowed before. Your lights work without it too, but the new one covers "
                                 "more devices or opens less of them. " + JOBS["access"][1] + " If you have also allowed a keyboard with QMK, VIA or Vial "
                                 "firmware, faster Bluetooth lights or lights beside the keys, that is renewed too, and what you read then still holds. A rule that an earlier version added for OpenRGB is taken away.")
JOBS["renew-link"] = "Allow both", f"{JOBS['renew'][1]} The second part is for your Bluetooth lights. {JOBS['link'][1]}"
BRIEF = {  # what comes first. The whole of it is one click away. Not for a keyboard with QMK: what that opens has to be read
    "access": "Lets the programs on this computer set the colors of these lights.",
    "mouse": "Installs a small program that sets the light of your MSI mouse, and nothing else.",
    "link": "Makes moving patterns smoother.",
    "keys": "Installs a small program that sets the colors of these lights, and can't read what you type.",
    "bus": "Installs a small program that sets the light of the graphics cards and memory modules on its list. Nobody here has tried it with a real one.",
    "renew": "Updates the access that you allowed before.",
    "renew-link": "Updates the access that you allowed before, and makes moving patterns smoother.",
}
OFFERS = "renew", "link", "renew-link"  # nothing is wrong without them
if Path("/usr/bin/pacman").exists() and not any(Path("/var/lib/pacman/sync").glob("*.db")):
    # Only possible together with a full update, see setup-root.sh. Say so before the password.
    JOBS.update({job: (button, text + " This system has no package list yet, so all of it is updated too.")
                 for job, (button, text) in JOBS.items() if job in ("compiler", "sound", "numpy", "qt")})

def about(job):
    """(button, what will happen) of a job. "qmk-access:3434:0e20" is "qmk-access" for one keyboard."""
    if WINDOWS:
        return "What to do", REPAIR
    name, colon, number = job.partition(":")
    if colon and not (name == "qmk-access" and re.fullmatch("[0-9a-f]{4}:[0-9a-f]{4}", number)):
        raise KeyError(job)
    if name == "qt" and "pyside6" in _check(["qt"]).stdout:
        return "Install", JOBS["qt"][1].replace(QT_COPY, QT_PACKAGE)
    return JOBS[name]


# What went wrong, recognized in the output of pkexec, sudo and the package managers. The first match counts.
NO_DIALOG = r"No authentication agent|Error getting authority"
NO_ACCESS = (
    (NO_DIALOG,
     "The password dialog of this system is not working. {manual}"),
    (r"not in the sudoers|not allowed to (execute|run)|may not run sudo",
     "This account may not administer this computer. Ask its administrator to run:\n{by_hand}"),
    (r"^sudo: .*(incorrect password|password is required|terminal is required)|Not authorized",
     "The password was not accepted, or this account may not administer this computer. Nothing was changed."),
    (r"(can't|cannot) open '?\S.*setup-root|setup-root\.sh: Permission denied",
     "The administrator account can't read the folder of this app. Move it to a disk of this computer and try again."),
)
PROBLEMS = (
    (r"[Rr]ead-only file ?system", "The system files are read-only, so nothing can be installed here."),
    (r"[Nn]o space left|enough (free |disk )*space|more space needed|[Dd]isk full",
     "The disk is full. Free some space and try again."),
    (r"[Uu]nable to lock database",
     "Another program is installing software. Try again when it is finished. If there is none, an installation was "
     "interrupted: run  sudo rm /var/lib/pacman/db.lck  first."),
    (r"get lock|System management is locked",
     "Another program is installing software. Try again when it is finished."),
    (r"[Tt]emporary failure resolving|[Cc]ould not (resolve|connect)|[Cc]ouldn't (resolve|connect)|[Uu]nreachable|"
     r"[Tt]imed out|[Tt]imeout was reached|Operation too slow|[Cc]onnection (reset|refused|failed)",
     "The download servers can't be reached. Check the internet connection and try again."),
    (r"could not open file (/var/lib/pacman/local/([\w@.+-]+)-[\w.+:]+-[\w.]+)/desc",
     "An installation was interrupted and left {1} half unpacked. Repair it first:  sudo rm -r {0} && sudo pacman -S --overwrite 'usr/*' {1}"),
    (r"returned error: 404|error: target not found|unknown trust|corrupted package",
     "The package list of this system is out of date. Update the system first:  sudo pacman -Syu  Then try again."),
    (r"dpkg was interrupted|[Uu]nmet dependencies|fix-broken install' ",
     "An earlier installation on this system was left unfinished. Repair it first:  sudo apt --fix-broken install"),
)


class SetupError(Exception):
    pass


def free(node):
    """Whether an untried device is ours to light: OpenRazer's drivers, which are proven, don't hold it, and it has a description."""
    entry = HIDRAW / (node.parent if node.name == "node" else node).name
    try:
        description = (entry / "device/report_descriptor").read_bytes()
        driver = os.path.basename(os.readlink(entry / "device/driver")) if (entry / "device/driver").is_symlink() else ""
    except OSError:
        return False
    return bool(description) and driver not in OPENRAZER


def interfaces(keys=False):
    """[(vendor:product, number of the interface, release like "0003" or "", /dev node)] of the HID interfaces that are connected. Those with
    keys are left out, as no rule in setup-root.sh opens them. On Windows the node is a text of its own, see windows_hid.py.
    `keys`: only those with keys. They have no node, but what native/key_light.c takes for one: "hidraw7"."""
    if WINDOWS:
        from . import windows_hid  # only here: it is for the drivers' library
        return [(number, interface, release, node) for number, interface, release, node, *_ in windows_hid.interfaces()]
    found = []
    for entry in sorted(HIDRAW.glob("hidraw*")):
        try:
            text = (entry / "device/uevent").read_text()
        except OSError:
            continue  # unplugged just now
        identity = re.search(r"HID_ID=\w+:0000(\w{4}):0000(\w{4})", text)
        place = re.search(r"HID_PHYS=.*/input(\d+)$", text, re.M)
        if not identity or not place:
            continue
        try:
            release = ((entry / "device").resolve().parents[1] / "bcdDevice").read_text().strip().lower()
        except OSError:
            release = ""
        try:
            description = (entry / "device/report_descriptor").read_bytes().hex()
        except OSError:
            description = ""
        if any(part in description for part in KEYS) != keys:
            continue
        found.append((f"{identity[1]}:{identity[2]}".lower(), int(place[1]), release, Path(entry.name) if keys else
                      HIDRAW / entry.name / "node" if "V4_HIDRAW" in os.environ else Path("/dev") / entry.name))
    return found


def alone():
    """The same of the HID interfaces that can report nothing, so that Linux makes no device file for them and has no driver on them. In
    place of the node there is what native/key_light.c takes for one: "3-2.1:1.3"."""
    found = []
    for entry in sorted(USB.glob("*:1.*")) if not WINDOWS else ():
        try:
            if (entry / "bInterfaceClass").read_text().strip() != "03" or (entry / "driver").exists() or any(entry.glob("ep_8*")):
                continue
            device = USB / entry.name.partition(":")[0]
            vendor, product, release = ((device / name).read_text().strip().lower() for name in ("idVendor", "idProduct", "bcdDevice"))
            found.append((f"{vendor}:{product}", int((entry / "bInterfaceNumber").read_text(), 16), release, Path(entry.name)))
        except (OSError, ValueError):
            continue  # unplugged just now
    return found


def all_light_nodes(untried=True):
    """The /dev nodes that carry lighting: [(name in LIGHTS, path)], only for connected devices, two of one model twice. `untried`: also those that
    stay dark until the user asks for them (devices/untried.py). Their names end in the number of the product."""
    found = []
    for number, interface, release, node in interfaces():
        name = LIGHTS.get((*number.split(":"), f"{interface:x}"))
        if RELEASES.get(name, release) != release:
            continue
        if name and (untried or not name.endswith("-" + number[5:])) and (not name.startswith(UNTRIED) or free(node)):
            found.append((name, node))
    return found


def light_nodes(untried=True):
    """The same as {name: path}, with the first of each model."""
    return dict(reversed(all_light_nodes(untried)))


def kernel_lights():
    """{(vendor:product, device): [the files that set its color]} of the lights that Linux drives itself. For three files: red, green, blue."""
    found = {}
    for driver, name, file in KERNEL_LIGHTS:
        for light in sorted(LEDS.glob(name)):
            device = (light / "device").resolve()
            number = re.fullmatch(r"\w{4}:(\w{4}:\w{4})\.\w+", device.name)
            if number and (device / "driver").resolve().name == driver and (light / file).exists():
                found.setdefault((number[1].lower(), device.name), []).append(light.resolve() / file)
    return {device: files for device, files in found.items() if len(files) == (3 if files[0].name == "brightness" else 1)}


def mice():
    """[(folder in /sys, its number since it was plugged in)] of every MSI M99 Pro."""
    found = []
    for folder in USB.glob("*"):
        try:
            if ":".join((folder / file).read_text().strip() for file in ("idVendor", "idProduct")) == MOUSE_ID:
                found.append((folder, (folder / "devnum").read_text().strip()))
        except OSError:
            pass  # an interface, or just unplugged
    return found


def only(description, usage):
    """Whether a HID report descriptor is for this usage ("ff60:0061") and nothing else, and has no keys. The rules in setup-root.sh ask the same."""
    text, (page, number) = description.hex(), (bytes.fromhex(part)[::-1].hex() for part in usage.split(":"))
    begins = (f"06{page}" if page[2:] != "00" else f"05{page[:2]}") + f"09{number[:2]}a101"
    return text.startswith(begins) and text.count("a101") == 1 and not re.search("[012]b....0700|" + "|".join(KEYS), text)


def lamps(description):
    """Whether the description of an interface has a HID LampArray, and nothing that can report keys, a pointer or touches.
    The same test as the rule in setup-root.sh, step by step: see there."""
    found = risky = False
    page = of = usage = at = 0
    while at < len(description):
        kind, size = description[at] & 0xFC, (0, 1, 2, 4)[description[at] & 3]
        value, at = int.from_bytes(description[at + 1:at + 1 + size], "little"), at + 1 + size
        if at > len(description) or kind in (0xA4, 0xB4, 0xFC) or (kind in (0x18, 0x28) and size == 4):
            return False
        if kind == 0x04:
            page = of = value & 0xFFFF
        elif kind == 0x08:
            usage, of = value & 0xFFFF, value >> 16 if size == 4 else page
            risky |= usage in (1, 2, 6, 7, 0x30, 0x31)
        elif kind in (0x18, 0x28):
            risky, of = True, page
        elif kind in (0x80, 0x90, 0xA0, 0xB0, 0xC0):
            found |= kind == 0xA0 and (value, of, usage) == (1, 0x59, 1)
            risky, usage = False, 0
        if of in (7, 0x0D) or (of == 1 and risky):
            return False
    return found


def _described(test, vendor="", serial=""):
    """[(vendor:product, name, /dev node), ...] of the interfaces of any maker whose description passes the test.

    `serial` must be in the serial text of the device. That is compared here and given to nobody."""
    if WINDOWS:
        from . import windows_hid
        return [(number, name, node) for number, _, _, node, name, description in sorted(windows_hid.interfaces(), key=lambda one: one[3])
                if test(description) and number.startswith(vendor) and (not serial or windows_hid.has_serial(node, serial))]
    found = []
    for entry in HIDRAW.glob("hidraw*"):
        try:
            description = (entry / "device/report_descriptor").read_bytes()
            facts = dict(line.split("=", 1) for line in (entry / "device/uevent").read_text(errors="replace").splitlines() if "=" in line)
            number = "{1:04x}:{2:04x}".format(*(int(part, 16) for part in facts["HID_ID"].split(":")))
        except (OSError, KeyError, ValueError):
            continue  # unplugged just now
        if test(description) and number.startswith(vendor) and serial in facts.get("HID_UNIQ", ""):
            node = HIDRAW / entry.name / "node" if "V4_HIDRAW" in os.environ else Path("/dev") / entry.name
            found.append((facts.get("HID_PHYS", ""), number, facts.get("HID_NAME", ""), node))
    return [light for _, *light in sorted(found)]


def lamp_arrays():
    """Lights of any maker that follow the HID LampArray standard."""
    return _described(lamps)


def declared(usage, **more):
    """Interfaces of any maker that say themselves that they are for this usage, see only()."""
    return _described(lambda description: only(description, usage), **more)


@functools.lru_cache(maxsize=None)
def _driver_path(name):
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "v4-lighting"
    files, source = [f"{name}.c"], b""
    for file in files:  # which grows: a header can have headers of its own
        text = (PACKAGE / "native" / file).read_bytes()
        source += text
        files += [more for more in re.findall(r'^#include "([\w.]+)"', text.decode(), re.M) if more not in files]
    digest = hashlib.sha256(source).hexdigest()[:12]
    return cache / f"{name}-{platform.machine()}-{digest}.so"


def _compiler():
    return shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")


_built = set()  # by this process: these are not built again, whatever is wrong with them


def _loads(path):
    """Whether the system can use this library. Not if a power failure cut it off or it was built on another system."""
    try:
        ctypes.CDLL(str(path))
        return True
    except OSError:
        return False


def drivers():
    """The names of the C files that build_driver() builds: all but the engine's three, that of Windows, the programs for root and
    the drivers that only one of these has."""
    return sorted(path.stem for path in (PACKAGE / "native").glob("*.c")
                  if path.stem not in ("engine", "music", "room_light", "hid_windows", *HELPED) and not re.search(rb"^int main\(", path.read_bytes(), re.M))


def build_driver(name="v4hid"):
    """Compile native/<name>.c on first use. The name of the result holds a hash, so new source is always rebuilt."""
    path = _driver_path(name)
    shipped = PACKAGE / "native/prebuilt" / path.name  # a Linux package brings them built, see packaging/linux
    if shipped.exists() and _loads(shipped):
        return shipped
    if path.exists() and (path in _built or _loads(path)):
        return path
    compiler = _compiler()
    if not compiler:
        raise SetupError("The light driver needs a C compiler to be built")
    temp = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp.touch()
    except OSError as error:
        raise SetupError(f"The light driver can't be saved in {path.parent}: {error.strerror}") from error
    result = subprocess.run([compiler, "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-D_FORTIFY_SOURCE=2",
                             "-fstack-protector-strong", "-fvisibility=default", "-shared", "-fPIC",
                             "-o", str(temp), str(PACKAGE / f"native/{name}.c")], capture_output=True, text=True)
    if result.returncode:
        temp.unlink(missing_ok=True)
        raise SetupError("The light driver could not be built: " + _last_line(re.sub(r"(?m)^collect2: error: ld returned .*", "", result.stderr)))  # that line only says that ld failed
    temp.replace(path)
    _built.add(path)
    return path


def installed():
    """What changes whenever a rule that this app has installed does."""
    def changed(path):
        try:
            return path.stat().st_mtime_ns
        except OSError:
            return 0
    return [changed(path) for path in (RULES, PACKAGED_RULES, QMK_RULES, former.RULE, LINK, Path(f"{LINK}.source"), KEY_LIGHT, Path(f"{KEY_LIGHT}.source"))]


def outdated():
    """The jobs whose installed rule is not what this version would write. It is from another version, and goes on working. Takes .3 s.
    Also "remove-openrgb" for the rule that this version has no use for."""
    if WINDOWS:
        return []
    jobs = [("access", RULES if RULES.exists() else PACKAGED_RULES)]
    if QMK_RULES.exists():
        named = re.findall(r'^ATTRS{idVendor}=="(\w{4})", ATTRS{idProduct}=="(\w{4})", GOTO', QMK_RULES.read_text(), re.M)
        numbers = {":".join(pair) for pair in named} or {number for number, *_ in declared(QMK)}  # an old one was for all keyboards
        jobs += [(f"qmk-access:{number}", QMK_RULES) for number in sorted(numbers)]
    found = ["remove-openrgb"] if former.rule() else []
    for job, path in jobs:
        new = subprocess.run(["/bin/sh", str(ROOT_SCRIPT), "--rule", job], capture_output=True, text=True) if path.exists() else None
        # without the first line, which only says who put the rule there: the Linux package says something else
        if new and new.returncode == 0 and new.stdout.partition("\n")[2] != path.read_text().partition("\n")[2]:
            found.append(job)
    return found + [job for job in ("link", "keys", "bus") if _rooted()[job][0].exists() and not done(job)]


def done(job, untried=True):
    """Check the result itself, not whether an installer said it worked."""
    if WINDOWS:
        return False
    if job == "access":
        # A rule from an older version does not cover newer devices. That shows here, only if one is connected.
        nodes = [*(node for _, node in all_light_nodes(untried)), *(node for *_, node in lamp_arrays()), *(file for files in kernel_lights().values() for file in files if untried)]
        return all(os.access(n, os.R_OK | os.W_OK) for n in nodes) if nodes else RULES.exists() or PACKAGED_RULES.exists()
    if job.startswith("qmk-access"):
        nodes = [node for number, _, node in declared(QMK) if number == job[11:]]
        return all(os.access(n, os.R_OK | os.W_OK) for n in nodes) if nodes else QMK_RULES.exists()
    if job == "renew":
        return not outdated()
    if job == "renew-link":
        return done("link") and not outdated()
    if job in ("mouse", "link", "keys", "bus"):
        return job == "mouse" and not mice() or _built_from(*_rooted()[job])
    if job == "compiler":
        try:  # what was built before is not enough: the next device may need another driver. A package brings all of them
            return build_driver().parent == PACKAGE / "native/prebuilt" or bool(_compiler())
        except SetupError:
            return False
    if job == "sound":
        return bool(shutil.which("parec"))
    if job == "qt":
        return not qt.problem()
    # Really import it: an interrupted installation can leave a folder that only looks like NumPy.
    return subprocess.run([sys.executable, "-c", f"import {job}"], capture_output=True).returncode == 0


def missing():
    """Everything that every user needs, except Qt: that is a large download, so only a button or question that says so
    may start it. Access to QMK keyboards and faster Bluetooth lights and lights on a graphics card are choices, never something that is missing, and so is a device that nobody tried,
    as all are that need the job "keys"."""
    return [] if WINDOWS else [job for job in JOBS if job not in ("qt", "qmk-access", "link", "keys", "renew-link", "bus") and not done(job, untried=False)]


def _last_line(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    errors = [line for line in lines if re.match(r"(E:|error|Error|fatal|V4:)", line) or ": error" in line]
    last = (errors or lines or ["no details given"])[-1]
    cause = [line for line in errors if not line.startswith("V4: ")]
    return last.removeprefix("V4: ") + (f" ({cause[-1]})" if last.startswith("V4: ") and cause else "")


def by_hand(jobs):
    command = ["sh", str(ROOT_SCRIPT), *jobs]
    return shlex.join(["sudo", *command] if shutil.which("sudo") else ["su", "-c", shlex.join(command)])


def later():
    """The command that opens the app, which then asks again."""
    return shlex.join([sys.executable, str(PACKAGE.parent / "v4lighting.py")])


def _check(jobs):
    """Ask the root script, without root, if it can do these jobs. Its output is the names of the packages."""
    return subprocess.run(["/bin/sh", str(ROOT_SCRIPT), "--check", *jobs], capture_output=True, text=True, errors="replace")


def _explain(table, output, **words):
    return next((text.format(*found.groups(), **words) for pattern, text in table if (found := re.search(pattern, output, re.M))), None)


def _at_the_computer():
    """The rule gives access to whoever is logged in at the screen. Is that this user? True if unknown."""
    def ask(*question):
        return subprocess.run(["loginctl", *question, "--value"], capture_output=True, text=True).stdout.strip()
    try:
        session = ask("show-seat", "seat0", "-p", "ActiveSession")
        return not session or ask("show-session", session, "-p", "User") in ("", str(os.getuid()))
    except OSError:
        return True


def _refusal(jobs):
    """Reasons that are known before anyone types a password."""
    possible = _check(jobs)
    if possible.returncode == 3:
        return f"This Linux distribution is not known to V4 Lighting. {_last_line(possible.stderr)}"
    if possible.returncode:
        return _last_line(possible.stderr)
    system = Path("/usr/bin/python3")
    if ("numpy" in jobs or "pyside6" in possible.stdout) and system.exists() and Path(sys.executable).resolve() != system.resolve():
        start = shlex.join([str(system), str(PACKAGE.parent / "v4lighting.py")])
        return f"The app was started with {sys.executable}, which can't use the packages of this system. Start it with:\n{start}"
    if "compiler" in jobs:
        try:
            build_driver()
        except SetupError as error:
            if error.__cause__:  # there is a compiler, but no place for the result
                return str(error)
    return None


# What the password allows: this text, with the check sum of all that follows it. Nobody can change either once the password window is
# open. The rest comes through standard input into a folder that only root can write, so it isn't in the way in that window or in logs.
UNPACK = """: V4 Lighting setup
PATH=/usr/sbin:/usr/bin:/sbin:/bin; export PATH; umask 077
own=$(mktemp -d /tmp/v4-lighting.XXXXXX) || exit 1
trap 'rm -rf "$own"' EXIT; trap 'exit 1' HUP INT TERM
mkdir "$own/system" "$own/native" && cat >"$own/system/setup-root.sh" || exit 1
[ "$(sha256sum <"$own/system/setup-root.sh")" = "$1  -" ] || { echo "V4: The files of the setup were changed on their way. Nothing was done" >&2; exit 1; }
shift
/bin/sh "$own/system/setup-root.sh" "$@"
"""


def _parcel():
    """setup-root.sh, which first writes the other files next to itself."""
    files = b"".join(b'cat >"$(dirname "$0")/../%s" <<\'V4_END_OF_FILE\'\n%sV4_END_OF_FILE\n' % (name.encode(), text) for name, text in FILES.items() if name != "system/setup-root.sh")
    return files + FILES["system/setup-root.sh"]


def as_root(jobs):
    """Ask for the password and let setup-root.sh do these jobs. Returns (worked, message for the user)."""
    parcel = _parcel()
    command = ["/bin/sh", "-c", UNPACK, "v4-lighting", hashlib.sha256(parcel).hexdigest(), *jobs]
    words = {"by_hand": by_hand(jobs), "manual": f"You can run this in a terminal instead:\n{by_hand(jobs)}"}
    in_terminal = bool(sys.stdin and sys.stdin.isatty())
    ways = {}
    if os.geteuid() == 0:
        ways["root"] = []
    else:
        if shutil.which("pkexec"):
            # Its own text prompt refuses even the right password on many systems ("No session for cookie").
            ways["pkexec"] = ["pkexec", "--disable-internal-agent"]
        if in_terminal and shutil.which("sudo"):
            ways["sudo"] = ["sudo"]
    if not ways:
        return False, f"This system has no password dialog. {words['manual']}"
    if in_terminal:
        print("This can take a few minutes...", flush=True)
    for way, prefix in ways.items():
        try:
            result = subprocess.run(prefix + command, input=parcel.decode(), capture_output=True, text=True, encoding="utf-8", errors="replace")
        except KeyboardInterrupt:
            return False, "Stopped. Start it again to finish."
        output = result.stderr + "\n" + result.stdout
        dialog = way == "pkexec"
        if not (dialog and result.returncode == 127 and re.search(NO_DIALOG, output)):
            break  # otherwise nobody was asked yet, and sudo can ask in the terminal
    if result.returncode == 0:
        return True, "Done"
    if result.returncode == 126 and dialog:
        return False, "Cancelled. Nothing was changed."
    if result.returncode == 3:
        return False, f"This Linux distribution is not known to V4 Lighting. {_last_line(output)}"
    if result.returncode in (4, 5):
        return False, _last_line(output)
    known = _explain(NO_ACCESS, output, **words)
    if known or (result.returncode == 127 and dialog):
        return False, known or f"The system did not accept the request. {words['manual']}"
    return False, _explain(PROBLEMS, output) or f"Setup failed: {_last_line(output)}"


def run(jobs, report=lambda percent: None):
    """Install what is missing of these jobs. Returns (worked, message for the user).

    report(percent) is called during a long download. It may raise FetchError to stop it.
    Only call this when the user has agreed to about(job)[1], which also names the size of large downloads."""
    if WINDOWS:
        return False, REPAIR
    former.remove()
    jobs = [job for job in jobs if not done(job)]
    if not jobs:
        return True, "Everything is already set up"
    # The app's own copy of Qt needs no root, unless the system lacks a library for it or has Qt itself.
    copy = "qt" in jobs and "pyside6" not in _check(["qt"]).stdout
    root_jobs = [job for job in jobs if job != "qt" or not copy or qt.missing_libraries()]
    if {"renew", "renew-link"} & set(root_jobs):
        both = ["link"] if "renew-link" in root_jobs else []
        root_jobs = list(dict.fromkeys([*(job for job in root_jobs if job not in ("renew", "renew-link")), *outdated(), *both]))
    elif root_jobs and former.rule():
        root_jobs.append("remove-openrgb")
    refusal = _refusal(root_jobs) if root_jobs else None
    if refusal or (copy and qt.refusal()):
        return False, refusal or qt.refusal()
    worked, message = as_root(root_jobs) if root_jobs else (True, "Done")
    if worked and "qt" in jobs and not done("qt"):
        try:
            qt.download(report)
        except FetchError as error:
            return False, str(error)
        except KeyboardInterrupt:
            return False, "Stopped. Start it again to go on."
    left = [job for job in jobs if not done(job)]
    if not worked or not left:
        return worked, message
    if len(left) == 1 and re.match("(qmk-)?access", left[0]):
        return False, ("The rule is installed. Unplug the devices and plug them back in, or restart the computer, to finish."
                       if _at_the_computer() else
                       "The rule is installed. It gives access to the person logged in at the screen of this computer, and "
                       "that is not you now. Log in there to control the lights.")
    if left == ["compiler"]:
        try:
            build_driver()
        except SetupError as error:
            return False, str(error)
    if left == ["qt"]:
        return False, f"Qt is installed, but can't be used: {qt.problem()}"
    return False, "Setup finished, but this is still missing: " + ", ".join(left)


def uninstall():
    """Remove the system rule and what the app has built or downloaded for itself. Packages of the system stay."""
    if WINDOWS:
        return True, "Done"
    qt.remove()
    former.remove()
    shutil.rmtree(_driver_path("v4hid").parent, ignore_errors=True)
    # only what this app installed with a password: what a Linux package brought goes away with the package
    jobs = [job for job, there in (("remove-access", RULES.exists() or QMK_RULES.exists() or former.rule()),
                                   ("remove-mouse", OWN_MOUSE.exists()), ("remove-link", OWN_LINK.exists()), ("remove-keys", OWN_KEY_LIGHT.exists()),
                                   ("remove-bus", BUS.exists())) if there]
    worked, message = as_root(jobs) if jobs else (True, "Done")
    return worked, message.replace(" Nothing was changed.", "")  # what needs no password is gone by now


def notify(message):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--app-name=V4 Lighting", f"--icon={PACKAGE / 'assets/icon.png'}", "V4 Lighting", message],
                       check=False, capture_output=True)


def _zenity(kind, text, *options):
    return ["zenity", kind, "--title=V4 Lighting", "--width=420", f"--text={text}", *options]


def offer(job):
    """Ask before the window can open: in the terminal, or else in a small dialog. Returns (worked, message)."""
    button, what = about(job)
    question = f"V4 Lighting is missing a part it needs to start. {what}"
    refused = False, f"Not installed. To do it later: {later()}"
    if sys.stdin and sys.stdin.isatty():
        try:
            if input(f"{question}\nInstall it now? [Y/n] ").strip().lower() not in ("", "y", "yes"):
                return refused
        except (EOFError, KeyboardInterrupt):
            print()
            return refused
        worked, message = run([job], lambda percent: print(f"\r{percent} %", end="", flush=True))
        print()
        return worked, message
    if shutil.which("zenity"):
        if subprocess.run(_zenity("--question", question, "--no-markup", f"--ok-label={button}", "--cancel-label=Not now"),
                          capture_output=True).returncode:
            return refused
        window = subprocess.Popen(_zenity("--progress", "Installing. This can take a few minutes.", "--auto-close"),
                                  stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

        def report(percent):
            try:
                window.stdin.write(f"{min(percent, 99)}\n")
                window.stdin.flush()
            except OSError:  # the user pressed Cancel
                raise FetchError("Stopped. The next try goes on from here.") from None
        try:
            worked, message = run([job], report)
        finally:
            window.terminate()
            window.wait()
        if not worked:
            subprocess.run(_zenity("--error", message, "--no-markup"), capture_output=True)
        return worked, message
    if shutil.which("kdialog"):
        if subprocess.run(["kdialog", "--title", "V4 Lighting", "--yesno", question], capture_output=True).returncode:
            return refused
        notify("Installing. This can take a few minutes.")
        worked, message = run([job])
        if not worked:
            subprocess.run(["kdialog", "--title", "V4 Lighting", "--error", message], capture_output=True)
        return worked, message
    notify(f"{question} In a terminal: {later()}")
    return refused
