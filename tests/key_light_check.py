#!/usr/bin/env python3
"""Checks native/key_light.c, the program that runs as root for lights on a part that also reports keys, on simulated devices. No real one is
touched, and nothing here is root but in a container without a network. What its drivers send is in families_check.py.

    python3 tests/key_light_check.py

Pass criteria, written before the first run:

 use        anything but "hidraw" with a number, or the name of a USB interface in configuration 1: exit code 2, not a word, and nothing is sent
 picture    it says 0, the number of lights and the version; a picture gives exactly the reports of the family's frame(), and the answer 0; at the end of
            the line the device gets exactly CLOSING, and the exit code is 0. A picture that is cut off is not shown
 unread     the device file is opened for writing only: one that gives no right to read is enough
 signal     SIGTERM, SIGHUP and SIGINT, while it waits and while pictures come in without a pause: CLOSING, and it ends within a second
 refused    another product, another interface, a file that isn't there, and the right one without keys. For one without a device file: a way to
            report something, two configurations, another class, another interface, and a driver of Linux on it. An error each time, and nothing is sent
 twice      while it has a device, a second one gets EBUSY, and the device nothing
 gone       unplugged between two pictures: an error for the next one, and it ends within a second, as it does with a device that never answers
 rights     once it is open: no way to get rights back, no file that it could open, no core file, and nobody may look into it. As root also: the user and
            group "nobody", no other group, no capability
 app        the app's side of it (Helper in v4/devices/backends/hid.py): not allowed by the user is EACCES; silence is ETIMEDOUT and an end is EIO, in time
 broken     every broken copy is caught, by the check that is there for it
"""
import errno
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE / "support")]
import families_check as families  # noqa: E402
import key_light  # noqa: E402

KEYED, ALONE = (families.told(name) for name in ("razer-keys", "hyperx-mat"))
IMAGE = "ubuntu:22.04"


class Program:
    """key-light with the simulated devices in front of the system's calls."""
    def __init__(self, path, *arguments):
        self.process = subprocess.Popen([path, *arguments], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0,
                                        env={"LD_PRELOAD": str(path.with_name("fake.so")), "PATH": os.environ["PATH"]})

    def hear(self, count=1):
        said = b""
        while len(said) < 4 * count and (more := self.process.stdout.read(4 * count - len(said))):
            said += more
        return struct.unpack(f"={len(said) // 4}i", said[:len(said) // 4 * 4])

    def draw(self, rgb):
        self.process.stdin.write(rgb)
        return self.hear()

    def end(self, seconds=5):
        """Its exit code, or None if it is still there"""
        try:
            self.process.stdin.close()
            return self.process.wait(seconds)
        except subprocess.TimeoutExpired:
            return None
        finally:
            self.process.kill()
            self.process.stdout.close()


def trial(work, native, only=None):
    """{name of the check: (passed, details)} of the program built from `native`"""
    found, hid = {}, work / "hid"
    hid.mkdir(parents=True)
    (hid / "usb").mkdir()
    shutil.copy(FAKE, work / "fake.so")
    program = key_light.build(work, hid, native=native, *("-w",) if only else ("-g", "-fsanitize=undefined", "-fno-sanitize-recover=all"))
    keys, alone = families.device(hid, KEYED, name="hidraw70"), families.device(hid, ALONE, name="hidraw71")
    side = f"1-71:1.{ALONE.INTERFACE}"

    def refusal(argument, entry):
        """What it said, its exit code, and what the device got"""
        it = Program(program, *argument)
        return it.hear(3), it.end(), [way for way, *_ in families.sent(entry)]

    def use():
        wrong = [said for said in ((), ("hidraw70", "hidraw70"), *((one,) for one in ("", "hidraw", "hidrawx", "hidraw70x", "hidraw12345", "../hid/hidraw70", "hidraw70/../hidraw70", "/dev/hidraw70", "1-71", "1-71:2.0",
                 "1-71:1.", "1-71:1.0x", "1-71:1.000", "1-71:1.0/..", "1..71:1.0", "1-71/../1-71:1.0", "-71:1.0", "1-" + "7" * 60 + ":1.0", "-h")))
                 if refusal(said, keys) != ((), 2, []) or families.sent(alone)]
        return not wrong, wrong

    def picture():
        wrong = []
        for f, entry, argument in ((KEYED, keys, "hidraw70"), (ALONE, alone, side)):
            it, rgb = Program(program, argument), families.colors(f.LIGHTS)
            first, said = it.hear(3), it.draw(rgb)
            shown = families.plain(families.sent(entry))
            it.process.stdin.write(rgb[::-1][:-1])  # one byte is lacking
            code, back = it.end(), families.plain(families.sent(entry))
            wrong += [(argument, first, said, code, len(shown), len(back))] * ((first, said, code) != ((0, f.LIGHTS, f.VERSION), (0,), 0) or shown != [*f.OPENING, *f.frame(rgb)] or back != f.CLOSING)
        return not wrong, wrong

    def unread():
        (keys / "node").chmod(0o200)
        it = Program(program, "hidraw70")
        said = it.hear(3)[:1], it.end()
        (keys / "node").chmod(0o600)
        families.sent(keys)
        return said == ((0,), 0), said

    def signals():
        wrong = []
        for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            for busy in (False, True):
                it = Program(program, "hidraw70")
                it.hear(3)
                it.draw(families.colors(KEYED.LIGHTS))
                stop = threading.Event()

                def feed():
                    for i in range(500):
                        try:
                            it.draw(families.colors(KEYED.LIGHTS, i))
                        except (OSError, ValueError):
                            return
                        if stop.is_set():
                            return
                feeder = threading.Thread(target=feed)
                if busy:
                    feeder.start()
                    time.sleep(.1)
                it.process.send_signal(number)
                try:
                    code = it.process.wait(1)
                except subprocess.TimeoutExpired:
                    code = None
                stop.set()
                if busy:
                    feeder.join()
                back = families.plain(families.sent(keys))[-len(KEYED.CLOSING):]
                it.end()
                families.sent(keys)
                wrong += [(number.name, busy, code)] * (code != 0 or back != KEYED.CLOSING)
        return not wrong, wrong

    def refused():
        wrong, places = [], iter(range(80, 99))
        # what is different, the arguments of device(), other bytes of the descriptors (byte 17: configurations; 32: class of the interface; 29: its number), the error
        for about, f, different, bytes_, error in (
                ("product", KEYED, {"number": "1532:0f00"}, None, errno.ENODEV), ("interface", KEYED, {"interface": 0}, None, errno.ENODEV),
                ("no keys", KEYED, {"descriptor": KEYED.DESCRIPTOR.removeprefix(families.KEYS)}, None, errno.EACCES),
                ("product", ALONE, {"number": "0951:1706"}, {}, errno.ENODEV), ("configurations", ALONE, {}, {17: 2}, errno.ENODEV), ("class", ALONE, {}, {32: 8}, errno.ENODEV),
                ("another interface", ALONE, {}, {29: 5}, errno.ENODEV), ("a way to report", ALONE, {}, "in", errno.EACCES), ("a driver has it", ALONE, {}, "busy", errno.EBUSY)):
            name = f"hidraw{next(places)}"
            entry = families.device(hid, f, name=name, **different)
            if bytes_ == "in":
                vendor, product = (int(part, 16) for part in f.ID.split(":"))
                (entry / "usb").write_bytes(key_light.endpoints(vendor, product, f.INTERFACE, 0x81, len(f.DESCRIPTOR)))
            elif bytes_ == "busy":
                (entry / "busy").touch()
            elif bytes_:
                vendor, product = (int(part, 16) for part in f.ID.split(":"))
                (entry / "usb").write_bytes(key_light.endpoints(vendor, product, f.INTERFACE, None, len(f.DESCRIPTOR), bytes_))
            got = refusal((name if f is KEYED else f"1-{name[6:]}:1.{f.INTERFACE}",), entry)
            wrong += [(about, got)] * (got != ((-error, 0, 0), 1, []))
        got = refusal(("hidraw99",), keys)
        return not wrong and got == ((-errno.ENODEV, 0, 0), 1, []), [*wrong, got]

    def twice():
        it = Program(program, "hidraw70")
        it.hear(3)
        families.sent(keys)
        second = refusal(("hidraw70",), keys)
        return (second, it.end()) == (((-errno.EBUSY, 0, 0), 1, []), 0), second

    def gone():
        wrong = []
        for f, entry, argument in ((KEYED, keys, "hidraw70"), (ALONE, alone, side)):
            it = Program(program, argument)
            it.hear(3)
            it.draw(families.colors(f.LIGHTS))
            (entry / "gone").touch()
            began, said = time.monotonic(), it.draw(families.colors(f.LIGHTS, 5))
            code = it.end(2)
            wrong += [(argument, said, code)] * (not said or said[0] >= 0 or code is None or time.monotonic() - began > 1)
            (entry / "gone").unlink()
            families.sent(entry)
        (keys / "mute").touch()
        began, got = time.monotonic(), refusal(("hidraw70",), keys)
        (keys / "mute").unlink()
        return not wrong and got[:2] == ((-errno.ETIMEDOUT, 0, 0), 1) and set(got[2]) <= {"f", "a"} and time.monotonic() - began < 5, (wrong, got)

    def rights():
        (work / "real").mkdir()
        real = key_light.build(work / "real", hid, native=native, files=1)  # as root has it: after this it could not even open the files of the simulated device
        shutil.copy(FAKE, work / "real/fake.so")
        it = Program(real, side)
        it.hear(3)
        about = Path(f"/proc/{it.process.pid}")
        status, limits = (dict(re.findall(r"^([^\t:]+?)(?::|  +)\s*(.*)$", (about / name).read_text(), re.M)) for name in ("status", "limits"))
        try:
            closed = not os.listdir(about / "fd")
        except PermissionError:
            closed = True
        it.end()
        families.sent(alone)
        found = status["NoNewPrivs"], limits["Max open files"].split()[:2], limits["Max core file size"].split()[:2], closed
        return found == ("1", ["1", "1"], ["0", "0"], True), found

    for check in (use, picture, unread, signals, refused, twice, gone, rights):
        name = check.__name__.replace("signals", "signal")
        if only is None or name == only:
            found[name] = check()
    return found


def as_root(work):
    """The same program, as root in a container: what is left of its rights once the device is open. It is started and looked at by a shell."""
    if not shutil.which("docker") or subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True).returncode:
        return None
    hid = work / "hid"
    (hid / "usb").mkdir(parents=True)
    side = f"1-71:1.{ALONE.INTERFACE}"
    families.device(hid, ALONE, name="hidraw71")
    key_light.build(work, hid, files=1, seen="/work/hid")
    shutil.copy(FAKE, work / "fake.so")
    inside = (f"mkfifo /tmp/in; LD_PRELOAD=/work/fake.so /work/key-light {side} </tmp/in >/tmp/out & it=$!; exec 3>/tmp/in; "
              "for i in 1 2 3 4 5 6 7 8 9 10; do [ -s /tmp/out ] && break; sleep .2; done; cat /proc/$it/status; od -An -td4 /tmp/out; exec 3>&-; wait $it; echo code $?")
    run = subprocess.run(["docker", "run", "--rm", "--pull", "never", "--network", "none", "-v", f"{work}:/work", IMAGE, "sh", "-c", inside], capture_output=True, text=True, timeout=60)
    status = dict(re.findall(r"^(\w+):[ \t]*(.*)$", run.stdout, re.M))
    found = status.get("Uid", "").split(), status.get("Gid", "").split(), status.get("Groups"), *(int(status.get(name, "1"), 16) for name in ("CapEff", "CapPrm", "CapInh"))
    return found == (["65534"] * 4, ["65534"] * 4, "", 0, 0, 0) and "code 0" in run.stdout, (found, run.stdout[-60:], run.stderr[-300:])


def app(work):
    """Programs in the place of pkexec that do what they should not"""
    import ctypes
    from v4.devices.backends import hid
    ready = r"import os, struct, sys, time; say = lambda *n: os.write(1, struct.pack(f'={len(n)}i', *n)); "
    wrong = []
    hid.Helper.OPENS, hid.Helper.DRAWS, hid.Helper.ENDS = .7, .5, .2
    for about, does, opened, drawn in (
            ("the user says no", "sys.exit(126)", errno.EACCES, None), ("may not start it", "sys.exit(127)", errno.EACCES, None), ("ends", "sys.exit(1)", errno.EIO, None),
            ("is silent", "time.sleep(4)", errno.ETIMEDOUT, None), ("half a word", "os.write(1, b'123456'); time.sleep(4)", errno.ETIMEDOUT, None), ("refuses", "say(-19, 0, 0)", errno.ENODEV, None),
            ("works", "say(0, 2, 7); os.read(0, 6) == b'abcdef' and say(0); os.read(0, 1)", 0, 0), ("a wrong picture", "say(0, 2, 7); os.read(0, 6); say(-71)", 0, -71),
            ("dies later", "say(0, 2, 7)", 0, "gone"), ("hangs later", "say(0, 2, 7); time.sleep(4)", 0, -errno.ETIMEDOUT)):
        helper, error = hid.Helper(), ctypes.c_int()
        helper.COMMAND = sys.executable, "-c", ready + does
        began = time.monotonic()
        handle = helper.hl_open(b"hidraw7", 0, ctypes.byref(error), None, 0)
        got = None
        if handle:
            if drawn == "gone":
                handle.wait()
            got = helper.hl_frame(handle, b"abcdef", 6)
            if (helper.hl_lights(handle), helper.hl_version(handle)) != (2, 7):
                got = "wrong numbers"
            helper.hl_close(handle)
        helper.process.kill()
        helper.process.wait()
        if (-error.value or 0) != opened or bool(handle) == bool(opened) or (got not in (-errno.EPIPE, -errno.EIO) if drawn == "gone" else got != drawn) or time.monotonic() - began > 3:
            wrong.append((about, error.value, got))
    return not wrong, wrong


# name, the check that must notice it, file, what stands there, what comes in its place
BROKEN = (
    ("reads", "unread", "hid_keys.h", "return open(path, O_WRONLY |", "return open(path, O_RDWR |"),
    ("any-argument", "use", "key_light.c", " && strspn(said + 6, \"0123456789\") == length - 6", ""),
    ("other-configuration", "use", "key_light.c", 'strncmp(said + whole, ":1.", 3)', 'said[whole] != \':\''),
    ("cut-off", "picture", "key_light.c", "if (more <= 0)\n            return 0;", "if (more <= 0)\n            return got > 0;"),
    ("keeps-the-light", "picture", "key_light.c", "if (h && drawn)", "if (0)"),
    ("no-signal", "signal", "key_light.c", "{.sa_handler = end}", "{.sa_handler = SIG_DFL}"),
    ("signal-late", "signal", "key_light.c", "if (ended)", "if (0)"),
    ("any-class", "refused", "hid_keys.h", "ours && one[5] != USB_CLASS_HID", "0"),
    ("reports", "refused", "hid_keys.h", "one[2] & USB_DIR_IN", "0"),
    ("configurations", "refused", "hid_keys.h", " || d[17] != 1", ""),
    ("any-interface", "refused", "hid_keys.h", "ours = one[2] == hk.interface;", "ours = 1;"),
    ("in-use", "refused", "hid_keys.h", " || ioctl(hk.fd, USBDEVFS_CLAIMINTERFACE, &claimed)", " || (ioctl(hk.fd, USBDEVFS_CLAIMINTERFACE, &claimed), 0)"),
    ("without-keys", "refused", "hid_light.h", "FAMILY.keyed && fd != hk.fd && hl_has_keys(f->descriptor, f->size)", "FAMILY.keyed && fd != hk.fd"),
    ("many-files", "rights", "key_light.c", " || setrlimit(RLIMIT_NOFILE, &one)", " || (one.rlim_cur && 0)"),
    ("new-rights", "rights", "key_light.c", "prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || ", ""),
    ("looked-into", "rights", "key_light.c", "prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) || ", ""),
)


def broken(work, case):
    name, notices, file, old, new = case
    native = work / name / "native"
    shutil.copytree(key_light.NATIVE, native, ignore=shutil.ignore_patterns("prebuilt"))
    text = (native / file).read_text()
    if text.count(old) != 1:
        return False, f"{old!r} stands {text.count(old)} times in {file}"
    (native / file).write_text(text.replace(old, new))
    passed, about = trial(work / name, native, notices)[notices]
    return not passed, f"'{notices}' " + (f"says {str(about)[:90]}" if not passed else "did not notice it")


def main():
    global FAKE
    with tempfile.TemporaryDirectory(dir="/dev/shm" if os.access("/dev/shm", os.W_OK) else None) as folder:
        work = Path(folder)
        FAKE = Path(families.simulated(work)["LD_PRELOAD"])
        found = trial(work / "real", key_light.NATIVE)
        for name, (passed, about) in found.items():
            families.check(name, passed, "" if passed else about)
        rooted = as_root(work / "root")
        if rooted:
            families.check("rights, as root", rooted[0], rooted[1] if not rooted[0] else "")
        families.check("app", *app(work))
        with ThreadPoolExecutor(4) as pool:
            for case, (passed, about) in zip(BROKEN, pool.map(lambda case: broken(work, case), BROKEN)):
                families.check(f"broken {case[0]}", passed, about)
    print("Key light check: " + ("PASS" if all(families.results) else "FAIL"))
    if not rooted:
        print(f"NOT RUN: rights, as root: there is no Docker with {IMAGE} here")
    return not all(families.results)


if __name__ == "__main__":
    sys.exit(main())
