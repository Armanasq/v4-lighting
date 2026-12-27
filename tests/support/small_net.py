"""A network of its own for the pretended lights of tests/network_*_check.py, without Docker: two Linux network namespaces and a cable
between them. The app is at 10.213.78.1 in one, the lights are in the other. Neither has a way out, so no packet can reach a real network.

    from support import small_net             # before anything of v4: starts the check again inside, with folders of its own
    lamp = small_net.Lamp("govee", 11, "H6076", "pace=0.1")
    lamp.set("lose=1"); lamp.lines("got"); lamp.state(); small_net.end()
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBNET, INSIDE = "10.213.78.", "V4_SMALL_NET"

if INSIDE not in os.environ:
    with tempfile.TemporaryDirectory(prefix="v4-net-") as folder:
        env = {**os.environ, INSIDE: "1", "XDG_CONFIG_HOME": folder + "/config", "XDG_RUNTIME_DIR": folder + "/run", "PYTHONDONTWRITEBYTECODE": "1"}
        for name in ("config", "run"):
            os.mkdir(f"{folder}/{name}", 0o700)
        sys.exit(subprocess.run(["unshare", "-rn", "--kill-child", sys.executable, *sys.argv], env=env).returncode)
if [name for _, name in socket.if_nameindex()] != ["lo"]:
    sys.exit("This is not an empty network of its own, so nothing is started")
os.chdir(ROOT)
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]


def run(*command):
    subprocess.run(command, check=True)


_house = subprocess.Popen(["unshare", "-n", "--kill-child", "sh", "-c", "echo; exec sleep 600"], stdout=subprocess.PIPE)
_house.stdout.readline()  # now it has its own network
THERE = "nsenter", "-t", str(_house.pid), "-n"
run("ip", "link", "add", "lan0", "type", "veth", "peer", "name", "lan1")
run("ip", "link", "set", "lan1", "netns", str(_house.pid))
run("ip", "addr", "add", SUBNET + "1/24", "brd", "+", "dev", "lan0")
for where, card in (((), "lo"), ((), "lan0"), (THERE, "lo"), (THERE, "lan1")):
    run(*where, "ip", "link", "set", card, "up")
lamps = []


class Lamp:
    """One of the fake_*.py lights at an address of its own. What it says is in self.log: [time, kind, ...]."""
    def __init__(self, family, number, *what):
        self.address, self.log, self.count = f"{SUBNET}{number}", [], 0
        run(*THERE, "ip", "addr", "replace", self.address + "/24", "brd", "+", "dev", "lan1")
        self.process = subprocess.Popen([*THERE, sys.executable, "-u", str(ROOT / f"tests/support/fake_{family}.py"), self.address, *map(str, what)],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        lamps.append(self)
        threading.Thread(target=self._read, daemon=True).start()
        end = time.monotonic() + 5
        while not self.lines("ready"):
            if time.monotonic() > end or self.process.poll() is not None:
                sys.exit(f"  FAIL the pretended {family} light does not start")
            time.sleep(.02)

    def _read(self):
        for line in self.process.stdout:
            self.log.append(json.loads(line))

    def set(self, line):
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()

    def lines(self, kind, since=0.):
        return [line for line in list(self.log) if line[1] == kind and line[0] >= since]

    def state(self):
        before = len(self.lines("state"))
        self.set("state=1")
        end = time.monotonic() + 3
        while len(self.lines("state")) == before and time.monotonic() < end:
            time.sleep(.01)
        return self.lines("state")[-1][2]


def crash(ids, color, lit, reboot):
    """Another run of the app shows one color on these lights and is killed when `lit` is true, which is returned. A reboot takes along what
    the runtime folder held."""
    code = ("import sys, time; sys.path[:0] = ['.', 'tests']; import network_check as n; r = n.Runner(); "
            f"r.pictures.update(dict.fromkeys({list(ids)!r}, lambda c, s: bytes({color!r}) * (s // 3))); time.sleep(60)")
    process = subprocess.Popen([sys.executable, "-c", code])
    end, seen = time.monotonic() + 9, False
    while not seen and time.monotonic() < end:
        time.sleep(.05)
        seen = lit()
    process.kill()
    process.wait()
    time.sleep(.5)  # no app is there again before a light has answered the last message of the killed one, but a check would be
    for file in Path(os.environ["XDG_RUNTIME_DIR"]).rglob("*") if reboot else ():
        if not file.is_dir():
            file.unlink()
    return seen


def end(name, failed):
    """Stops the lights and tells the result."""
    for lamp in lamps:
        lamp.process.kill()
    _house.kill()
    print(f"{name} check: {'FAIL: ' + '; '.join(failed) if failed else 'PASS'}")
    sys.exit(bool(failed))
