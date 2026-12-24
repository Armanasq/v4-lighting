#!/usr/bin/env python3
"""Check the driver on the real, connected devices. Takes about 10 seconds.

    /usr/bin/python3 tests/hardware/real_device.py            both devices
    /usr/bin/python3 tests/hardware/real_device.py pad        only the mousepad
    /usr/bin/python3 tests/hardware/real_device.py read       only read the settings in the keyboard
    /usr/bin/python3 tests/hardware/real_device.py controls   try every setting and effect in the devices
    /usr/bin/python3 tests/hardware/real_device.py controls brightness wave      only these, in this order

Close V4 Lighting first (python3 v4lighting.py --quit). It sends only what the app itself sends:
volatile light frames, then the built-in spectrum effect. Nothing is stored in the device.

Pass criteria, written before the first run:
 version   the device answers the read-only version query with a version other than 0.0
 serial    it answers the read-only serial number query with letters and digits; compare the number
           on the app's Devices page with the label under the device
 accepted  the device answers "successful" (2) to a red, a green, a blue and a white frame, and
           to the spectrum effect. The status comes from the device's firmware, not from the app
 speed     a full frame takes less than 33 ms, so 30 frames/s fit
 typing    the device's input interfaces are the same before and after (nothing was reset)
 eyes      you see red, green, blue, white, then the moving spectrum

Pass criteria of `controls`, also written before its first run. Nothing is sent with a storage byte
other than 0. The first surprise ends the test, after everything was put back:
 read      every setting of the keyboard can be read. Nothing is changed before that
 changes   a changed setting reads back as the new value, in a second, separate read
 returns   after the old value is set again it reads as before
 effects   the device answers "successful" to each effect, and you see what the line says
 release   a changed brightness is put back by v4_release alone
 typing    the input interfaces are the same at the end. Polling rate comes last, because the keyboard
           may leave and return for it; that is reported, and then its old rate is set again
What this can't show: whether storage byte 0 really stores nothing. For that, unplug the keyboard
afterwards, plug it in again, and run `read`: the values must be those of the first `read`.
"""
import ctypes
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.core import ipc  # noqa: E402
from v4.system import setup  # noqa: E402
from v4.devices import controls  # noqa: E402
from v4.devices.outputs import Direct, NotReady  # noqa: E402

SIZES = {"keyboard": 8 * 23, "pad": 1}
COLORS = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "white": (255, 255, 255)}


def inputs(node):
    """Input devices of the same USB device; a reset would give them new numbers."""
    entry = node.parent if "V4_HIDRAW" in os.environ else Path("/sys/class/hidraw") / node.name
    usb = (entry / "device").resolve().parents[1]
    return sorted(str(p.relative_to(usb)) for p in usb.glob("*/*/input/input*"))


PRODUCTS = {"keyboard": 0x0287, "pad": 0x0C02}
PAUSE = float(os.environ.get("V4_PAUSE", 2))  # shorter only against the simulated device
LOOK = {"none": "dark", "static": "all orange", "spectrum": "one color that changes slowly", "breathing_random": "fading, a new color each time",
        "breathing_one": "fading orange", "breathing_two": "fading, orange and blue in turn", "wave": "a rainbow moving sideways",
        "wheel": "a rainbow turning", "reactive": "dark; keys light up orange when pressed", "starlight_random": "sparkles in many colors",
        "starlight_one": "orange sparkles", "starlight_two": "orange and blue sparkles"}
ASK = {"game_mode": "Press the Windows key: does it still open the overview? OpenRazer may lock it in its own kernel module only.",
       "macro_light": "Is a macro light on?", "macro_blink": "Does a macro light blink?"}


class Surprise(Exception):
    pass


class Bench:
    """One device under test: opened, watched, and always given back."""
    def __init__(self, name, node, driver):
        self.name, self.node, self.driver = name, node, driver
        self.device = self.controls = None
        self.before = inputs(node)
        self.open()

    def open(self):
        error = ctypes.c_int()
        self.device = self.driver.v4_open(str(self.node).encode(), ctypes.byref(error))
        if not self.device:
            raise Surprise(f"could not open {self.node}: error {-error.value}")
        self.controls = controls.Controls(self.driver, self.device, PRODUCTS[self.name])

    def close(self):
        if self.device:
            result = self.driver.v4_release(self.device)
            self.driver.v4_close(self.device)
            self.device = None
            return result

    def say(self, what, detail, ok=True):
        print(f"{'PASS' if ok else 'FAIL'}  {self.name:<9}{what:<28}{detail}", flush=True)
        if not ok:
            raise Surprise(what)

    def ask(self, job):
        """Do it as soon as the driver allows, and turn a refusal into a surprise."""
        for _ in range(40):
            try:
                return job()
            except controls.TooSoon:
                time.sleep(.05)
            except controls.ControlError as error:
                raise Surprise(f"{error.kind}: {error}") from None
        raise Surprise("the driver kept saying: too soon")

    def read(self):
        """Every setting the device can tell. All are tried, so one run shows all answers."""
        values, wrong = {}, []
        for name, about in self.controls.abilities["settings"].items():
            if not about["readable"]:
                print(f"      {self.name:<9}{name:<28}this device can't tell", flush=True)
                continue
            try:
                values[name] = self.controls.get(name)
                print(f"      {self.name:<9}{name:<28}{values[name]}", flush=True)
            except controls.ControlError as error:
                wrong.append(name)
                print(f"      {self.name:<9}{name:<28}{error.kind}: {error}", flush=True)
        self.say("read", "nothing was changed so far" if not wrong else f"no usable answer for {', '.join(wrong)}", not wrong)
        return values

    def setting(self, name, old):
        """Change one setting, see it, and set the old value again."""
        if name == "brightness":
            new = 60 if old is None or old > 120 else 255
        else:
            new = 1 - old
        self.ask(lambda: self.controls.set(name, new))
        if old is not None:
            now = self.ask(lambda: self.controls.get(name))
            self.say(name, f"{old} -> {new}, reads {now}. {ASK.get(name, '')}", now == new)
        else:
            self.say(name, f"set to {new}: do you see the change?")
        time.sleep(PAUSE * (3 if name == "game_mode" else 1))
        if name == "brightness":  # this one is left to the driver, to see that it puts things back itself
            result = self.driver.v4_release(self.device)
            self.say(name, "put back by v4_release" if not result else f"v4_release gave error {-result}", not result)
        else:
            self.ask(lambda: self.controls.set(name, old))
        if old is not None:
            now = self.ask(lambda: self.controls.get(name))
            self.say(name, f"back, reads {now}", now == old)

    def polling(self, old):
        """Change the rate and set the old one again. The keyboard may leave for a moment each time."""
        new, results = 500 if old != 500 else 1000, []  # nothing faster than what every computer handles
        for hz in (new, old):
            try:
                self.ask(lambda hz=hz: self.controls.set("polling_rate", hz, True))
            except OSError as error:
                print(f"      {self.name:<9}polling_rate                the keyboard left ({error}); waiting for it", flush=True)
                self.come_back()
            results.append(self.ask(lambda: self.controls.get("polling_rate")))
            time.sleep(PAUSE)
        self.say("polling_rate", f"{old} -> {new}, reads {results[0]}; back, reads {results[1]}", results == [new, old])

    def come_back(self):
        self.close()
        for _ in range(50):
            time.sleep(.2)
            self.node = setup.light_nodes().get(self.name, self.node)
            try:
                self.open()
            except Surprise:
                continue  # not there yet, or the system has not given access yet
            time.sleep(PAUSE / 2)
            self.before = inputs(self.node)  # a returning device has new input numbers
            return
        raise Surprise("the keyboard did not return in 10 s: unplug it, plug it in again, and run `read`")

    def effect(self, name, about):
        colors = ((255, 90, 0), (0, 60, 255))[:about["colors"]]
        for option in range(1, about["options"] + 1) if about["options"] else (0,):
            self.ask(lambda option=option: self.controls.effect(name, option, colors))
            extra = f", {about['option']} {option}" if option else ""
            look = LOOK[name] if (self.name, name) != ("pad", "reactive") else "perhaps nothing: OpenRazer has to trigger this one itself"
            self.say(name + extra, f"accepted. You should see: {look}")
            time.sleep(PAUSE)


def try_controls(only):
    driver, nodes, failed = Direct.load(), setup.light_nodes(), False
    known = set(controls.VALUES) | set(controls.EFFECTS)
    if set(only) - known:
        sys.exit(f"Unknown: {', '.join(set(only) - known)}. Known: {', '.join(sorted(known))}")
    for name in PRODUCTS:
        if name not in nodes:
            print(f"SKIP  {name:<9}not connected")
            continue
        bench = None
        try:
            bench = Bench(name, nodes[name], driver)
            values, able = bench.read(), bench.controls.abilities
            wanted = only or [*(s for s in controls.VALUES if s != "polling_rate"), *controls.EFFECTS, "polling_rate"]
            for what in sorted(wanted, key=lambda w: w == "polling_rate"):
                if what == "polling_rate" and what in able["settings"]:
                    bench.polling(values[what])
                elif what in able["settings"]:
                    bench.setting(what, values.get(what))
                elif what in able["effects"]:
                    bench.effect(what, able["effects"][what])
            result = bench.close()
            bench.say("release", "settings and spectrum put back" if not result else f"error {-result}", not result)
            time.sleep(PAUSE / 4)
            after = inputs(bench.node)
            bench.say("typing", f"{len(after)} input devices unchanged", bool(after) and after == bench.before)
        except (Surprise, OSError) as problem:
            failed = True
            print(f"STOP  {name:<9}{problem}. Everything changed is being put back; the rest was not tried.", flush=True)
            break
        finally:
            if bench:
                bench.close()
    print("Controls:", "FAIL" if failed else "PASS. Now unplug the keyboard, plug it in, and run `read`: are the values the first ones?")
    return failed


def read_only():
    driver, nodes = Direct.load(), setup.light_nodes()
    if "keyboard" not in nodes:
        sys.exit("No keyboard is connected")
    error = ctypes.c_int()
    device = driver.v4_open(str(nodes["keyboard"]).encode(), ctypes.byref(error))
    if not device:
        sys.exit(f"Could not open the keyboard: error {-error.value}")
    for name, value in controls.Controls(driver, device, PRODUCTS["keyboard"]).read().items():
        print(f"{name:<15}{'no usable answer' if value is None else value}")
    driver.v4_close(device)  # without v4_release, which would start the spectrum effect


def main():
    lock = ipc.single_instance("Controller")
    if not lock:
        sys.exit("V4 Lighting is running. Close it first: python3 v4lighting.py --quit")
    if sys.argv[1:2] == ["read"]:
        return read_only()
    if sys.argv[1:2] == ["controls"]:
        return try_controls(sys.argv[2:])
    nodes = setup.light_nodes()
    wanted = sys.argv[1:] or list(SIZES)
    failed = False
    driver = Direct.load()
    for name in wanted:
        def check(what, ok, detail):
            nonlocal failed
            failed |= not ok
            print(f"{'PASS' if ok else 'FAIL'}  {name:<9}{what:<9} {detail}", flush=True)
        if name not in nodes:
            check("version", False, "not connected")
            continue
        before = inputs(nodes[name])
        error = ctypes.c_int()
        device = driver.v4_open(str(nodes[name]).encode(), ctypes.byref(error))
        if not device:
            check("version", False, f"could not open {nodes[name]}: error {-error.value}")
            continue
        version = driver.v4_version(device)
        check("version", version > 0, f"firmware {version >> 8}.{version & 255}")
        serial = ctypes.create_string_buffer(23)
        error = driver.v4_serial(device, serial)
        check("serial", error == 0, f"{len(serial.value)} letters and digits, not shown here" if not error else f"error {-error}")
        answers, times = {}, []
        for color, rgb in COLORS.items():
            data = bytes(rgb) * SIZES[name]
            start = time.monotonic()
            result = driver.v4_frame(device, data, len(data))
            times.append(time.monotonic() - start)
            answers[color] = result or driver.v4_status(device)
            time.sleep(1)
        result = driver.v4_release(device)
        answers["spectrum"] = result or driver.v4_status(device)
        check("accepted", set(answers.values()) == {2}, f"{answers}")
        check("speed", max(times) < .033, f"slowest full frame {max(times) * 1000:.1f} ms")
        driver.v4_close(device)
        time.sleep(.5)
        after = inputs(nodes[name])
        check("typing", before == after and before, f"{len(after)} input devices unchanged")
    print("Real device:", "FAIL" if failed else "PASS. Did you see red, green, blue, white, then the spectrum?")
    return failed


if __name__ == "__main__":
    try:
        sys.exit(main())
    except NotReady as problem:
        sys.exit(str(problem))
