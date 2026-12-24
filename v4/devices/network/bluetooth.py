"""Bluetooth lights through BlueZ, the Bluetooth service of Linux. Its D-Bus interface: org.bluez.Device(5),
org.bluez.GattCharacteristic(5) and org.bluez.Adapter(5).

GLib talks to D-Bus. It is part of every Linux desktop and is called directly, so nothing has to be installed.
Addresses never leave this module in a message or an error. Nothing is paired and no other device is touched.
"""
import ctypes
import os
import re
import select
import sys
import threading
import time

ADDRESS = re.compile(r"[0-9A-F]{2}(:[0-9A-F]{2}){5}")
BLUEZ, DEVICE, ADAPTER, CHARACTERISTIC = "org.bluez", "org.bluez.Device1", "org.bluez.Adapter1", "org.bluez.GattCharacteristic1"
UUID = "0000{}-0000-1000-8000-00805f9b34fb"
_glib = None
_radio, _listeners = threading.Lock(), []  # who listens now: BlueZ takes only one search from a program, and one stop ends it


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


def _call(path, interface, method, values="()", timeout=5., want_fd=False):
    """Call BlueZ. `values` is GVariant text. With want_fd the answer's first value is an open file."""
    lib, error, files = _load(), ctypes.c_void_p(), ctypes.c_void_p()
    bus = lib.g_bus_get_sync(1, None, ctypes.byref(error))  # shared by all; never closed
    if not bus:
        _raise(error)
    asked = lib.g_variant_parse(None, values.encode(), None, None, ctypes.byref(error))
    if not asked:
        _raise(error)
    answer = lib.g_dbus_connection_call_with_unix_fd_list_sync(
        bus, BLUEZ.encode(), path.encode(), interface.encode(), method.encode(), asked, None, 1, int(1000 * timeout), None,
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


def seen(seconds=0., until=None, silent=False):
    """[{"address", "name", "maker", "data"}] of all devices whose advertisements BlueZ received, with `maker` the number
    in them and `data` what follows. `silent`: also those without such a number, with None, while they are heard. Listens for `seconds`, or until until(devices) is true. Connects to nothing."""
    def devices():
        found = []
        for interfaces in _objects().values():
            device = interfaces.get(DEVICE)
            makers = device and (device.get("ManufacturerData") or ({None: b""} if silent and "RSSI" in device else {}))
            for maker, data in makers.items() if makers else ():
                found.append({"address": device["Address"], "name": device.get("Name", ""), "maker": maker, "data": data})
        return found
    now = devices()
    if not seconds or (until and until(now)):
        return now
    radio = next((path for path, interfaces in _objects().items() if interfaces.get(ADAPTER, {}).get("Powered")), None)
    if not radio:
        raise OSError("Bluetooth is off")
    me = object()
    try:
        with _radio:
            _listeners.append(me)
            if len(_listeners) == 1:
                _call(radio, ADAPTER, "SetDiscoveryFilter", "({'Transport': <'le'>},)")
                _call(radio, ADAPTER, "StartDiscovery")
        end = time.monotonic() + seconds
        while time.monotonic() < end and not (until and until(now)):
            time.sleep(.25)
            now = devices()
    finally:
        with _radio:
            _listeners.remove(me)
            try:
                if not _listeners:
                    _call(radio, ADAPTER, "StopDiscovery")
            except OSError:
                pass  # it had not started
    return now


class Link:
    """A connection to one device: messages out to one characteristic, and its notifications back. Without `notes` for a device that
    sends none; `handle` is the number of the characteristic, if BlueZ says it."""
    def __init__(self, address, characteristic, listen=5., notes=True):
        if not ADDRESS.fullmatch(address):
            raise ValueError("This is not a Bluetooth address")
        self.path = self.notes = None
        seen(listen, lambda devices: any(d["address"] == address for d in devices), not notes)  # BlueZ forgets what it has not heard lately
        self.path = next((path for path, i in _objects().items() if i.get(DEVICE, {}).get("Address") == address), None)
        if not self.path:
            raise OSError("Bluetooth: not in range")
        try:
            # close() doesn't wait for the end of a connection. BlueZ ends it some 2 s later, and with it one made meanwhile.
            end = time.monotonic() + 4
            while _objects().get(self.path, {}).get(DEVICE, {}).get("Connected") and time.monotonic() < end:
                time.sleep(.1)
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
        except BaseException:
            self.close()
            raise

    def send(self, data, sure=True):
        """Returns when the device has confirmed it. Not `sure`: when it is on its way, for data that is replaced soon anyway."""
        _call(self.characteristic, CHARACTERISTIC, "WriteValue",
              f"([{', '.join(f'byte {b}' for b in data)}], {{'type': <'{'request' if sure else 'command'}'>}})", timeout=3)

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
        if self.notes is not None:
            os.close(self.notes)
            self.notes = None
        if self.path:
            try:
                _call(self.path, DEVICE, "Disconnect", timeout=.2)  # it takes seconds, and nobody needs the answer
            except OSError:
                pass
            self.path = None
