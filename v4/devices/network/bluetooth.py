"""Bluetooth lights through BlueZ, the Bluetooth service of Linux. Its D-Bus interface: org.bluez.Device(5),
org.bluez.GattCharacteristic(5) and org.bluez.Adapter(5).

GLib talks to D-Bus. It is part of every Linux desktop and is called directly, so nothing has to be installed.
Addresses never leave this module in a message or an error. Nothing is paired and no other device is touched.
Listening takes the radio's time from the connections. So for a light that is absent nobody listens while another one is connecting or
gets a picture that moves, see _busy(). What the user asks for, as in a search, always goes on.
"""
import ctypes
import json
import logging
import os
import re
import select
import subprocess
import sys
import threading
import time
from collections import deque

from ...system import setup
from . import net

ADDRESS = re.compile(r"[0-9A-F]{2}(:[0-9A-F]{2}){5}")
BLUEZ, DEVICE, ADAPTER, CHARACTERISTIC = "org.bluez", "org.bluez.Device1", "org.bluez.Adapter1", "org.bluez.GattCharacteristic1"
UUID = "0000{}-0000-1000-8000-00805f9b34fb"
_glib = None
_radio, _listeners = threading.Lock(), {}  # who listens now, and whether for the user: BlueZ takes only one search from a program, and one stop ends it
_links, _heard = set(), {}  # the connections; address -> when it was last heard, for lights without a maker's number
STREAM = 5, 2.  # so many messages in so many seconds are a picture that moves
SOON = 12       # seconds after a connection was made faster in which its end counts as caused by that: it takes 5 to be noticed, and a check more
FRESH = 40      # seconds for which a light that was heard is worth a connection without listening again
LATER = "Not found yet. While another Bluetooth light is changing, it is only looked for when you press Search"


class _Later(OSError):
    """Nobody may listen now."""


class Off(net.Refused, OSError):
    """Nothing can be reached before the user does something. To ask costs one question to BlueZ and nothing of the radio's time."""
    pause = 1

    def __init__(self):
        super().__init__(setup.BLUETOOTH_OFF)


class Foreign(OSError):
    """The device lacks the characteristic that the messages go to."""


class _Error(ctypes.Structure):
    _fields_ = [("domain", ctypes.c_uint32), ("code", ctypes.c_int), ("message", ctypes.c_char_p)]


def _load():
    global _glib
    if _glib is None:
        if not sys.platform.startswith("linux"):
            raise OSError("Bluetooth lights work only on Linux so far")
        try:
            lib = ctypes.CDLL("libgio-2.0.so.0")
        except OSError:
            raise OSError("Bluetooth lights need GLib, which is part of every Linux desktop") from None
        p, s, i = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int
        for name, result, arguments in (
                ("g_bus_get_sync", p, [i, p, p]), ("g_variant_parse", p, [p, s, p, p, p]), ("g_variant_unref", None, [p]),
                ("g_variant_get_type_string", s, [p]), ("g_variant_n_children", ctypes.c_size_t, [p]),
                ("g_variant_get_child_value", p, [p, ctypes.c_size_t]), ("g_variant_get_variant", p, [p]),
                ("g_variant_get_string", s, [p, p]), ("g_variant_get_data", p, [p]), ("g_variant_get_size", ctypes.c_size_t, [p]),
                ("g_variant_get_boolean", i, [p]), ("g_variant_get_byte", ctypes.c_uint8, [p]), ("g_variant_get_int16", ctypes.c_int16, [p]),
                ("g_variant_get_uint16", ctypes.c_uint16, [p]), ("g_variant_get_int32", i, [p]), ("g_variant_get_uint32", ctypes.c_uint32, [p]),
                ("g_variant_get_handle", i, [p]), ("g_dbus_error_get_remote_error", p, [p]), ("g_error_free", None, [p]), ("g_free", None, [p]),
                ("g_unix_fd_list_get", i, [p, i, p]), ("g_object_unref", None, [p]),
                ("g_dbus_connection_call_with_unix_fd_list_sync", p, [p, s, s, s, s, p, p, i, i, p, p, p, p])):
            function = getattr(lib, name)
            function.restype, function.argtypes = result, arguments
        _glib = lib
    return _glib


def _raise(error):
    """The D-Bus name of the error only: its text may hold the address."""
    lib, name = _load(), None
    pointer = lib.g_dbus_error_get_remote_error(error)
    if pointer:
        name = ctypes.string_at(pointer).decode("ascii", "replace").rpartition(".")[2]
        lib.g_free(pointer)
    lib.g_error_free(error)
    raise OSError(f"Bluetooth: {name or 'no answer'}")


def _value(variant):
    """A GVariant as plain Python data. It is freed."""
    lib = _load()
    try:
        kind = lib.g_variant_get_type_string(variant).decode()
        numbers = {"b": "boolean", "y": "byte", "n": "int16", "q": "uint16", "i": "int32", "u": "uint32", "h": "handle"}
        if kind in numbers:
            value = getattr(lib, "g_variant_get_" + numbers[kind])(variant)
            return bool(value) if kind == "b" else value
        if kind in "sog":
            return lib.g_variant_get_string(variant, None).decode("utf-8", "replace")
        if kind == "ay":
            return ctypes.string_at(lib.g_variant_get_data(variant), lib.g_variant_get_size(variant))
        if kind == "v":
            return _value(lib.g_variant_get_variant(variant))
        if kind[0] in "a({":
            children = [_value(lib.g_variant_get_child_value(variant, i)) for i in range(lib.g_variant_n_children(variant))]
            return dict(children) if kind.startswith("a{") else children
        return None  # a type that nothing here needs
    finally:
        lib.g_variant_unref(variant)


def _call(path, interface, method, values="()", timeout=5., want_fd=False, to=BLUEZ):
    """Call BlueZ, or another service of the system. `values` is GVariant text. With want_fd the answer's first value is an open file."""
    lib, error, files = _load(), ctypes.c_void_p(), ctypes.c_void_p()
    bus = lib.g_bus_get_sync(1, None, ctypes.byref(error))  # shared by all; never closed
    if not bus:
        _raise(error)
    asked = lib.g_variant_parse(None, values.encode(), None, None, ctypes.byref(error))
    if not asked:
        _raise(error)
    answer = lib.g_dbus_connection_call_with_unix_fd_list_sync(
        bus, to.encode(), path.encode(), interface.encode(), method.encode(), asked, None, 1, int(1000 * timeout), None,
        ctypes.byref(files) if want_fd else None, None, ctypes.byref(error))
    lib.g_variant_unref(asked)
    if not answer:
        _raise(error)
    result = _value(answer)
    if want_fd:
        result[0] = lib.g_unix_fd_list_get(files, result[0], ctypes.byref(error)) if files else -1
        if files:
            lib.g_object_unref(files)
        if result[0] < 0:
            raise OSError("Bluetooth: no channel")
    return result


def _objects():
    return _call("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")[0]


def _radio_on():
    """The adapter to use. Raises Off if there is none that is switched on."""
    radio = next((path for path, interfaces in _objects().items() if interfaces.get(ADAPTER, {}).get("Powered")), None)
    if not radio:
        raise Off
    return radio


def _busy():
    return any(link.connecting or link.streams() for link in list(_links))


def _hush(radio):
    """Stop listening for absent lights, at once. Their threads notice it by themselves."""
    with _radio:
        absent = [me for me, asked in _listeners.items() if not asked]
        for me in absent:
            del _listeners[me]
        if absent and not _listeners:
            try:
                _call(radio, ADAPTER, "StopDiscovery")
            except OSError:
                pass


def seen(seconds=0., until=None, silent=False, asked=True):
    """[{"address", "name", "maker", "data"}] of all devices whose advertisements BlueZ received, with `maker` the number
    in them and `data` what follows. `silent`: also those without such a number, with None, while they are heard. Listens for `seconds`, or until until(devices) is true. Connects to nothing.
    Not `asked` for by the user: ends early, or raises _Later, if another light needs the radio."""
    def devices():
        found = []
        for interfaces in _objects().values():
            device = interfaces.get(DEVICE)
            makers = device and (device.get("ManufacturerData") or ({None: b""} if silent and "RSSI" in device else {}))
            if device and "RSSI" in device:
                _heard[device["Address"]] = time.monotonic()
            for maker, data in makers.items() if makers else ():
                found.append({"address": device["Address"], "name": device.get("Name", ""), "maker": maker, "data": data})
        return found
    now = devices()
    if not seconds or (until and until(now)):
        return now
    radio, me = _radio_on(), object()
    try:
        with _radio:
            if not asked and _busy():
                raise _Later
            _listeners[me] = asked
            if len(_listeners) == 1:
                _call(radio, ADAPTER, "SetDiscoveryFilter", "({'Transport': <'le'>},)")
                _call(radio, ADAPTER, "StartDiscovery")
        end = time.monotonic() + seconds
        while time.monotonic() < end and me in _listeners and not (until and until(now)):
            time.sleep(.25)
            now = devices()
    finally:
        with _radio:
            try:
                if _listeners.pop(me, None) is not None and not _listeners:
                    _call(radio, ADAPTER, "StopDiscovery")
            except OSError:
                pass  # it had not started
    return now


def hurry():
    """Starts the program that setup installs once for each new connection that should be fast. The service calls this with every picture.
    Returns whether there is such a connection and the program is missing."""
    return not all([link.hurry() for link in list(_links)])


class Link:
    """A connection to one device: messages out to one characteristic, and its notifications back. Without `notes` for a device that
    sends none; `handle` is the number of the characteristic, if BlueZ says it. `fast`: pictures that move go to it, and it was seen to
    bear a connection with short pauses. Then it gets one, see hurry()."""
    def __init__(self, address, characteristic, listen=5., notes=True, fast=False):
        if not ADDRESS.fullmatch(address):
            raise ValueError("This is not a Bluetooth address")
        self.path = self.notes = self.hurrying = self.faster = None
        self.address, self.fast, self.told = address, fast, False  # fast: it still waits for that
        self.connecting, self.sent, later = False, deque(maxlen=STREAM[0]), False
        _radio_on()  # first, as BlueZ still knows what it heard before it was switched off
        try:  # BlueZ forgets what it has not heard lately
            seen(listen, lambda devices: any(d["address"] == address for d in devices), not notes, asked=False)
        except _Later:
            later = True
        self.path = next((path for path, i in _objects().items() if i.get(DEVICE, {}).get("Address") == address), None)
        if not notes and time.monotonic() - _heard.get(address, float("-inf")) > FRESH:
            self.path = None  # BlueZ remembers it, but trying would take the radio's time too
        if not self.path:
            raise net.Refused(LATER) if later else OSError("Bluetooth: not in range")
        self.radio = self.path.rpartition("/")[0]
        try:
            # close() doesn't wait for the end of a connection. BlueZ ends it some 2 s later, and with it one made meanwhile.
            end = time.monotonic() + 4
            while _objects().get(self.path, {}).get(DEVICE, {}).get("Connected") and time.monotonic() < end:
                time.sleep(.1)
            self.connecting = True
            _links.add(self)
            _hush(self.radio)
            _call(self.path, DEVICE, "Connect", timeout=15)
            end = time.monotonic() + 10
            while not (objects := _objects()).get(self.path, {}).get(DEVICE, {}).get("ServicesResolved"):
                if time.monotonic() > end:
                    raise OSError("Bluetooth: no services")
                time.sleep(.1)
            uuid = UUID.format(characteristic)
            self.characteristic, self.flags = next(
                ((path, i[CHARACTERISTIC].get("Flags", [])) for path, i in objects.items()
                 if path.startswith(self.path + "/") and i.get(CHARACTERISTIC, {}).get("UUID") == uuid), (None, []))
            if not self.characteristic:
                raise Foreign("Bluetooth: another kind of device")
            handle = re.search("/char([0-9a-f]{4})", self.characteristic)
            self.handle = handle and int(handle[1], 16)
            if notes:
                self.notes, self.size = _call(self.characteristic, CHARACTERISTIC, "AcquireNotify", "(@a{sv} {},)", want_fd=True)
            self.connecting = False
        except BaseException:
            self.close()
            raise

    def hurry(self):
        """Ask for short pauses, beside everything else. False if the program for it is missing."""
        if self.fast and not self.connecting:
            if not setup.LINK.exists():
                if not self.told:
                    logging.info("Bluetooth: the connection stays as fast as it was: the program for more is not installed")
                self.told = True
                return False
            self.fast, self.hurrying = False, threading.Thread(target=self._hurry, daemon=True)
            self.hurrying.start()
        return True

    def _hurry(self):
        try:
            done = subprocess.run(["pkexec", "--disable-internal-agent", str(setup.LINK)], input=self.address, capture_output=True, text=True)
            if done.returncode in (0, 1):  # 1: it is not known whether that worked
                self.faster = time.monotonic()
            said = json.loads(done.stdout) if done.returncode in (0, 6) else {}
            if "interval" in said:
                return logging.info("Bluetooth: %s ms between two turns", said["interval"])
            why = f"refused with error {said['refused']}" if said else (done.stderr.strip().splitlines() or [f"exit code {done.returncode}"])[-1]
        except (OSError, ValueError, KeyError, TypeError) as error:
            why = type(error).__name__
        logging.info("Bluetooth: the connection stays as fast as it was: %s", ADDRESS.sub("...", why))

    def overdone(self):
        """Whether this connection, which has just ended, did so soon after it was made faster."""
        if self.hurrying:
            self.hurrying.join(3)  # it may still wait for the answer
        return self.faster is not None and time.monotonic() - self.faster < SOON

    def send(self, data, sure=True):
        """Returns when the device has confirmed it. Not `sure`: when it is on its way, for data that is replaced soon anyway."""
        self.sent.append(time.monotonic())
        if _listeners and self.streams():
            _hush(self.radio)
        _call(self.characteristic, CHARACTERISTIC, "WriteValue",
              f"([{', '.join(f'byte {b}' for b in data)}], {{'type': <'{'request' if sure else 'command'}'>}})", timeout=3)

    def streams(self):
        return len(self.sent) == STREAM[0] and time.monotonic() - self.sent[0] < STREAM[1]

    def receive(self, timeout):
        """The next notification, or None if none came in time. Raises OSError when the connection has ended."""
        poll = select.poll()
        poll.register(self.notes, select.POLLIN)
        for _, event in poll.poll(max(0, int(1000 * timeout))):
            data = os.read(self.notes, 1024) if event & select.POLLIN else b""
            if not data:
                raise OSError("Bluetooth: connection ended")
            return data
        return None

    def check(self):
        """Raises OSError when the connection has ended, for a device that sends no notifications."""
        if not _objects().get(self.path, {}).get(DEVICE, {}).get("Connected"):
            raise OSError("Bluetooth: connection ended")

    def close(self):
        _links.discard(self)
        if self.notes is not None:
            os.close(self.notes)
            self.notes = None
        if self.path:
            try:
                _call(self.path, DEVICE, "Disconnect", timeout=.2)  # it takes seconds, and nobody needs the answer
            except OSError:
                pass
            self.path = None


if sys.platform == "win32":
    # Keep the BanlanX, SP6xx and ELK lighting protocols shared with Linux.
    try:
        from .bluetooth_windows import Link, seen  # noqa: F401
    except ImportError:
        pass  # The existing backend reports that Bluetooth is unavailable.
