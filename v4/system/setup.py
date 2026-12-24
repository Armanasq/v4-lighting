"""Finds what is missing on Linux and installs it, asking for the password in the system's own dialog.

Only the standard library is used here, because this also repairs a system without numpy or tkinter.
Everything that runs as root is in setup-root.sh, which accepts job names and nothing else.
"""
import functools
import hashlib
import importlib.util
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
ROOT_SCRIPT = PACKAGE / "system/setup-root.sh"
RULES = Path("/etc/udev/rules.d/70-v4-lighting.rules")
HIDRAW = Path(os.environ.get("V4_HIDRAW", "/sys/class/hidraw"))  # changed only by the smoke test
LIGHTS = {("1532", "0287", "3"): "keyboard", ("1532", "0C02", "0"): "pad"}  # vendor, product, interface

# job: (button, what will happen)
JOBS = {
    "access": ("Allow access", "This adds one system rule for the light controls of your keyboard and mousepad. "
                               "It does not give access to what you type."),
    "compiler": ("Install", "This installs the C compiler from your system's own packages, to build the light driver."),
    "sound": ("Install", "This installs the PulseAudio tools from your system's own packages."),
    "numpy": ("Install", "This installs NumPy from your system's own packages."),
    "tk": ("Install", "This installs Tk, which draws the window, from your system's own packages."),
}


class SetupError(Exception):
    pass


def light_nodes():
    """Find the /dev nodes that carry lighting: {"keyboard": path, "pad": path}."""
    found = {}
    for entry in sorted(HIDRAW.glob("hidraw*")):
        try:
            text = (entry / "device/uevent").read_text()
        except OSError:
            continue  # unplugged just now
        identity = re.search(r"HID_ID=\w+:0000(\w{4}):0000(\w{4})", text)
        place = re.search(r"HID_PHYS=.*/input(\d+)$", text, re.M)
        name = identity and place and LIGHTS.get((*identity.groups(), place[1]))
        if name:
            found.setdefault(name, HIDRAW / entry.name / "node" if "V4_HIDRAW" in os.environ else Path("/dev") / entry.name)
    return found


@functools.lru_cache(maxsize=None)
def _driver_path(name):
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "v4-lighting"
    digest = hashlib.sha256((PACKAGE / f"native/{name}.c").read_bytes()).hexdigest()[:12]
    return cache / f"{name}-{platform.machine()}-{digest}.so"


def build_driver(name="v4hid"):
    """Compile native/<name>.c on first use. The name holds a hash, so new source is always rebuilt."""
    path = _driver_path(name)
    if path.exists():
        return path
    compiler = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not compiler:
        raise SetupError("The light driver needs a C compiler to be built")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(f".{os.getpid()}.tmp")
    result = subprocess.run([compiler, "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-D_FORTIFY_SOURCE=2",
                             "-fstack-protector-strong", "-fvisibility=default", "-shared", "-fPIC",
                             "-o", str(temp), str(PACKAGE / f"native/{name}.c")], capture_output=True, text=True)
    if result.returncode:
        temp.unlink(missing_ok=True)
        raise SetupError("The light driver could not be built: " + _last_line(result.stderr))
    temp.replace(path)
    return path


def done(job):
    """Check the result itself, not whether an installer said it worked."""
    if job == "access":
        nodes = light_nodes()
        return all(os.access(n, os.R_OK | os.W_OK) for n in nodes.values()) if nodes else RULES.exists()
    if job == "compiler":
        try:
            return bool(build_driver())
        except SetupError:
            return False
    if job == "sound":
        return bool(shutil.which("parec"))
    importlib.invalidate_caches()
    return bool(importlib.util.find_spec({"numpy": "numpy", "tk": "tkinter"}[job]))


def missing():
    return [job for job in JOBS if not done(job)]


def _last_line(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    errors = [line for line in lines if re.match(r"(E:|error|Error|fatal|V4:)", line) or ": error" in line]
    return (errors or lines or ["no details given"])[-1].removeprefix("V4: ")


def by_hand(jobs):
    return shlex.join(["sudo", "sh", str(ROOT_SCRIPT), *jobs])


def run(jobs):
    """Run setup jobs as root. Returns (worked, message for the user)."""
    jobs = [job for job in jobs if not done(job)]
    if not jobs:
        return True, "Everything is already set up"
    manual = f"You can run this in a terminal instead:\n{by_hand(jobs)}"
    if not shutil.which("pkexec"):
        if not sys.stdin or not sys.stdin.isatty():
            return False, f"This system has no password dialog. {manual}"
        command = ["sudo", "sh", str(ROOT_SCRIPT), *jobs]
    else:
        command = ["pkexec", "/bin/sh", str(ROOT_SCRIPT), *jobs]
    result = subprocess.run(command, capture_output=command[0] == "pkexec", text=True)
    output = (result.stderr or "") + "\n" + (result.stdout or "")
    if result.returncode == 126 and command[0] == "pkexec":
        return False, "Cancelled. Nothing was changed."
    if result.returncode == 127 and command[0] == "pkexec":
        return False, f"The system did not accept the request. {manual}"
    if result.returncode == 3:
        return False, f"This Linux distribution is not known to V4 Lighting. {_last_line(output)}"
    if result.returncode:
        return False, f"Setup failed: {_last_line(output)}"
    left = [job for job in jobs if not done(job)]
    if left == ["access"]:
        return False, "The rule is installed. Unplug the keyboard and mousepad and plug them back in to finish."
    if left:
        return False, "Setup finished, but this is still missing: " + ", ".join(left)
    return True, "Done"


def notify(message):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--app-name=V4 Lighting", f"--icon={PACKAGE / 'assets/icon.png'}", "V4 Lighting", message],
                       check=False, capture_output=True)


def offer(job):
    """Ask before the window can open: in the terminal, or else in a small dialog."""
    question = f"V4 Lighting is missing a part it needs to start. {JOBS[job][1]}"
    if sys.stdin and sys.stdin.isatty():
        agreed = input(f"{question}\nInstall it now? [Y/n] ").strip().lower() in ("", "y", "yes")
    elif shutil.which("zenity"):
        agreed = subprocess.run(["zenity", "--question", "--title=V4 Lighting", "--width=420", f"--text={question}",
                                 "--ok-label=Install", "--cancel-label=Not now"], capture_output=True).returncode == 0
    else:
        notify(f"{question} In a terminal: {by_hand([job])}")
        agreed = False
    if not agreed:
        return False, f"Not installed. To do it later: {by_hand([job])}"
    return run([job])
