#!/usr/bin/env python3
"""Checks the lights on the network against pretended ones in containers:  python3 tests/network_check.py [part ...]

Needs Docker. Everything happens in a private Docker network without a way out; nothing is sent to the real one.
The WLED light is WLED 0.15.1's own receiver, compiled from its unchanged source, so WLED decides what a packet
means and when it returns to normal. Its web answer is the sample from WLED's documentation.

Pass criteria, written before the first run. All must hold, in under 60 s once the images are there (on eight cores or more):

local     private files are 0600 in a 0700 folder and a removed light takes its key along; only numeric private IPv4
          addresses are accepted; an id holds neither address nor hardware address and is stable; strips can be laid
          out by core/desk.py; a damaged file gives no light and no crash; 20000 damaged mDNS packets raise only what
          search() catches
wled      search finds the lights by WLED's mDNS name; adding one gives the name, version, chip and hardware address
          that the documentation's sample has, each with its source; WLED decodes exactly the bytes drawn: 300 LEDs,
          1000 LEDs and a 16 x 16 matrix; 300 LEDs at 60 frames/s: at least 55 arrive each second, under 10% of one
          core and under 1 ms for each; a still picture needs at most 3 packets/s and stays; release() returns to
          normal within 0.3 s; after kill -9 it returns by itself within 11 s; HTTP was only ever GET /json/info, and GET /json/cfg once for each light that is added;
          a light that ignores live colors is reported as such, one with new LEDs or another identity is not lit
strobe    20 changes per second between black and white arrive as at most 3 flashes in any second; 2 flashes per
          second arrive unchanged
vanish    one light is unplugged while two are lit: the other keeps 55 frames/s with no gap over 0.1 s; within 20 s the
          first is "Off or unreachable", then costs under 1% of a core; back within 10 s of being plugged in again.
          Written on 25 December 2026, before the first run: a light that is unplugged for 5 s stays in real-time mode the whole time.
          WLED that is off itself switches the relay of its power supply when real-time mode ends (button.cpp, handleIO())
quiet     recorded on the wire: nothing is sent with no light added, only the questions of tests/searches/ in a search, only the added
          light after that, nothing after it is removed
          Changed on 25 December 2026. Before, a search could ask only the mDNS group. Some makers document other ways in which their lights
          are found, so the requirement is now: to 224.0.0.251, to 239.255.255.250 and to the broadcast address of the own network, each
          question of tests/searches/ goes to its documented port with exactly its documented bytes, twice for each search, and nothing
          else goes anywhere. No address is tried in turn, and no question names this app, the computer or the user. The check also
          sends one packet to an address, one to a wrong port, and searches without the button: each must be noticed
banlanx   the SP548E code, lit by the real devices/hub.py against a pretended controller in the same process (no Bluetooth):
          of all commands 0 to 255 with up to 5 values only the six allowed ones can be sent, none that sets it up; 20000
          damaged answers raise only ValueError; an answer that loses a part is asked for again, 4 times at most; when an answer takes 0.225 s, as measured on the real one, the
          planned delay is 0.1625 s within 0.03 s, also when the middle or last part of the first answer is lost; colors that change 30 times a second are sent at most twice per
          second, unchanged ones never again, black always; an effect of its own runs undisturbed until it is ended; it gets back what it showed, a color or an effect, also when
          the run before was killed; a lost connection is reported and comes back; its address is neither in the
          id nor in what the hub publishes or logs; without GLib a search still works and says why.
          A look that comes near an effect of its own starts it with 4 messages, with at most 2 colors before and none after;
          brightness moved 30 times a second sends 1 message once it rests; it goes dark when all lights do, and takes our
          colors for a look without a match and, within 5 s, when the user switches the effects off. Length, LEDs per metre and chip
          spacing are kept, have limits, survive adding the strip again, and are never sent.
          tests/hardware/strip_storage.py says STEADY, EACH, NEVER or UNCLEAR for a controller that stores a color that stays, each
          one, none, or something else, and UNCLEAR without a cut or with an early one; the first thing sent after the cut is the
          question for the state; the strip gets back what it showed
          The same controller when its answer has the table of 14 pieces, for a strip of 87 chips that was added before we knew that:
          it is stored and has 87 lights within 10 s; 6 blue and 50 red arrive as 5 dark, 1 blue, 43 dark, 1 red, the rest dark; a dot
          that takes a chip each 1/30 s arrives as one chip, at least 60 of 87, never one behind the last; a rainbow arrives as 13 pieces
          of 87 chips, no color off by more than 60 of 255 as on a screen (13 even steps of 1530 / 13 are 59 at most from their middle);
          a picture that stays is sent again after 0.8 to 1.3 s, always (2 s would store it); 1000 chips fit; nothing but a table
          follows an unconfirmed table; when a confirmation takes 90 ms, as on the real link at first, so that it has 22.2 turns a second,
          18 to 22.2 pictures a second are sent, and 45 to 60 when it takes 30 ms; its speed is 10 before the first table and
          stays so, as it leaves out 10 - speed passes of 41 ms before it draws a table (its own speed 4 comes back at the end); a rainbow that flows through 87 chips in 11 s changes
          no chip by more than a tenth of its light, as on a screen, from table to table, in 99 of 100 (it wants .02); it shows its own table, color and mode again at the end, also after a kill
pixels    WLED's receiver decodes DDP, E1.31 and Art-Net of 600 LEDs (4 universes) exactly as drawn, at 35 frames/s or more and,
          as E1.31 demands, at most 44; a zigzag matrix arrives with its odd rows turned; a still picture stays; the lights
          are normal within 3 s of release(); wrong sizes, protocols and universes are refused with a text; a controller that
          is not there is reported as unreachable
hue       (only when named; the bridge is diyHue, whose DTLS end is OpenSSL's own) search finds it; before its button is
          pressed adding is refused with what to do and nothing is saved; then it offers one area and three lamps; the
          key is in no answer, id or log; red, green and blue drawn left and right are what the bridge shows left and
          right within 0.5 s; 45 to 51 packets/s leave for the stream; a single lamp gets at most 4 changes/s and ends
          within 0.02 of the CIE color; an unchanged picture outlives the bridge's limit of 10 s; after release() and
          also after kill -9 and one more run each lamp shows what it did before; a bridge with another certificate
          gets no key; after removing all its lights the key is gone. Written on 25 December 2026, before the first run: a single lamp
          that is switched off elsewhere during a moving picture does not come on again in the next 6 s, is told as "Switched off"
          within 17 s, and is lit again within 17 s of being switched on there; a stream that someone else ends does not start again in
          the next 8 s, also not when that one then starts his own, and is told within 7 s; a test starts it again; one that ran out
          while the bridge was out of reach for 12 s starts again by itself within 20 s
homeassistant (only when named; the program is Home Assistant itself with its demonstration lights) search finds it; without a
          token and with a wrong one adding is refused with what to do and nothing is saved; with the user's token it offers
          exactly the lights that Home Assistant lists; what is drawn on a color, a white and an RGBW light is what Home
          Assistant's other interface (REST) tells, exactly in brightness and within 2 of 255 per channel; at most 1.2 calls/s and light;
          the connection lives longer than its heartbeat of 55 s; after release() and also after kill -9 and one more run all
          lights are as before: off, a color, a white (also an effect, but these lights never lose theirs, so that proves nothing); when Home Assistant stops, that is told, and when it runs again the light
          is lit again by itself; the token is in no answer, id or log and gone after the last light. Written on 25 December 2026, before the
          first run: a light that is switched off elsewhere, with the same account, during a moving picture and during one that blinks
          between black and a color, does not come on again in the next 6 s, is told as "Switched off" within 3 s, and is lit again
          within 17 s of being switched on there
hostile   a slow drip, an endless, a too long, a deeply nested, a random answer, a redirect, 1e99 LEDs and wrong types are
          each refused with a text within 4 s, by a bridge within 9 s and without the token; the redirect is not followed; a hostile name is cut to plain text; garbage
          during a search neither stops it nor adds anything
"""
import fcntl
import getpass
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from support import searches

ROOT = Path(__file__).resolve().parent.parent
NET, SUBNET, APP = "v4net-check", "10.213.77.", "python:3.10-slim"
LABEL = "v4-network-check"
LIGHTS = {  # name: (last part of its address, what fake_lights.py is started with)
    "strip": (11, ("wled", "300")), "long": (12, ("wled", "1000", "Shelf")), "matrix": (13, ("wled", "256", "Wall", "16x16")),
    "deaf": (14, ("wled", "30", "Deaf", "", "0")), "killed": (15, ("wled", "30", "Killed")), "strobe": (16, ("wled", "30")),
    "stays": (17, ("wled", "300")), "goes": (18, ("wled", "300", "Goes")), "quiet": (19, ("wled", "30")),
    "ddp": (27, ("wled", "600")), "sacn": (28, ("wled", "600")), "artnet": (29, ("wled", "600")), "zigzag": (30, ("wled", "50")),
    "hostile": (26, ("hostile",)), "hue": (31, ("diyhue.sh",)), "home": (32, ("homeassistant.sh",)),
}
PROGRAMS = {  # other projects' own programs, as their images; never downloaded here
    "hue": ("diyhue/core:latest", "-e", f"IP={SUBNET}31", "-e", "MAC=12:34:56:78:90:12"),
    "home": ("ghcr.io/home-assistant/home-assistant:stable",),
}
AT = {name: SUBNET + str(number) for name, (number, _) in LIGHTS.items()}
PARTS = {"local": (), "wled": ("strip", "long", "matrix", "deaf", "killed"), "strobe": ("strobe",), "vanish": ("stays", "goes"),
         "quiet": ("quiet",), "hostile": ("hostile",), "banlanx": (),
         "pixels": ("ddp", "sacn", "artnet", "zigzag"), "hue": ("hue",),
         "homeassistant": ("home",)}
HEAVY = {"hue", "homeassistant"}  # one at a time, and only when named
WLED = "https://raw.githubusercontent.com/wled/WLED/v0.15.1/wled00/"
DOCS = "https://raw.githubusercontent.com/wled/WLED-Docs/346ad5a9b709d04a8f3c3856efd1c5e747f1c722/docs/interfaces/json-api.md"
# By address, so that Docker itself fetches them: package indexes are slow or unreachable from some build containers.
WHEELS = " ".join("https://files.pythonhosted.org/packages/" + name for name in (
    "e1/16/7f7c5cee5279afe2a6a8b9657de9a587ccb34168d7c99acc6d2b40b9d87e/"
    "zeroconf-0.148.0-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
    "9c/1f/19ebc343cc71a7ffa78f17018535adc5cbdd87afb31d7c34874680148b32/ifaddr-0.2.0-py3-none-any.whl"))
DOCKERFILE = f"""FROM python:3.12-slim
RUN apt-get update -qq && apt-get install -qqy --no-install-recommends g++ >/dev/null
ADD {WHEELS} /wheels/
RUN pip install -q --no-index /wheels/*.whl
ADD {WLED}udp.cpp {WLED}e131.cpp {WLED}src/dependencies/e131/ESPAsyncE131.cpp {WLED}src/dependencies/e131/ESPAsyncE131.h /wled/
ADD {DOCS} /wled/
COPY wled_receiver.cpp extract_wled.py /wled/
RUN cd /wled && python extract_wled.py . . && g++ -std=c++17 -O1 -w -I. wled_receiver.cpp -o wled
"""

TOOLS = "v4net-tools:" + hashlib.sha256(b"".join([DOCKERFILE.encode(), *(  # built, and downloaded, only once for the same content
    (ROOT / "tests/support" / name).read_bytes() for name in ("wled_receiver.cpp", "extract_wled.py"))])).hexdigest()[:12]


# On the host: containers

def docker(*arguments, check=True, **options):
    return subprocess.run(["docker", *arguments], check=check, capture_output=True, text=True, **options).stdout.strip()


def clean():
    for number in docker("ps", "-aq", "--filter", f"label={LABEL}").split():
        docker("rm", "-f", number, check=False)
    docker("network", "rm", NET, check=False)


def run(part):
    """One part in a container of its own. It prints its results, and "DO ..." when it needs something from here."""
    process = subprocess.Popen(
        ["docker", "run", "--rm", "-i", "--label", LABEL, "--name", f"v4net-{part}", "--network", NET, "-v", f"{ROOT}:/app:ro",
         "-w", "/app", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "XDG_CONFIG_HOME=/tmp/config", "-e", "XDG_RUNTIME_DIR=/tmp",
         APP, "python", "tests/network_check.py", "--inside", part],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines, bad = [], 0
    for line in process.stdout:
        if line.startswith("DO "):
            action, name, *command = line.split(maxsplit=3)[1:]
            if action == "restart":
                docker("restart", "-t", "10", f"v4net-light-{name}")
            elif action == "exec":
                docker("exec", f"v4net-light-{name}", "sh", "-c", command[0])
            else:
                docker("network", *(("disconnect", NET) if action == "unplug" else ("connect", "--ip", AT[name], NET)), f"v4net-light-{name}")
            process.stdin.write("done\n")
            process.stdin.flush()
        else:
            lines.append(line.rstrip())
            bad += line.startswith("  FAIL")
    code = process.wait()
    if code and not bad:
        lines.append(f"  FAIL {part} ended with {code}")
    print(f"{part}\n" + "\n".join(lines), flush=True)
    return bool(code or bad)


def main(parts):
    alone = open(Path(tempfile.gettempdir()) / f"{NET}-{os.getuid()}.lock", "w")  # another run, also from another copy, has the same names
    fcntl.flock(alone, fcntl.LOCK_EX)
    clean()
    if not docker("images", "-q", TOOLS):
        for wait in 0, 10, 60, 180, 300:  # GitHub, PyPI and Docker sometimes answer with 503, once for longer than 70 s
            time.sleep(wait)
            build = subprocess.run(["docker", "build", "-q", "--label", LABEL, "-t", TOOLS, "-f", "-", str(ROOT / "tests/support")],
                                   input=DOCKERFILE, text=True, capture_output=True)
            if not build.returncode:
                break
        else:
            sys.exit("Could not build the pretended lights:\n" + build.stderr[-2000:])
    start = time.monotonic()
    try:
        # Not a bridge: where the host filters bridged packets, the containers would not reach each other.
        docker("network", "create", "--driver", "macvlan", "--internal", "--subnet", SUBNET + "0/24", "--label", LABEL, NET)

        def light(name):
            if name in PROGRAMS:
                image, *options = PROGRAMS[name]
                docker("run", "-d", "--pull", "never", "--label", LABEL, "--name", f"v4net-light-{name}", "--network", NET, "--ip", AT[name],
                       "-v", f"{ROOT}/tests/support/bridges:/support:ro", *options, "--entrypoint", "sh", image, "/support/" + LIGHTS[name][1][0])
                return
            docker("run", "-d", "--label", LABEL, "--name", f"v4net-light-{name}", "--network", NET, "--ip", AT[name],
                   "-v", f"{ROOT}/tests/support:/support:ro", TOOLS, "python", "-u", "/support/fake_lights.py", *LIGHTS[name][1])
        with ThreadPoolExecutor(12) as pool:
            list(pool.map(light, [name for part in parts for name in PARTS[part]]))
            bad = sum(pool.map(run, parts))
    finally:
        clean()
    took = time.monotonic() - start
    if took >= 60 and set(parts) == set(PARTS) - HEAVY and (os.cpu_count() or 1) >= 8:  # a build server with two cores takes as long as it takes
        bad += 1
        print(f"  FAIL time: {took:.0f} s, and it should take less than 60")
    print(f"Network check: {'FAIL' if bad else 'PASS'}, {', '.join(parts)}, {took:.0f} s")
    return bool(bad)


# In the container: helpers

failed = []


def check(what, good, told=""):
    failed.extend([] if good else [what])
    print(f"  {'ok  ' if good else 'FAIL'} {what}{f'  [{told}]' if told != '' else ''}", flush=True)


def host(request):
    print("DO " + request, flush=True)
    sys.stdin.readline()


def events(name, path="/events"):
    """What happened at a pretended light."""
    import urllib.request
    end = time.monotonic() + 15
    while time.monotonic() < end:
        try:
            with urllib.request.urlopen(f"http://{AT[name]}:8099{path}", timeout=3) as answer:
                return json.load(answer)
        except OSError:
            time.sleep(.1)  # it is still starting
    raise SystemExit(f"  FAIL the pretended light {name} does not start")


def helper(**ask):
    """The same way as a window: a process with JSON in and out."""
    done = subprocess.run([sys.executable, "-m", "v4.devices.network"], input=json.dumps(ask), capture_output=True, text=True)
    return json.loads(done.stdout) if done.returncode == 0 else {"error": "crashed: " + done.stderr[-500:]}


def add(name):
    events(name)
    answer = helper(do="add", family="wled", address=AT[name])
    return next(light for light in answer["lights"] if light["id"] == answer["added"])


class Runner:
    """What devices/hub.py does: asks find() again and again, and draws on each light from its own thread."""
    def __init__(self):
        self.lights, self.pictures, self.stop, self.spent = {}, {}, False, {}
        self.threads = [threading.Thread(target=self.look, daemon=True)]
        self.threads[0].start()

    def look(self):
        from v4.devices import network
        while not self.stop:
            for light in network.find(set(self.lights), {}):
                self.lights[light.device.id] = light
                light.careful(moving=True)  # its user lets it show moving pictures. What it gets before that is in network_lamps_check.py, "kept"
                self.threads.append(threading.Thread(target=self.work, args=(light,), daemon=True))
                self.threads[-1].start()
            time.sleep(.2)

    def work(self, light):
        size, count, due = light.device.rows * light.device.columns * 3, 0, time.monotonic()
        try:
            while not self.stop:
                picture = self.pictures.get(light.device.id)
                if picture:
                    light.draw(picture(count, size))
                    count += 1
                    self.spent[light.device.id] = count, time.thread_time()
                due = max(due + 1 / light.fps, time.monotonic() - .05)
                time.sleep(max(0, due - time.monotonic()))
        except OSError:
            self.lights.pop(light.device.id)
        light.release()

    def close(self):
        self.stop = True
        for thread in self.threads:
            thread.join(3)


def wait(condition, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(.02)
    return False


def noise(count, size):
    """Another picture for every frame, all about equally bright."""
    import random
    return random.Random(count).randbytes(size)


def shown(name):
    return [(line[0], line[2], line[3]) for line in events(name) if line[1] == "show"]


# In the container: the parts

def in_local():
    import random
    import stat
    import struct
    from v4.core import desk, secrets
    from v4.devices.network import discovery, light, net, store
    entry = {"id": store.ident("wled", "aabbccddeeff"), "family": "wled", "address": "10.1.2.3", "port": 80, "name": "A", "count": 60,
             "length": 1000, "door": "x"}
    store.put(entry)
    store.set_key("x", {"token": "SECRET"})
    modes = [stat.S_IMODE((secrets.folder() / name).stat().st_mode) for name in ("", store.LIGHTS, store.KEYS)]
    check("files are private", modes == [0o700, 0o600, 0o600], [oct(mode) for mode in modes])
    check("the key is only in its own file", "SECRET" not in (secrets.folder() / store.LIGHTS).read_text())
    store.remove(entry["id"])
    check("a removed light takes its key along", "SECRET" not in (secrets.folder() / store.KEYS).read_text())
    check("the id is stable and says nothing", store.ident("wled", "aabbccddeeff") == entry["id"] and len(entry["id"]) == 17
          and not any(part in entry["id"] for part in ("aabb", "ddee", "10.1")), entry["id"])

    def accepted(address):
        try:
            return bool(net.local(address))
        except ValueError:
            return False
    wrong = ["8.8.8.8", "172.32.0.1", "192.169.1.1", "100.64.0.1", "224.0.0.1", "0.0.0.0", "255.255.255.255", "::1", "localhost",
             "10.0.0.1:80", "10.0.0.1/x", "10.0.0.1 ", "0x0a000001", "010.0.0.1", "", None, 7, "192.168.1.255"]
    right = ["10.0.0.1", "172.16.3.4", "192.168.1.40", "169.254.7.7"]
    check("only private addresses", all(map(accepted, right)) and not any(map(accepted, wrong)), [a for a in wrong if accepted(a)])

    device = light.place(entry)
    data = {**desk.DEFAULT, "arrangements": {"My desk": {"width": 1400, "depth": 700, "devices": [
        {"id": device.id, "x": 0, "y": 0, "angle": 0, "on": True, "length": 3000, "bends": [1000]}]}}}
    laid, _ = desk.places(data, [device])[device.id]
    check("a strip can be made longer and bent on the desk", device.kind == "strip" and len(laid.leds) == 60
          and 990 < laid.width < 1010 and 1990 < laid.height < 2010, f"{laid.width:.0f} x {laid.height:.0f} mm")
    good = {**entry, "id": "wled:0", "count": 256, "rows": 16, "length": 160}
    grid = light.place(good)
    check("a matrix has its rows", (grid.rows, grid.columns, round(grid.height)) == (16, 16, 160))

    for damaged in ("", "[", "[]", '{"lights": 7}', json.dumps({"lights": [7, {}, {**good, "address": "8.8.8.8"}, {**good, "count": 1e99},
                                                                          {**good, "name": "a\nb"}, {**good, "rows": 7}]})):
        (secrets.folder() / store.LIGHTS).write_text(damaged)
        if store.lights():
            check("a damaged file gives no light", False, damaged[:60])
    (secrets.folder() / store.LIGHTS).write_text(json.dumps({"lights": [7, good]}))
    check("damaged entries are dropped, good ones stay", [e["id"] for e in store.lights()] == ["wled:0"])

    label = b"\5_wled\4_tcp\5local\0"
    record = (struct.pack(">6H", 0, 0x8400, 0, 2, 0, 0) + label + struct.pack(">HHIH", 12, 1, 9, 7) + b"\4Lamp\xc0\x0c"
              + b"\4Lamp\xc0\x0c" + struct.pack(">HHIH", 33, 1, 9, 8) + struct.pack(">HHH", 0, 0, 80) + b"\xc0\x0c")
    check("a correct mDNS packet is read", [(s["name"], s["port"]) for s in discovery.services(record)] == [("Lamp", 80)])
    chance, start = random.Random(1), time.monotonic()
    for _ in range(20000):
        data = bytearray(record)
        for _ in range(chance.randint(1, 6)):
            data[chance.randrange(len(data))] = chance.randrange(256)
        try:
            discovery.services(bytes(data[:chance.randint(0, len(data))]))
        except (ValueError, IndexError, struct.error):
            pass  # what search() catches; anything else ends this check
    check("20000 damaged mDNS packets", time.monotonic() - start < 10, f"{time.monotonic() - start:.1f} s")


def in_wled():
    for name in PARTS["wled"]:
        events(name)
    found = helper(do="search").get("found", [])
    check("search finds all five", {f["address"] for f in found} >= {AT[name] for name in PARTS["wled"]} and not any(f["added"] for f in found),
          len(found))
    # The values of WLED's documentation; the containers only replace the name, the number of LEDs and the hardware address.
    strip = add("strip")
    facts = {name: value for name, value, source in strip["facts"] if source == "WLED on the light"}
    check("the light's own facts", facts == {"Name": "Desk strip", "Product": "WLED DIY light", "Firmware": "0.15.0", "Chip": "esp8266",
                                             "LEDs": "300", "Hardware address": "0ad54d0bbeef"}, facts)
    check("the assumed length says so", [f[2].startswith("assumed") for f in strip["facts"] if f[0] == "Length"] == [True] and strip["length"] == 5000)
    ids = {name: add(name)["id"] for name in ("long", "matrix", "deaf")} | {"strip": strip["id"]}
    check("search knows the added ones", sum(f["added"] for f in helper(do="search")["found"]) == 4)
    check("test without the service", "delay_ms" in helper(do="test", id=ids["matrix"]).get("tested", {}))
    seen = {picture[:6] for _, _, picture in shown("matrix")}
    check("its colors arrived", {"c80000", "00c800", "0000c8"} <= seen, seen)

    runner, drawn = Runner(), {name: set() for name in ids}

    def recorded(name):
        def picture(count, size):
            frame = noise(count, size)
            drawn[name].add(frame.hex())
            return frame
        return picture
    runner.pictures = {number: recorded(name) for name, number in ids.items()}
    wait(lambda: len(runner.lights) == 4 and all(light.online for light in runner.lights.values()), 5)
    time.sleep(1)
    light = runner.lights[ids["strip"]]
    before, cpu, start = runner.spent[ids["strip"]], time.process_time(), time.monotonic()
    time.sleep(3)
    after, cpu, took = runner.spent[ids["strip"]], time.process_time() - cpu, time.monotonic() - start
    each = 1000 * (after[1] - before[1]) / (after[0] - before[0])
    # The random pictures are made on the same threads, so measure them and take them off.
    start_noise = time.thread_time()
    for i in range(200):
        noise(i, 900).hex()
    each -= 5 * (time.thread_time() - start_noise)
    for name, mode in (("strip", "udp"), ("long", "ddp"), ("matrix", "udp")):
        arrived = shown(name)
        window = [p for t, m, p in arrived if start <= t < start + took and m == mode]
        exact = [p in drawn[name] for p in window]
        check(f"{name}: WLED shows exactly what was drawn", len(window) > 100 and all(exact), f"{sum(exact)} of {len(exact)} pictures, {mode}")
        check(f"{name}: 60 frames per second arrive", len(window) / took >= 55, f"{len(window) / took:.1f}")
    share = each * light.fps / 1000
    check("300 LEDs at 60 frames/s are cheap", each < 1 and share < .1, f"{each:.3f} ms per frame, {100 * share:.1f}% of a core")
    check("the state is honest", light.state == "Lit" and runner.lights[ids["deaf"]].state.startswith("Ignores live colors"),
          runner.lights[ids["deaf"]].state)
    check("the delay is known", .003 < light.lead < .05, f"{1000 * light.lead:.1f} ms")

    still = noise(0, 900)
    runner.pictures[ids["strip"]] = lambda count, size: still
    time.sleep(1)
    start = time.monotonic()
    time.sleep(3)
    late = [line for line in events("strip") if line[0] >= start]
    check("a still picture stays with few packets", 0 < len(late) <= 9 and all(line[1] == "show" for line in late), f"{len(late)} in 3 s")
    renamed = helper(do="rename", id=ids["strip"], name="Behind the\ndesk")
    check("rename", "Behind the desk" in [light["name"] for light in renamed["lights"]])
    wait(lambda: ids["strip"] in runner.lights and runner.lights[ids["strip"]].device.name == "Behind the desk", 3)
    check("the service follows a new name", wait(lambda: getattr(runner.lights.get(ids["strip"]), "online", False), 3))
    time.sleep(.3)
    end = time.monotonic()
    runner.close()
    time.sleep(.5)
    for name in ("strip", "long"):
        normal = [line[0] - end for line in events(name) if line[1] == "normal" and line[0] >= end]
        check(f"{name}: normal again after release", bool(normal) and normal[0] < .3 and events(name)[-1][1] == "normal",
              f"{normal[0]:.2f} s" if normal else "never")

    killed = add("killed")
    code = ("import sys, time; sys.path.insert(0, 'tests'); import network_check as n; r = n.Runner(); "
            f"r.pictures[{killed['id']!r}] = n.noise; print('lit', flush=True); time.sleep(60)")
    process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
    process.stdout.readline()
    lit = wait(lambda: len(shown("killed")) > 30, 5)
    process.kill()
    end = time.monotonic()
    process.wait()
    wait(lambda: events("killed")[-1][1] == "normal", 12)
    normal = [line[0] - end for line in events("killed") if line[1] == "normal"]
    check("normal again by itself after kill -9", lit and bool(normal) and normal[-1] < 11, f"{normal[-1]:.2f} s" if normal else "never")

    events("killed", "/set/count=31")
    check("a light with new LEDs is not lit", "31 LEDs" in helper(do="test", id=killed["id"]).get("error", ""))
    from v4.devices.network import store
    entry, = (e for e in store.lights() if e["id"] == killed["id"])
    store.put({**entry, "address": AT["deaf"]})
    check("another light at the same address is not lit", "Another light" in helper(do="test", id=killed["id"]).get("error", ""))
    web = {name: [tuple(line[2:]) for line in events(name) if line[1] == "web"] for name in PARTS["wled"]}
    requests = {one for asked in web.values() for one in asked}
    check("only GET /json/info was asked, and /json/cfg", requests == {("GET", "/json/info", ""), ("GET", "/json/cfg", "")}, requests)
    check("/json/cfg once, when a light is added", max(asked.count(("GET", "/json/cfg", "")) for asked in web.values()) == 1, {name: len(asked) for name, asked in web.items()})


def in_strobe():
    number, runner = add("strobe")["id"], Runner()

    def flashes(half):
        runner.pictures[number] = lambda count, size: (b"\xff" if count // half % 2 else b"\0") * size
        wait(lambda: shown("strobe"), 5)
        time.sleep(1)
        start = time.monotonic()
        time.sleep(3)
        steps, last = [], None
        for at, _, picture in shown("strobe"):
            if picture != last and at >= start:
                steps.append(at)
            last = picture
        return steps
    fast, slow = flashes(3), flashes(15)
    fast = max((sum(at <= other < at + 1 for other in fast) / 2 for at in fast), default=0)
    apart = [b - a for a, b in zip(slow, slow[1:])]  # not counted per second: a fifth change can fall into the same second
    runner.close()
    check("a strobe is slowed to 3 flashes per second", 0 < fast <= 3, fast)
    check("2 flashes per second pass", len(apart) >= 10 and all(.2 < gap < .3 for gap in apart),
          f"{len(slow)} changes, {1000 * min(apart, default=0):.0f} to {1000 * max(apart, default=0):.0f} ms apart")


def in_vanish():
    stays, goes, runner = add("stays")["id"], add("goes")["id"], Runner()
    runner.pictures = {stays: noise, goes: noise}
    wait(lambda: len(shown("goes")) > 30 and len(shown("stays")) > 30, 5)
    start, lamp = time.monotonic(), runner.lights[goes]
    host("unplug goes")
    check("a light that vanished is noticed", wait(lambda: lamp.state == "Off or unreachable", 20), f"{time.monotonic() - start:.1f} s, {lamp.state}")
    before, begin = runner.spent[goes][1], time.monotonic()
    time.sleep(3)
    share = (runner.spent[goes][1] - before) / (time.monotonic() - begin)
    check("and then costs nothing", share < .01, f"{100 * share:.2f}% of a core")
    host("plug goes")
    back = time.monotonic()
    good = wait(lambda: lamp.online and any(at > back for at, *_ in shown("goes")[-3:]), 10)
    check("it is lit again by itself", good, f"{time.monotonic() - back:.1f} s")
    end = time.monotonic()
    times = [at for at, *_ in shown("stays") if start <= at < end]
    gap = max(b - a for a, b in zip(times, times[1:]))
    check("the other light never waited for it", len(times) / (end - start) >= 55 and gap <= .1,
          f"{len(times) / (end - start):.1f} frames/s, longest gap {1000 * gap:.0f} ms")
    start = time.monotonic()
    host("unplug stays")
    time.sleep(5)
    host("plug stays")
    back = time.monotonic()
    good = wait(lambda: any(at > back for at, *_ in shown("stays")[-3:]), 10)
    ended = [f"{at - start:.1f} s" for at, what, *_ in events("stays") if what == "normal" and at > start]
    check("a loss of 5 s does not end real-time mode, so no relay switches", good and not ended, (f"lit again after {time.monotonic() - back:.1f} s", ended))
    runner.close()


class Recorder:
    """Every packet that this container sends: where to, or for ARP which address it looks for."""
    def __init__(self):
        import socket
        self.sock, self.stop, self.seen = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)), False, set()
        self.answers, self.packets, self.last = 0, [], []  # last: [(address, port, bytes)] of what take() returned
        self.sock.settimeout(.1)
        self.thread = threading.Thread(target=self.listen, daemon=True)
        self.thread.start()

    def listen(self):
        import socket
        while not self.stop:
            try:
                data, (_, _, direction, *_) = self.sock.recvfrom(65535)
            except TimeoutError:
                continue
            if direction != 4 or data[:6] == bytes(6):  # only what goes out, and not to ourselves
                continue
            kind = data[12:14]
            if kind == b"\x08\x06" and (data[20:22] == b"\0\2" or data[28:32] == data[38:42]):
                self.answers += 1  # the system tells its own address, to one who asked or to all after it started
                continue
            self.seen.add(socket.inet_ntoa(data[30:34]) if kind == b"\x08\x00" else
                          "ARP " + socket.inet_ntoa(data[38:42]) if kind == b"\x08\x06" else "other " + kind.hex())
            if kind == b"\x08\x00":
                at, goal = 14 + 4 * (data[14] & 15), socket.inet_ntoa(data[30:34])
                self.packets.append((goal, int.from_bytes(data[at + 2:at + 4], "big"), data[at + 8:at + int.from_bytes(data[at + 4:at + 6], "big")])
                                    if data[23] == 17 else (goal, {2: "IGMP"}.get(data[23], data[23]), b""))
            elif kind != b"\x86\xdd":
                self.packets.append((socket.inet_ntoa(data[38:42]) if kind == b"\x08\x06" else "?", kind.hex(), b""))

    def take(self):
        time.sleep(.3)
        self.last, self.packets = self.packets, []
        seen, self.seen = {s for s in self.seen if s != "other 86dd"}, set()  # IPv6 is the system's own chatter
        return seen


def in_quiet():
    events("quiet")
    recorder = Recorder()
    recorder.take()
    helper(do="lights")
    runner = Runner()
    time.sleep(2)
    seen = recorder.take()
    check("nothing is sent before a light is added", not seen, seen or f"{recorder.answers} ARP notes by the system about its own address")
    found = helper(do="search")["found"]
    seen = recorder.take()
    broadcast = SUBNET + "255"
    odd = searches.wrong(recorder.last, broadcast)
    check("a search asks only what is documented", found and not odd, odd or seen)
    names = [name.lower().encode() for name in ("v4", "lighting", socket.gethostname(), getpass.getuser())]
    asked = {packet[2] for packet in recorder.last}
    check("no question names this app, the computer or the user", asked and not [q for q in asked for name in names if name in q.lower()], len(asked))
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        question = next(packet for packet in searches.allowed(broadcast) if packet[0] == broadcast)
        # in this order, for the system asks for a missing address (ARP) three times, a second apart
        for name, goal in ("a wrong port", (broadcast, question[1] + 1)), ("an address in turn", (SUBNET + "50", question[1])):
            helper(do="search")
            sock.sendto(question[2], goal)
            recorder.take()
            check(f"noticed: {name}", len(searches.wrong(recorder.last, broadcast)) == 1, searches.wrong(recorder.last, broadcast))
    helper(do="search")
    recorder.take()
    check("noticed: a search without the button", len(searches.wrong(recorder.last, broadcast, 0)) >= len(searches.allowed(broadcast)))
    number = helper(do="add", family="wled", address=AT["quiet"])["added"]
    runner.pictures[number] = noise
    time.sleep(2)
    seen = recorder.take()
    check("then only the added light", AT["quiet"] in seen and seen <= {AT["quiet"], "ARP " + AT["quiet"]}, seen)
    helper(do="remove", id=number)
    time.sleep(1)
    recorder.take()
    time.sleep(2)
    seen = recorder.take()
    check("nothing after it is removed", not seen - {"ARP " + AT["quiet"]}, seen)
    runner.close()
    recorder.stop = True


def in_banlanx():
    """Five parts at the same time, each with a strip and settings of its own: together they wait for a minute and a half and work for 3 s."""
    def one(name):
        rooms = {"XDG_CONFIG_HOME": f"/tmp/config-{name}", "XDG_RUNTIME_DIR": f"/tmp/run-{name}"}
        return name, subprocess.run([sys.executable, __file__, "--inside", "banlanx_" + name], env={**os.environ, **rooms}, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True)
    with ThreadPoolExecutor(5) as pool:
        for name, done in pool.map(one, ("colors", "effects", "storage", "pieces", "late")):
            print(done.stdout, end="", flush=True)
            if done.returncode:
                failed.append(name)
                print(f"  FAIL banlanx: its part {name} ended with {done.returncode}", flush=True)


def pretended_strip():
    """(its address, what is logged, the controller, a function that starts the real hub, one that draws on it, one with the last checks)"""
    import logging
    from v4.devices import hub, network
    from v4.devices.network import bluetooth
    address, log = "AA:BB:CC:12:34:56", []
    logging.basicConfig(level=logging.DEBUG, format="%(message)s", handlers=[type("Keep", (logging.Handler,), {
        "emit": lambda self, record: log.append(record.getMessage())})()])

    class Controller:
        """Keeps what it is told. Its answer has the layout of UniLED's decoder, in parts of 14 bytes like the real one."""
        def __init__(self):
            self.trip = 0  # seconds until a message is confirmed
            self.lost = []  # the numbers of the parts that the next answers lose on their way
            self.slow, self.due = 0, 0.  # seconds an answer takes, and when it has arrived
            self.loose, self.mixed = False, []
            self.now, self.log, self.there, self.answers = dict(channel=0, power=1, mode=1, effect=1, level=200, color=(9, 8, 7), speed=4), [], True, []

        overdone = staticmethod(lambda: False)

        def __call__(self, address, characteristic, fast=False):
            if not self.there:
                raise OSError("Bluetooth: not in range")
            self.path, self.answers = "", []
            return self

        def parts(self):
            n, table = self.now, self.now.get("pieces")
            now = bytes((1, 6, 0, n["power"], 0, 0, n["mode"], n["effect"], 1, n["level"], 255, *n["color"], 0, 0, n["speed"], 10, 1, 16, 0,
                         255, 0, 0, 0, 255, 0, 0, 0, 0))
            if table:
                now = now[:27] + bytes((14, *table))
            about = b"\0\x28V3.0.19 \6\3\3\0\1\0\1"
            data = b"\1" + b"".join(bytes((kind, 0, len(chunk))) + chunk for kind, chunk in ((1, about), (3, now)))
            pieces = [data[i:i + 14] for i in range(0, len(data), 14)]
            return [bytes((0x53, 2, 0, len(pieces), i, len(piece))) + piece for i, piece in enumerate(pieces)]

        def send(self, data, sure=True):
            if not self.there:
                raise OSError("Bluetooth: connection ended")
            command, values = data[1], tuple(data[6:])
            if self.loose and command != self.loose:
                self.mixed.append(command)  # a real one would take the first bytes of this for those of the color
            self.loose = not sure and command
            time.sleep(self.trip if sure else 0)
            self.log.append((time.monotonic(), command, values))
            if command == 2:
                gone = self.lost.pop(0) if self.lost else ()
                self.answers, self.due = [part for i, part in enumerate(self.parts()) if i not in gone], time.monotonic() + self.slow
            elif command == 0x52:
                self.now.update(color=values[:3], level=values[3])
            elif command == 0x63:
                self.now.update(mode=7, effect=values[0], pieces=values[1:])
            else:
                self.now.update(zip({0x50: ("power",), 0x51: ("channel", "level"), 0x53: ("mode", "effect"), 0x54: ("speed",)}[command], values))

        def receive(self, timeout):
            left = self.due - time.monotonic() if self.answers else timeout if self.slow else 0
            time.sleep(max(0, min(left, timeout)))
            return self.answers.pop(0) if self.answers and left <= max(0, timeout) else None

        def close(self):
            pass

        def colors(self, since):
            return [values[:3] for at, command, values in self.log if command == 0x52 and at >= since]

    device = Controller()
    bluetooth.Link = device
    bluetooth.seen = lambda *_: [{"address": address, "name": "SP548E", "maker": 20563, "data": bytes((0x63, 0x10))},
                                 {"address": "AA:BB:CC:12:34:57", "name": "Lamp", "maker": 20563, "data": bytes((0x57, 0x10))}]
    number, hubs = bluetooth_number(), []

    def begin():
        hubs.append(hub.Hub(backends={"network": network.find}))
        wait(lambda: hubs[-1].devices, 3)
        return hubs[-1]

    def draw(picture, seconds, pattern="", colors=(), level=lambda t: 1.):
        start = time.monotonic()
        while time.monotonic() < start + seconds:
            now = time.monotonic() - start
            meant = {number: {"pattern": pattern, "colors": colors, "seconds": 6., "level": level(now)}} if pattern is not None else {}
            hubs[-1].draw({number: bytes(picture(now))}, meant)
            time.sleep(1 / 30)
        return device.colors(start)

    def finish(allowed=(2, 0x50, 0x51, 0x52, 0x53, 0x54)):
        check("nothing else was ever sent", {command for _, command, _ in device.log} <= set(allowed))
        check("no surprise in the log", not [line for line in log if "Traceback" in line or "handed back" in line], log[-3:])
    return address, log, device, begin, draw, finish


def bluetooth_number():
    """What the app calls the pretended strip."""
    from v4.devices.network import banlanx
    number, = (light["address"] for light in banlanx.nearby(0))
    return number


def in_banlanx_colors():
    import itertools
    import random
    from v4.devices import network
    from v4.devices.network import banlanx, manage
    found = helper(do="search")
    check("a search without GLib says why", "GLib" in found.get("problem", ""), found.get("problem", found.get("error")))

    passed = set()
    for command, count in itertools.product(range(256), range(6)):
        for values in itertools.product((0, 1, 3, 200), repeat=count):
            try:
                banlanx.message(command, *values)
                passed.add((command, count))
            except ValueError:
                pass
    check("only the six allowed messages", passed == {(2, 1), (0x50, 1), (0x51, 2), (0x52, 4), (0x53, 2), (0x54, 1)}, len(passed))
    check("a message as in the source", banlanx.message(0x52, 255, 0, 1, 254).hex(" ") == "53 52 00 01 00 04 ff 00 01 fe")

    address, log, device, begin, draw, finish = pretended_strip()
    chance, good = random.Random(1), device.parts()
    for _ in range(20000):
        parts = [bytearray(part) for part in good]
        for _ in range(chance.randint(1, 4)):
            part = chance.choice(parts)
            part[chance.randrange(len(part))] = chance.randrange(256)
        try:
            banlanx.state([bytes(part) for part in parts][:chance.choice((99, 99, chance.randint(0, 5)))])
        except ValueError:
            pass  # anything else ends this check
    check("20000 damaged answers", banlanx.state(good)["color"] == [9, 8, 7])

    last = len(good) - 1
    device.lost = [(1,), (0, last), (last,)]
    told = banlanx.Controller(address).state()["color"]
    device.lost, silent = [(1,)] * 9, None
    try:
        silent = banlanx.Controller(address).state()
    except TimeoutError:
        pass
    check("asks again when a part of the answer is lost, but not forever", told == [9, 8, 7] and not silent and len(device.lost) == 9 - banlanx.ASKS)
    device.lost = []

    number = bluetooth_number()
    added = manage.add("banlanx", number)["lights"][0]
    facts = {name: (value, source) for name, value, source in added["facts"]}
    check("its own effects, which run along the strip wherever that lies, are only shown if the user wants", added["near"] is False)
    manage.adjust(number, near=True)
    check("it can be added", added["kind"] == "strip" and facts["Model code"][0] == "63" and facts["Length"][1].startswith("assumed")
          and address not in json.dumps(added), added["facts"])
    device.slow, leads = .225, {}
    for name, lost in (("nothing", []), ("middle", [(1,)]), ("last", [(last,)])):
        device.lost, (light,) = list(lost), network.find(set(), {})
        light.draw(bytes(3))
        leads[name] = round(light.lead, 3)
        light.release()
    device.slow, device.lost = 0, []
    check("a lost part does not make the planned delay longer", all(abs(lead - .1625) <= .03 for lead in leads.values()), leads)

    lit = begin()
    before = dict(device.now)
    sent = draw(lambda t: (int(50 * t), 0, 200), 4)
    steps = [max(abs(a - b) for a, b in zip(*pair)) for pair in zip(sent, sent[1:])]
    check("a slow change has no step that can be seen", len(sent) >= 60 and max(steps) <= 6, f"{len(sent)} of 120 in 4 s, steps up to {max(steps)} of 255")
    sent = draw(lambda t: (0, 100, 0), 2)
    check("an unchanged color is sent twice, the second time confirmed", sent == [(0, 32, 0)] * 2 and not device.loose, sent)
    draw(lambda t: (3, 3, 3), 1)
    sent = draw(lambda t: (128, 255, 188), 1)[-1]
    check("a screen's color becomes light: 128 is 21.6 %, 188 is half, as published for sRGB", sent == (55, 255, 128), sent)
    check("black is black", draw(lambda t: (0, 0, 0), 1) == [(0, 0, 0)] * 2)
    device.there = False
    draw(lambda t: (0, 0, 90), 1)
    told = lit.lights()[number]["state"]
    device.there = True
    draw(lambda t: (0, 0, 90), 5)
    check("a lost connection is reported and comes back", told == "Off or unreachable" and lit.lights()[number]["state"] == "Lit"
          and device.now["color"] == (0, 0, 26), told)
    published = json.dumps([lit.lights(), number, log])
    check("the address stays private", address not in published and "aabbcc123456" not in published.lower())
    check("nothing but a color ever follows an unconfirmed color", not device.mixed, device.mixed)
    lit.close()
    check("it shows its own color again", device.now == before, device.now)

    finish()


def in_banlanx_effects():
    from v4.devices import network
    from v4.devices.network import manage, store
    _, _, device, begin, draw, finish = pretended_strip()
    number = bluetooth_number()
    manage.add("banlanx", number)
    manage.adjust(number, near=True)
    lit, before = begin(), dict(device.now)
    draw(lambda t: (0, 0, 90), 1)

    def until(mode):
        return wait(lambda: draw(lambda t: (0, 0, 90), .1) and False or device.now["mode"] == mode, 6)
    manage.play(number, 9, speed=7, brightness=100)
    until(3)
    time.sleep(1)
    sent = draw(lambda t: (int(50 * t), 0, 0), 2)
    check("its own effect runs undisturbed", not sent and (device.now["effect"], device.now["speed"], device.now["level"]) == (9, 7, 100), device.now)
    manage.play(number)
    check("and ends for our colors", until(1))

    def messages(since):
        return [(command, *values) for at, command, values in device.log if at >= since and command != 2]
    rainbow = "wave", (0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF)
    start = time.monotonic()
    draw(lambda t: (int(80 * t), 0, 0), 3, *rainbow)
    got = messages(start)
    check("a rainbow wave becomes its own flow", got[-4:] == [(0x50, 1), (0x53, 3, 1), (0x54, 10), (0x51, 0, 255)] and {m[0] for m in got[:-4]} <= {0x52}
          and lit.lights()[number]["effect"] == "Rainbow flow", got)
    start = time.monotonic()
    draw(lambda t: (9, 9, 9), 2.5, *rainbow, lambda t: max(.5, 1 - t / 2))
    check("a moved brightness is sent when it rests", messages(start) == [(0x51, 0, 128)], messages(start))
    dark = draw(lambda t: (0, 0, 0), 1, None)
    check("it goes dark with all lights", dark == [(0, 0, 0)] * 2 and device.now["mode"] == 1 and lit.lights()[number]["effect"] == "", dark)
    draw(lambda t: (9, 9, 9), 1.5, *rainbow)
    again = device.now["mode"]
    draw(lambda t: (0, 66, 0), 1, "steps", rainbow[1])
    check("a look without a match gets our colors", again == 3 and (device.now["mode"], device.now["color"]) == (1, (0, 14, 0)), device.now)
    shown_near = manage.adjust(number, near=False)["lights"][0]["near"]
    draw(lambda t: (0, 77, 0), 5, *rainbow)
    check("the user can switch that off", shown_near is False and (device.now["mode"], device.now["color"]) == (1, (0, 19, 0)), device.now)
    manage.adjust(number, near=True)

    refused = []
    for wrong in (dict(length=49), dict(length=20001), dict(length="4350"), dict(length=float("nan")), dict(density=0), dict(density=2001),
                  dict(spacing=.5), dict(spacing=1001), dict(spacing=True), dict(near=1), dict(length=60, spacing=61)):
        try:
            manage.adjust(number, **wrong)
        except ValueError as error:
            refused.append(str(error))
    start = time.monotonic()
    mine = manage.adjust(number, length=4350, density=720, spacing=50)["lights"][0]
    stored = store.lights()
    manage.add("banlanx", number)
    check("length, density and chips are kept, with limits", len(refused) == 11 and (mine["leds"], mine["chips"]) == (3132, 87)
          and stored[0]["zone"] == 87 and store.lights() == stored, [fact for fact in mine["facts"] if fact[0] == "Length"])
    check("and never sent", not messages(start), messages(start))
    wait(lambda: draw(lambda t: (0, 0, 90), .1) and False or lit.lights().get(number, {}).get("state") == "Lit", 8)
    manage.play(number, 9, speed=7)
    until(3)
    check("nothing but a color ever follows an unconfirmed color", not device.mixed, device.mixed)
    lit.close()
    check("it shows its own color again", device.now == before, device.now)

    manage.play(number)
    device.now.update(mode=3, effect=5)
    before = dict(device.now)
    killed, = network.find(set(), {})
    killed.draw(bytes((0, 0, 255)))
    middle = dict(device.now)  # now it is gone without release()
    lit = begin()
    draw(lambda t: (0, 255, 0), 1)
    lit.close()
    check("after a kill the next run gives back the effect", middle["color"] == (0, 0, 255) and device.now == before,
          f"blue: {middle['color']}, then {device.now}")
    finish()


def in_banlanx_late():
    """What it takes to be lit was not there when the lights started: first Bluetooth is off on this computer, then the strip has no power."""
    from v4.devices.network import bluetooth, manage
    real, listen, radio = bluetooth.Link, bluetooth.seen, {"Powered": False}
    _, log, device, begin, draw, finish = pretended_strip()
    number, blue = bluetooth_number(), lambda t: (0, 0, 90)
    manage.add("banlanx", number)
    bluetooth._objects = lambda: {"/org/bluez/hci0": {bluetooth.ADAPTER: radio}}  # what BlueZ says of its radio
    bluetooth.seen = listen
    bluetooth.Link = lambda *arguments, **more: device(*arguments, **more) if radio["Powered"] else real(*arguments, **more)
    lit = begin()

    def state():
        return lit.lights()[number]["state"]

    def until_lit(most):
        start = time.monotonic()
        while state() != "Lit" and time.monotonic() < start + most:
            draw(blue, .1)
        return time.monotonic() - start
    draw(blue, 7)
    told, radio["Powered"] = state(), True
    took = until_lit(10)
    check("Bluetooth that is off is named", told.startswith("Bluetooth is off on this computer"), told)
    check("the strip is lit within 3 s after Bluetooth is switched on", took <= 3, f"{took:.1f} s")
    device.there = False
    draw(blue, 18)  # it tries after 0, 2, 6, 14 and 30 s
    told, device.there = state(), True
    again = getattr(lit, "again", None)
    if again:
        again()
    took = until_lit(10)
    check("a strip that gets power later is lit within 1 s after its user does something", told == "Off or unreachable" and took <= 1, f"{told}, {took:.1f} s")
    lit.close()
    finish()


def in_banlanx_storage():
    from v4.devices import network
    from v4.devices.network import manage
    _, _, device, _, _, finish = pretended_strip()
    number = bluetooth_number()
    manage.add("banlanx", number)
    manage.adjust(number, near=True, length=4350, density=720, spacing=50)
    sys.path.insert(0, str(ROOT / "tests/hardware"))
    import strip_storage as trial
    trial.STEADY, trial.EVERY, results = .5, .02, {}
    for way, cut in (("STEADY", 30), ("EACH", 30), ("NEVER", 30), ("UNCLEAR", 30), ("no cut", 999), ("early", 5)):
        device.now.update(mode=3, effect=5, color=(9, 8, 7))
        before, kept, plain, began, gone = dict(device.now), [(9, 8, 7)], device.send, time.monotonic(), []

        def send(data, sure=True):
            if data[1] == 0x52 and not gone and len(device.colors(began)) == 1 + cut:
                device.there = False
                gone.append(time.monotonic())
            plain(data, sure)
            if data[1] == 0x52 and (way == "EACH" or way == "STEADY" and tuple(data[6:9]) == (0, 255, 0)):  # the others never stay
                kept.append(tuple(data[6:9]))
        device.send = send
        lamp, = network.find(set(), {})
        verdict = "UNCLEAR" if not trial.start(lamp) else ""
        device.there = True
        if not verdict:
            device.now.update(color=(1, 2, 3) if way == "UNCLEAR" else kept[-1])  # it starts with what it has stored
            verdict, asked = trial.after(lamp), next(command for at, command, _ in device.log if at > gone[0])
        else:
            asked = 2
            lamp.open()  # after a cut that came too early the next run gives it back
            lamp.online = True
            lamp.release()
        device.send = plain
        results[way] = verdict == (way if way in ("STEADY", "EACH", "NEVER") else "UNCLEAR") and device.now == before and asked == 2, verdict
    check("the storage test tells how a controller stores", all(good for good, _ in results.values()), results)
    colors = trial.changing()
    check("its changing colors all differ and none is green", len(set(colors)) == 120 and not any(g == 255 and r < 200 and b < 200 for r, g, b in colors))
    finish()


def in_banlanx_pieces():
    """A controller that can light its pieces."""
    from v4.devices import network
    from v4.devices.network import banlanx, manage, store
    _, log, device, begin, _, finish = pretended_strip()
    number = bluetooth_number()
    manage.add("banlanx", number)
    manage.adjust(number, length=4350, density=720, spacing=50)
    dark, own_table = (0, 0, 0), (6, 255, 0, 0, 6, 0, 255, 0, 6, 0, 0, 255) + (0,) * 44
    device.now.update(mode=3, effect=5, color=(9, 8, 7), pieces=own_table)
    device.mixed, before = [], dict(device.now)
    manage.adjust(number, near=False)
    lit = begin()

    def tables(since):
        return [(at, values[1:]) for at, command, values in device.log if command == 0x63 and at >= since]

    def spread_out(table):
        return [tuple(table[i + 1:i + 4]) for i in range(0, 56, 4) for _ in range(table[i])]

    def paint(picture, seconds, rate=30):
        start = due = time.monotonic()
        while time.monotonic() < start + seconds:
            colors = picture(time.monotonic() - start)
            for light in lit.devices:
                lit.draw({number: bytes(v for color in colors for v in color) if light.columns == 87 else bytes(3)}, {})
            due = max(due + 1 / rate, time.monotonic())
            time.sleep(max(0, due - time.monotonic()))
        return tables(start)
    lights_now = wait(lambda: paint(lambda t: [dark] * 87, .1) and lit.devices and lit.devices[0].columns == 87, 10)
    check("an older entry learns that it has pieces", lights_now and store.lights()[0].get("pieces") is True and not lit.devices[0].together, [lights_now, store.lights()[0], log[-6:]])
    told = [(command, values[0]) for _, command, values in device.log if command in (0x54, 0x63)]
    first = told.index((0x63, 1))
    check("it draws tables as often as it can", told[max(0, first - 1):first] == [(0x54, 10)] and device.now["speed"] == 10, told[:first + 2][-4:])
    two = [(0, 0, 255) if n == 6 else (255, 0, 0) if n == 50 else dark for n in range(1, 88)]
    sent = [table for _, table in paint(lambda t: two, 1)]
    check("two regions in two colors", sent and sent[-1][:16] == (5, 0, 0, 0, 1, 0, 0, 255, 43, 0, 0, 0, 1, 255, 0, 0)
          and not any(any(color) for color in spread_out(sent[-1])[50:]), sent[-1:])
    sent = [spread_out(table) for _, table in paint(lambda t: [(255, 255, 255) if n == int(30 * t) else dark for n in range(87)], 2.95)]
    places = [[n for n, color in enumerate(colors) if any(color)] for colors in sent[1:]]
    check("a dot runs chip by chip", len(places) >= 60 and all(len(p) <= 1 for p in places) and sum(places, []) == sorted(sum(places, [])), f"{len(places)} pictures")
    import colorsys
    bow = [tuple(round(255 * v) for v in colorsys.hsv_to_rgb(n / 87, 1, 1)) for n in range(87)]
    sent = paint(lambda t: bow, 5)
    screen = [min(range(256), key=lambda v: abs(banlanx.LINEAR[v] - c)) for c in range(256)]
    seen = [tuple(screen[c] for c in color) for color in spread_out(sent[-1][1])]
    off = max(abs(a - b) for one, other in zip(bow, seen) for a, b in zip(one, other))
    check("a rainbow in 13 pieces", sum(n > 0 for n in sent[-1][1][::4]) == 14 and off <= 60, f"off by {off}")
    gaps = [b - a for (a, _), (b, _) in zip(sent[2:], sent[3:])]
    check("a picture that stays comes again before it is stored", len(gaps) >= 2 and .8 <= min(gaps) and max(gaps) <= 1.3, [round(gap, 2) for gap in gaps])
    flow, rates = lambda t: [tuple(round(255 * v) for v in colorsys.hsv_to_rgb((n / 87 - t / 11) % 1, 1, 1)) for n in range(87)], {}
    for device.trip in (.09, .03):
        paint(lambda t: bow, 5)  # it stays, so every second one is confirmed, and the last two confirmations count
        sent = paint(flow, 4, 59)[5:]
        rates[device.trip] = (len(sent) - 1) / (sent[-1][0] - sent[0][0])
    device.trip = 0
    check("as many pictures as the link has turns", 18 <= rates[.09] <= 22.2 and 45 <= rates[.03] <= 60, rates)
    shown = [[screen[v] for color in spread_out(table)[:87] for v in color] for _, table in sent]
    jumps = sorted(max(abs(a - b) for a, b in zip(one[n:n + 3], other[n:n + 3])) / 255 for one, other in zip(shown, shown[1:]) for n in range(0, 261, 3))
    check("a slow flow has no jumps", jumps[int(.99 * len(jumps))] <= .1, f"99 of 100 at most {jumps[int(.99 * len(jumps))]:.2f}, the largest {jumps[-1]:.2f}")
    many = [banlanx.runs(banlanx.fitted([(n * k % 256, n, 0) for k in range(size)], 13 - size // 150)) for n in (0, 77) for size in (2, 149, 150, 151, 449, 1000)]
    check("strips of up to 1000 chips fit", all(many))
    killed = dict(device.now)
    lit.close()
    check("nothing but a table follows an unconfirmed table", not device.mixed, device.mixed)
    check("it has its own table, color and mode again", device.now == before and killed["mode"] == 7, device.now)
    lamp, = network.find(set(), {})
    lamp.draw(bytes((0, 0, 255)) * 87)
    middle = dict(device.now)
    lit = begin()
    paint(lambda t: [(0, 255, 0)] * 87, 1)
    lit.close()
    check("also after a kill", middle["mode"] == 7 and device.now == before, device.now)
    finish((2, 0x50, 0x51, 0x52, 0x53, 0x54, 0x63))


def in_pixels():
    for name in PARTS["pixels"]:
        events(name)
    wrong = [dict(count=0), dict(count=5000), dict(count=10, rows=3), dict(count=10, mode="x"), dict(count=10, mode="sacn", universe=0),
             dict(count=1000, mode="artnet", universe=32765), dict(count="7"), dict(count=1.5), {}]
    answers = [helper(do="add", family="pixels", address=AT["ddp"], **ask) for ask in wrong]
    check("wrong values are refused", all(answer.get("error") and "added" not in answer and "crash" not in answer["error"] for answer in answers),
          {answer.get("error") for answer in answers})
    ids = {mode: helper(do="add", family="pixels", address=AT[mode], mode=mode, count=600)["added"] for mode in ("ddp", "sacn", "artnet")}
    ids["zigzag"] = helper(do="add", family="pixels", address=AT["zigzag"], mode="ddp", count=50, rows=5, zigzag=True)["added"]
    runner, drawn = Runner(), {name: set() for name in ids}

    def recorded(name):
        def picture(count, size):
            frame = noise(count, size)
            drawn[name].add(frame.hex())
            return frame
        return picture
    runner.pictures = {number: recorded(name) for name, number in ids.items() if name != "zigzag"}
    # The LEDs count 0 to 49 from top left, row by row. On the wire the second and fourth of the 5 rows of 10 run backwards.
    runner.pictures[ids["zigzag"]] = lambda count, size: bytes(v for i in range(50) for v in (i, 0, 100))
    wait(lambda: len(runner.lights) == 4 and all(light.online for light in runner.lights.values()), 5)
    time.sleep(1)
    start = time.monotonic()
    time.sleep(3)
    end = time.monotonic()
    for name, mode in (("ddp", "ddp"), ("sacn", "e131"), ("artnet", "artnet")):
        seen, pictures = [(t, p) for t, m, p in shown(name) if start <= t < end and m == mode], []
        # WLED shows after each universe, so a picture is whole only in the last of its 4 steps.
        for _, picture in seen:
            pictures += [picture] if not pictures or pictures[-1] != picture else []
        whole = [p for p in pictures if p in drawn[name]]
        steps = 1 if name == "ddp" else 4
        check(f"{name}: exactly what was drawn, 35 to 44 frames/s", 35 <= len(whole) / (end - start) <= 44 and len(pictures) <= steps * len(whole) + steps,
              f"{len(whole) / (end - start):.1f}")
    order = [int(shown("zigzag")[-1][2][i:i + 2], 16) for i in range(0, 300, 6)]
    check("a zigzag matrix", order == [i if row % 2 == 0 else 10 * row + 9 - i % 10 for row in range(5) for i in range(10 * row, 10 * row + 10)], order[8:22])
    states = {light.state for light in runner.lights.values()}
    check("it says that nothing answers", states == {"Sending. This kind of light does not answer"}, states)
    late = [line for line in events("zigzag") if line[0] >= start]
    check("a still picture stays with few packets", 3 <= len(late) <= 6 and all(line[1] == "show" for line in late), f"{len(late)} in {end - start:.0f} s")
    runner.close()
    end = time.monotonic()
    normal = wait(lambda: all(events(name)[-1][1] == "normal" for name in ids), 4)
    check("normal again", normal and time.monotonic() - end < 3, f"{time.monotonic() - end:.1f} s")
    from v4.devices import network
    gone = helper(do="add", family="pixels", address=SUBNET + "99", mode="ddp", count=5)["added"]
    lamp, = network.find(set(ids.values()), {})
    good = wait(lambda: lamp.draw(bytes((9, 9, int(time.monotonic() * 20) % 250)) * 5) or lamp.state == "Off or unreachable", 8)
    check("a controller that is not there", good and lamp.device.id == gone, lamp.state)
    lamp.release()


def web(url, body=None, headers=None):
    """A request to a bridge without any of our code. Its certificate is its own."""
    import ssl
    import urllib.request
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data, headers or {}), timeout=10, context=context) as answer:
        return json.load(answer)


def ready(condition, seconds):
    """Another project's program needs some time to start."""
    def tried():
        try:
            return condition()
        except (OSError, ValueError):
            time.sleep(.5)
    return wait(tried, seconds)


def sent_packets():
    """UDP packets that this container has sent."""
    names, values = [line.split() for line in open("/proc/net/snmp") if line.startswith("Udp:")]
    return int(values[names.index("OutDatagrams")])


def in_hue():
    import logging
    from v4.devices import network
    from v4.devices.network import store
    log = []
    logging.basicConfig(level=logging.DEBUG, handlers=[type("Keep", (logging.Handler,), {"emit": lambda _, record: log.append(record.getMessage())})()])
    door = f"https://{AT['hue']}"
    check("the bridge starts", ready(lambda: web(door + "/api/config")["bridgeid"], 60))
    found = [f for f in helper(do="search")["found"] if f["family"] == "hue"]
    check("search finds it", [f["address"] for f in found] == [AT["hue"]] and not found[0]["added"], found)
    answer = helper(do="add", family="hue", address=AT["hue"])
    check("not without its button", "round button" in answer.get("error", "") and not store.doors(), answer.get("error"))
    host("exec hue curl -s -X PUT http://127.0.0.1/api/x/config -d '{\"linkbutton\":true}'")
    said = [helper(do="add", family="hue", address=AT["hue"])]
    offered = said[0].get("choose", [])
    kinds = sorted((dict(f[:2] for f in light["facts"])["Kind"], light["name"], light["count"]) for light in offered)
    check("one area and three lamps", kinds == [("entertainment area, fast", "Desk area", 2)] + [("single lamp, slow", name, 1) for name in ("Left", "Right", "Shelf")],
          said[0].get("error", kinds))
    number = {light["name"]: light["id"] for light in offered}
    key = store.key(next(iter(store.doors())))["key"]

    def lamps():
        return {lamp["name"]: {k: lamp["state"][k] for k in ("on", "bri", "xy", "ct", "colormode")} for lamp in web(f"{door}/api/{key}/lights").values()}
    # What the user had: one lamp warm white, one in a color, one off.
    def was():
        for lamp, state in ((1, '{\"on\":true,\"bri\":120,\"ct\":400}'), (2, '{\"on\":true,\"bri\":60,\"xy\":[0.3,0.5]}'), (3, '{\"on\":false}')):
            host(f"exec hue curl -s -X PUT http://127.0.0.1/api/x/lights/{lamp}/state -d '{state}'")
    was()
    before = lamps()

    def same(now):
        """Off is off, whatever else it remembers; and of an old and a new way to say white only the one in use counts."""
        for name, old in before.items():
            new = now[name]
            if new["on"] != old["on"] or old["on"] and (abs(new["bri"] - old["bri"]) > 2 or new["colormode"] != old["colormode"]
                                                        or old["colormode"] == "ct" and new["ct"] != old["ct"]
                                                        or old["colormode"] == "xy" and max(abs(a - b) for a, b in zip(new["xy"], old["xy"])) > .01):
                return False
        return True

    said.append(helper(do="choose", family="hue", address=AT["hue"], ids=[number["Desk area"]]))
    runner, area = Runner(), number["Desk area"]
    runner.pictures[area] = lambda count, size: bytes((255, 0, 0, 0, 0, 255))
    lit = wait(lambda: area in runner.lights and runner.lights[area].online, 15)
    check("the stream starts", lit, runner.lights[area].state if area in runner.lights else "not found")

    def near(state):  # which primary the bridge shows; the exact numbers depend on its own conversion
        x, y = state["xy"]
        return "off" if not state["on"] else "red" if x > .55 else "green" if y > .5 else "blue" if y < .25 else "?"
    took = []
    for left, right in (("red", "blue"), ("green", "red"), ("blue", "green"), ("red", "blue")):
        colors = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255)}
        runner.pictures[area] = lambda count, size, frame=bytes(colors[left] + colors[right]): frame
        start = time.monotonic()
        good = wait(lambda: (near(lamps()["Left"]), near(lamps()["Right"])) == (left, right), 3)
        took.append(time.monotonic() - start if good else 99)
        time.sleep(.4)
    check("left and right show what was drawn", max(took) < .5, [f"{t:.2f} s" for t in took])
    runner.pictures[area] = lambda count, size: bytes((count % 200, 100, 0, 0, 100, 50))
    time.sleep(.5)
    packets, start = sent_packets(), time.monotonic()
    time.sleep(3)
    rate = (sent_packets() - packets) / (time.monotonic() - start)
    check("45 to 51 packets/s", 45 <= rate <= 51, f"{rate:.1f}")
    runner.pictures[area] = lambda count, size: bytes((0, 255, 0) * 2)
    time.sleep(12)
    runner.pictures[area] = lambda count, size: bytes((255, 0, 0) * 2)
    check("a still picture outlives 10 s", wait(lambda: near(lamps()["Left"]) == "red", 1) and runner.lights[area].state == "Lit")
    runner.close()
    after = lamps()
    check("each lamp is as before", same(after), {name: after[name] for name in after if after[name] != before[name]})

    def act(action, who=key):
        host(f"exec hue curl -sk -X PUT -H 'hue-application-key: {who}' https://127.0.0.1/clip/v2/resource/entertainment_configuration/{ref} "
             f"-d '{{\"action\":\"{action}\"}}'")

    def streamer():
        there, = web(f"{door}/clip/v2/resource/entertainment_configuration/{ref}", headers={"hue-application-key": key})["data"]
        return there["status"] == "active" and there["active_streamer"]["rid"]

    def stays(good, seconds):
        return not wait(lambda: not good(), seconds)
    runner = Runner()
    ref = next(e for e in store.lights() if e["id"] == area)["ref"]
    runner.pictures[area] = lambda count, size: bytes((count % 200, 100, 0, 0, 100, 50))
    host("exec hue curl -s -X PUT http://127.0.0.1/api/x/config -d '{\"linkbutton\":true}'")
    other = web(door + "/api", {"devicetype": "other#app", "generateclientkey": True})[0]["success"]["username"]
    wait(streamer, 10)
    mine = streamer()
    time.sleep(2)
    act("stop")
    told = wait(lambda: runner.lights[area].state == "Switched off", 7)
    quiet = stays(lambda: not streamer(), 8)
    act("start", other)
    check("a stream that someone else ends is not started again", mine and told and quiet and stays(lambda: streamer() == other, 8), [told, quiet, runner.lights[area].state])
    act("stop", other)
    helper(do="test", id=area)
    check("but for a test", wait(lambda: streamer() == mine, 8) and runner.lights[area].state == "Lit", runner.lights[area].state)
    time.sleep(6)
    host("unplug hue")
    time.sleep(12)
    host("plug hue")
    check("one that ran out starts again", ready(lambda: streamer() == mine and near(lamps()["Right"]) == "green", 20), runner.lights[area].state)
    runner.close()
    was()

    said.append(helper(do="choose", family="hue", address=AT["hue"], ids=[number["Shelf"]]))
    store.put({**next(e for e in store.lights() if e["id"] == area), "address": SUBNET + "98"})  # only the single lamp now
    lamp, = network.find({area}, {})
    start, put = time.monotonic(), lamp._put
    lamp._put = lambda *what, **how: (sent.append(time.monotonic()), put(*what, **how))
    sent = []
    while time.monotonic() < start + 4:
        count = int(30 * (time.monotonic() - start))
        lamp.draw(bytes((2 * count % 250, 200, 90)))
        time.sleep(1 / 30)
    check("a single lamp gets at most 4 changes/s", 12 <= len(sent) <= 17, f"{len(sent)} in 4 s")
    time.sleep(.3)
    lamp.draw(bytes((255, 0, 0)))
    red = lamps()["Shelf"]
    check("and is red, as sRGB defines it", red["on"] and abs(red["xy"][0] - .64) < .02 and abs(red["xy"][1] - .33) < .02 and red["bri"] >= 253, red)
    lamp.release()
    check("and off again", same(lamps()))
    lamp, = network.find({area}, {})

    def moving(seconds, good):
        """Draws a moving picture until it is `good`."""
        end = time.monotonic() + seconds
        while time.monotonic() < end and not good():
            lamp.draw(bytes((int(60 * time.monotonic()) % 250, 200, 90)))
            time.sleep(1 / 30)
        return time.monotonic() < end
    moving(4, lambda: False)
    host("exec hue curl -s -X PUT http://127.0.0.1/api/x/lights/3/state -d '{\"on\":false}'")
    again = moving(6, lambda: lamps()["Shelf"]["on"])
    told = moving(11, lambda: lamp.state == "Switched off")
    check("a lamp that is switched off elsewhere stays off", not again and told and not lamps()["Shelf"]["on"], [again, lamp.state])
    host("exec hue curl -s -X PUT http://127.0.0.1/api/x/lights/3/state -d '{\"on\":true}'")
    check("and is lit again once it is on there", moving(17, lambda: lamp.state == "Lit") and moving(2, lambda: lamps()["Shelf"]["xy"][1] > .35), [lamp.state, lamps()["Shelf"]])
    lamp.release()
    after = lamps()["Shelf"]
    check("then it gets back what was chosen there", after["on"], after)
    host("exec hue curl -s -X PUT http://127.0.0.1/api/x/lights/3/state -d '{\"on\":false}'")

    store.put({**next(e for e in store.lights() if e["id"] == area), "address": AT["hue"]})
    code = ("import sys, time; sys.path.insert(0, 'tests'); import network_check as n; r = n.Runner(); "
            f"r.pictures[{area!r}] = lambda c, s: bytes((0, 0, 255) * 2); time.sleep(60)")
    process = subprocess.Popen([sys.executable, "-c", code])
    blue = wait(lambda: near(lamps()["Left"]) == "blue", 15)
    process.kill()
    process.wait()
    left = same(lamps())
    runner = Runner()
    runner.pictures[area] = lambda count, size: bytes((0, 255, 0) * 2)
    green = wait(lambda: near(lamps()["Left"]) == "green", 20)
    runner.close()
    check("after a kill the next run gives back what was there", blue and green and not left and same(lamps()), lamps())

    saved = store.key(next(iter(store.doors())))
    store.set_key(next(iter(store.doors())), {**saved, "pin": "0" * 64})
    lamp = next(light for light in network.find(set(), {}) if light.device.id == area)
    lamp.draw(bytes(6))
    check("another certificate gets no key", "certificate" in lamp.state, lamp.state)
    said += [helper(do="remove", id=number) for number in (area, number["Shelf"])]
    check("the key goes with the last light", not store.doors() and not said[-1]["lights"])
    text = json.dumps([said, log])
    check("the key is nowhere else", saved["key"] not in text and saved["stream"] not in text and AT["hue"] not in json.dumps(log))


def in_homeassistant():
    import logging
    import urllib.parse
    from v4.devices.network import store
    log = []
    logging.basicConfig(level=logging.DEBUG, handlers=[type("Keep", (logging.Handler,), {"emit": lambda _, record: log.append(record.getMessage())})()])
    door, client = f"http://{AT['home']}:8123", f"http://{AT['home']}:8123/"
    begin = time.monotonic()
    check("Home Assistant starts", ready(lambda: web(door + "/api/onboarding"), 120), f"{time.monotonic() - begin:.0f} s")
    code = web(door + "/api/onboarding/users", {"client_id": client, "name": "Test", "username": "test", "password": "test-only", "language": "en"},
               {"Content-Type": "application/json"})["auth_code"]
    token = web(door + "/auth/token", urllib.parse.urlencode({"grant_type": "authorization_code", "code": code, "client_id": client}).encode())["access_token"]

    def rest(path, body=None):
        return web(door + "/api/" + path, body, {"Authorization": "Bearer " + token, "Content-Type": "application/json"})

    def states():
        return {s["entity_id"]: {"state": s["state"], **{k: s["attributes"].get(k) for k in (
            "brightness", "rgb_color", "rgbw_color", "hs_color", "color_temp_kelvin", "color_mode", "effect")}}
                for s in rest("states") if s["entity_id"].startswith("light.")}
    check("its demonstration lights are there", ready(lambda: len(states()) >= 6, 30), sorted(states()))
    found = [f for f in helper(do="search")["found"] if f["family"] == "homeassistant"]
    check("search finds it", [(f["address"], f["port"], f["name"]) for f in found] == [(AT["home"], 8123, "Test home")], found)
    said = [helper(do="add", family="homeassistant", address=AT["home"]), helper(do="add", family="homeassistant", address=AT["home"], token="x" * 180)]
    check("not without a token, or with a wrong one", "Long-lived" in said[0].get("error", "") and "does not accept" in said[1].get("error", "")
          and not store.doors(), [answer.get("error") for answer in said])
    said = [helper(do="add", family="homeassistant", address=AT["home"], token=token)]
    offered = {dict(fact[:2] for fact in light["facts"])["Entity"]: light for light in said[0].get("choose", [])}
    check("it offers what Home Assistant lists", set(offered) == set(states()), said[0].get("error", len(offered)))

    # What the user had: a color, a white, an effect, and one that is off.
    kitchen, ceiling, bed, office = "light.kitchen_lights", "light.ceiling_lights", "light.bed_light", "light.office_rgbw_lights"
    effects = next(s for s in rest("states") if s["entity_id"] == bed)["attributes"].get("effect_list") or []

    def was():
        rest("services/light/turn_on", {"entity_id": kitchen, "hs_color": [200, 60], "brightness": 90})
        rest("services/light/turn_on", {"entity_id": ceiling, "color_temp_kelvin": 3000, "brightness": 150})
        rest("services/light/turn_on", {"entity_id": bed, "brightness": 70, **({"effect": effects[0]} if effects else {})})
        rest("services/light/turn_off", {"entity_id": office})
    was()
    before = states()
    check("the lights have an effect, a white, a color and off to give back", before[bed]["effect"] == effects[0] and before[office]["state"] == "off"
          and before[ceiling]["color_mode"] == "color_temp" and before[kitchen]["color_mode"] == "hs", before[bed]["effect"])
    used = kitchen, ceiling, bed, office
    said.append(helper(do="choose", family="homeassistant", address=AT["home"], ids=[offered[name]["id"] for name in used]))
    ids = {name: offered[name]["id"] for name in used}
    runner, colors = Runner(), {kitchen: (255, 0, 0), ceiling: (0, 200, 0), bed: (10, 40, 90), office: (120, 60, 0)}
    for name in used:
        runner.pictures[ids[name]] = lambda count, size, frame=bytes(colors[name]): frame
    lit = wait(lambda: len(runner.lights) == 4 and all(light.online for light in runner.lights.values()), 10)
    check("they connect", lit, {light.state for light in runner.lights.values()})

    def right(name):
        now, wanted = states()[name], colors[name]
        top = max(wanted)
        return now["state"] == "on" and now["brightness"] == top and all(abs(a - b * 255 / top) <= 2 for a, b in zip(now["rgb_color"], wanted))
    check("they show what was drawn", wait(lambda: all(map(right, used)), 5), {name: (states()[name]["brightness"], states()[name]["rgb_color"]) for name in used})
    changes = []
    seen, start = states()[kitchen], time.monotonic()
    runner.pictures[ids[kitchen]] = lambda count, size: bytes((count * 7 % 250, 200, 90))
    while time.monotonic() < start + 6:
        now = states()[kitchen]
        if now != seen:
            changes.append(time.monotonic())
        seen = now
        time.sleep(.05)
    check("about one call per second and light", 4 <= len(changes) <= 7, f"{len(changes)} in 6 s")

    runner.pictures[ids[office]] = lambda count, size: bytes(3)
    check("black is off", wait(lambda: states()[office]["state"] == "off", 4))
    homes = {light.home for light in runner.lights.values()}
    time.sleep(62)
    colors[office] = (0, 0, 77)
    runner.pictures[ids[office]] = lambda count, size: bytes((0, 0, 77))
    check("one connection for all, also after 62 s", wait(lambda: right(office), 4) and homes == {light.home for light in runner.lights.values()}
          and len(homes) == 1, len(homes))
    runner.close()
    after = states()
    check("each light is as before", after == before, {name: (before[name], after[name]) for name in after if after[name] != before[name]})

    def left(name):
        """Switched off by another program with the same account, whether it stays so, and whether it comes back."""
        rest("services/light/turn_off", {"entity_id": name})
        light, again = runner.lights[ids[name]], []
        told = wait(lambda: again.append(states()[name]["state"] == "on") or light.state == "Switched off", 3)
        lit = any(again[1:]) or wait(lambda: states()[name]["state"] == "on", 6)
        rest("services/light/turn_on", {"entity_id": name})
        return [told, not lit, wait(lambda: light.state == "Lit", 17)]
    runner = Runner()
    runner.pictures[ids[kitchen]] = lambda count, size: bytes((count * 7 % 250, 200, 90))
    runner.pictures[ids[office]] = lambda count, size: bytes((0, 200, 0)) if time.monotonic() % 4 < 2 else bytes(3)
    time.sleep(3)
    several = [left(kitchen) for _ in range(3)]
    check("one that is switched off elsewhere stays off until it is on there", several == [[True] * 3] * 3, several)
    several = []
    for _ in range(3):
        wait(lambda: states()[office]["state"] == "off", 5)
        wait(lambda: states()[office]["state"] == "on", 5)
        time.sleep(.3)
        several.append(left(office))
    check("also when the picture blinks", several == [[True] * 3] * 3, several)
    runner.close()
    was()

    code = ("import sys, time; sys.path.insert(0, 'tests'); import network_check as n; r = n.Runner(); "
            f"[r.pictures.__setitem__(i, lambda c, s: bytes((0, 0, 99))) for i in {list(ids.values())!r}]; time.sleep(60)")
    process = subprocess.Popen([sys.executable, "-c", code])
    blue = wait(lambda: all(states()[name]["brightness"] == 99 for name in used), 15)
    process.kill()
    process.wait()
    left = states()
    runner = Runner()
    for name in used:
        runner.pictures[ids[name]] = lambda count, size: bytes((0, 99, 0))
    colors.update({name: (0, 99, 0) for name in used})
    green = wait(lambda: all(map(right, used)), 10)
    check("after a kill the next run lights them again", blue and green and left != before)
    host("restart home")
    told = wait(lambda: {light.state for light in runner.lights.values()} == {"Off or unreachable"}, 40)
    colors.update({name: (50, 99, 0) for name in used})
    for name in used:
        runner.pictures[ids[name]] = lambda count, size: bytes((50, 99, 0))

    def again():
        try:
            return all(map(right, used))
        except (OSError, KeyError, TypeError, ValueError):
            return False
    begin = time.monotonic()
    check("Home Assistant stopped and is back", told and wait(again, 90), f"{time.monotonic() - begin:.0f} s, {({light.state for light in runner.lights.values()})}")
    runner.close()
    after = states()
    check("and all are as they were before the kill", after == before, {name: (before[name], after[name]) for name in after if after[name] != before[name]})

    said += [helper(do="remove", id=number) for number in ids.values()]
    check("the token goes with the last light", not store.doors() and not said[-1]["lights"])
    text = json.dumps([said, log])
    check("the token is nowhere else", token not in text and AT["home"] not in json.dumps(log) and "error" not in said[-1])


def in_hostile():
    events("hostile")
    wrong = {7001: "slow drip", 7002: "endless", 7003: "too long", 7004: "redirect", 7005: "deeply nested", 7006: "random bytes",
             7007: "1e99 LEDs", 7008: "wrong types", 7099: "closed port"}
    start, most = time.monotonic(), 4 if (os.cpu_count() or 1) >= 8 else 10  # the start of a process counts, and takes seconds on a build server
    for port, name in wrong.items():
        begin = time.monotonic()
        answer = helper(do="add", family="wled", address=AT["hostile"], port=port)
        took = time.monotonic() - begin
        error = answer.get("error", "")
        check(name, "added" not in answer and error and "crashed" not in error and took < most, f"{took:.1f} s: {error}")
    def bridge(ask):
        begin = time.monotonic()
        answer = helper(do="add", family=ask[0], address=AT["hostile"], port=ask[1], **({"token": "SECRET" * 9} if ask[0] == "homeassistant" else {}))
        return ask, time.monotonic() - begin, answer.get("error", "")
    with ThreadPoolExecutor(8) as pool:
        for (family, port), took, error in pool.map(bridge, [(family, port) for family in ("hue", "homeassistant") for port in wrong]):
            if not error or "crashed" in error or took >= 9:
                check(f"{family}: {wrong[port]}", False, f"{took:.1f} s: {error}")
    from v4.devices.network import store
    heard = "".join(line[2] for line in events("hostile") if line[1] == "heard")
    check("no bridge was added, and none got the token", not store.doors() and "SECRET" not in heard and heard.count("GET /api/websocket") >= 7,
          heard.count("GET /api/websocket"))
    check("the redirect was not followed", not [line for line in events("hostile") if line[1] == "followed"])
    answer = helper(do="add", family="wled", address=AT["hostile"], port=7010)
    name = answer["lights"][0]["name"] if "added" in answer else ""
    check("a hostile name is only text", 0 < len(name) <= 60 and name.isprintable(), name)
    answer = helper(do="search")
    check("garbage during a search", answer.get("found") == [] or all(f["address"].startswith(SUBNET) for f in answer.get("found", [None])),
          answer.get("error", answer.get("found")))
    check("no light but the one with the odd name was added", len(helper(do="lights")["lights"]) == 1, f"{time.monotonic() - start:.0f} s")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        sys.path.insert(0, str(ROOT))
        from v4.devices import power
        power.STRIP, power.PLUG = 100, 10 ** 6  # a supply that is large enough. What a smaller one does is in power_check.py
        os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
        os.makedirs(os.environ["XDG_RUNTIME_DIR"], exist_ok=True)
        globals()["in_" + sys.argv[2]]()
        sys.exit(bool(failed))
    wanted = sys.argv[1:] or [part for part in PARTS if part not in HEAVY]
    if set(wanted) - set(PARTS):
        sys.exit("Parts: " + " ".join(PARTS))
    sys.exit(main(wanted))
