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
# (vendor, product, interface): name. From the list in the root script, so the rule and the app can't differ.
LIGHTS = {(vendor, product, interface): name for vendor, product, interface, name in
          re.findall(r"^(\w{4}) (\w{4}) 0(\w) ([\w-]+)", ROOT_SCRIPT.read_text(encoding="utf-8"), re.M)}

# job: (button, what will happen)
JOBS = {
    "access": ("Allow access", "This adds one system rule for the light controls of the devices V4 Lighting knows. "
                               "It does not give access to what you type."),
    "compiler": ("Install", "This installs the C compiler from your system's own packages, to build the light driver."),
    "sound": ("Install", "This installs the PulseAudio tools from your system's own packages."),
    "numpy": ("Install", "This installs NumPy from your system's own packages."),
    "tk": ("Install", "This installs Tk, which draws the window, from your system's own packages."),
}
if Path("/usr/bin/pacman").exists() and not any(Path("/var/lib/pacman/sync").glob("*.db")):
    # Only possible together with a full update, see setup-root.sh. Say so before the password.
    JOBS.update({job: (button, text + " This system has no package list yet, so all of it is updated too.")
                 for job, (button, text) in JOBS.items() if job != "access"})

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
    (r"returned error: 404|error: target not found|unknown trust|corrupted package",
     "The package list of this system is out of date. Update the system first:  sudo pacman -Syu  Then try again."),
    (r"dpkg was interrupted|[Uu]nmet dependencies|fix-broken install' ",
     "An earlier installation on this system was left unfinished. Repair it first:  sudo apt --fix-broken install"),
)


class SetupError(Exception):
    pass


def light_nodes():
    """Find the /dev nodes that carry lighting: {name in LIGHTS: path}, only for connected devices."""
    found = {}
    for entry in sorted(HIDRAW.glob("hidraw*")):
        try:
            text = (entry / "device/uevent").read_text()
        except OSError:
            continue  # unplugged just now
        identity = re.search(r"HID_ID=\w+:0000(\w{4}):0000(\w{4})", text)
        place = re.search(r"HID_PHYS=.*/input(\d+)$", text, re.M)
        name = identity and place and LIGHTS.get((identity[1].lower(), identity[2].lower(), place[1]))
        if name:
            found.setdefault(name, HIDRAW / entry.name / "node" if "V4_HIDRAW" in os.environ else Path("/dev") / entry.name)
    return found


@functools.lru_cache(maxsize=1)
def _driver_path():
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "v4-lighting"
    digest = hashlib.sha256((PACKAGE / "native/v4hid.c").read_bytes()).hexdigest()[:12]
    return cache / f"v4hid-{platform.machine()}-{digest}.so"


def build_driver():
    """Compile the driver on first use. The name holds a hash, so new source is always rebuilt."""
    path = _driver_path()
    if path.exists():
        return path
    compiler = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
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
                             "-o", str(temp), str(PACKAGE / "native/v4hid.c")], capture_output=True, text=True)
    if result.returncode:
        temp.unlink(missing_ok=True)
        raise SetupError("The light driver could not be built: " + _last_line(result.stderr))
    temp.replace(path)
    return path


def done(job):
    """Check the result itself, not whether an installer said it worked."""
    if job == "access":
        # A rule from an older version does not cover newer devices. That shows here, only if one is connected.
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
    last = (errors or lines or ["no details given"])[-1]
    cause = [line for line in errors if not line.startswith("V4: ")]
    return last.removeprefix("V4: ") + (f" ({cause[-1]})" if last.startswith("V4: ") and cause else "")


def by_hand(jobs):
    command = ["sh", str(ROOT_SCRIPT), *jobs]
    return shlex.join(["sudo", *command] if shutil.which("sudo") else ["su", "-c", shlex.join(command)])


def _explain(table, output, **words):
    return next((text.format(**words) for pattern, text in table if re.search(pattern, output, re.M)), None)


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
    possible = subprocess.run(["/bin/sh", str(ROOT_SCRIPT), "--check", *jobs], capture_output=True, text=True, errors="replace")
    if possible.returncode == 3:
        return f"This Linux distribution is not known to V4 Lighting. {_last_line(possible.stderr)}"
    if possible.returncode:
        return _last_line(possible.stderr)
    system = Path("/usr/bin/python3")
    if {"numpy", "tk"} & set(jobs) and system.exists() and Path(sys.executable).resolve() != system.resolve():
        start = shlex.join([str(system), str(PACKAGE.parent / "v4lighting.py")])
        return f"The app was started with {sys.executable}, which can't use the packages of this system. Start it with:\n{start}"
    if "compiler" in jobs:
        try:
            build_driver()
        except SetupError as error:
            if error.__cause__:  # there is a compiler, but no place for the result
                return str(error)
    return None


def as_root(jobs):
    """Ask for the password and let setup-root.sh do these jobs. Returns (worked, message for the user)."""
    command = ["/bin/sh", str(ROOT_SCRIPT), *jobs]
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
            result = subprocess.run(prefix + command, capture_output=True, text=True, errors="replace")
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


def run(jobs):
    """Install what is missing of these jobs. Returns (worked, message for the user)."""
    jobs = [job for job in jobs if not done(job)]
    if not jobs:
        return True, "Everything is already set up"
    refusal = _refusal(jobs)
    if refusal:
        return False, refusal
    worked, message = as_root(jobs)
    left = [job for job in jobs if not done(job)]
    if not worked or not left:
        return worked, message
    if left == ["access"]:
        return False, ("The rule is installed. Unplug the devices and plug them back in, or restart the computer, to finish."
                       if _at_the_computer() else
                       "The rule is installed. It gives access to the person logged in at the screen of this computer, and "
                       "that is not you now. Log in there to control the lights.")
    if left == ["compiler"]:
        try:
            build_driver()
        except SetupError as error:
            return False, str(error)
    return False, "Setup finished, but this is still missing: " + ", ".join(left)


def notify(message):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--app-name=V4 Lighting", f"--icon={PACKAGE / 'assets/icon.png'}", "V4 Lighting", message],
                       check=False, capture_output=True)


def offer(job):
    """Ask before the window can open: in the terminal, or else in a small dialog."""
    question = f"V4 Lighting is missing a part it needs to start. {JOBS[job][1]}"
    if sys.stdin and sys.stdin.isatty():
        try:
            agreed = input(f"{question}\nInstall it now? [Y/n] ").strip().lower() in ("", "y", "yes")
        except (EOFError, KeyboardInterrupt):
            print()
            agreed = False
    elif shutil.which("zenity"):
        agreed = subprocess.run(["zenity", "--question", "--title=V4 Lighting", "--width=420", f"--text={question}",
                                 "--ok-label=Install", "--cancel-label=Not now"], capture_output=True).returncode == 0
    else:
        notify(f"{question} In a terminal: {by_hand([job])}")
        agreed = False
    if not agreed:
        return False, f"Not installed. To do it later: {by_hand([job])}"
    return run([job])
