"""Tells the service before the computer sleeps or is switched off.

    watch(leave, back)    from now on leave() is called before that, and back() when it woke

logind says on the system bus what is about to happen, and waits for whoever holds a lock of the kind "delay", 5 seconds unless the computer
is set up in another way (systemd-inhibit(1), InhibitDelayMaxSec in logind.conf(5)). Without a bus or a logind nothing here happens, and the
lights go on in the computer's sleep as they did before.
"""
import ctypes
import logging
import os
import sys
import threading

from ..devices.network import bluetooth  # it has GLib's calls already

LOGIND, MANAGER, HERE = "org.freedesktop.login1", "org.freedesktop.login1.Manager", "/org/freedesktop/login1"
SIGNALS = "PrepareForSleep", "PrepareForShutdown"
WAIT = 4      # seconds that the lights may need to let go, less than logind waits
LONGEST = 60  # seconds awake after which the lights come back also if nobody said that the computer woke


def ours():
    """Whether this is the service of the person at this computer, or of a check that has a bus of its own. One that only has its own folders
    must not hold up the sleep of a real computer."""
    folder = os.environ.get("XDG_RUNTIME_DIR")
    return sys.platform.startswith("linux") and (not folder or folder.rstrip("/") == f"/run/user/{os.getuid()}" or "DBUS_SYSTEM_BUS_ADDRESS" in os.environ)


def _lock():
    """An open file: logind waits until it is closed."""
    return bluetooth._call(HERE, MANAGER, "Inhibit", "('sleep:shutdown', 'V4 Lighting', 'Gives the lights back', 'delay')", want_fd=True, to=LOGIND)[0]


def _listen(leave, back):
    lib, p, s, u = bluetooth._load(), ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint
    heard = ctypes.CFUNCTYPE(None, p, s, s, s, s, p, p)
    for name, result, arguments in (("g_main_context_new", p, []), ("g_main_context_push_thread_default", None, [p]), ("g_main_context_iteration", ctypes.c_int, [p, ctypes.c_int]),
                                    ("g_variant_ref", p, [p]), ("g_dbus_connection_set_exit_on_close", None, [p, ctypes.c_int]),
                                    ("g_dbus_connection_signal_subscribe", u, [p, s, s, s, s, s, u, heard, p, p])):
        function = getattr(lib, name)
        function.restype, function.argtypes = result, arguments
    context = lib.g_main_context_new()
    lib.g_main_context_push_thread_default(context)  # what is subscribed to here is called here
    lock = [_lock()]  # raises OSError without a bus or a logind
    bus = lib.g_bus_get_sync(1, None, None)
    lib.g_dbus_connection_set_exit_on_close(bus, 0)  # else the service would end with the bus

    def called(_, __, ___, ____, name, values, _____):
        begins = bluetooth._value(lib.g_variant_ref(values)) == [True]
        logging.info("%s: %s", name.decode(), "the lights are given back" if begins else "the lights come back")
        try:
            leave() if begins else back()
        finally:
            if lock and begins:
                os.close(lock.pop())
            elif not lock and not begins:
                try:
                    lock.append(_lock())
                except OSError as error:
                    logging.info("The next sleep will not wait for the lights: %s", error)
    called = heard(called)
    for name in SIGNALS:
        lib.g_dbus_connection_signal_subscribe(bus, LOGIND.encode(), MANAGER.encode(), name.encode(), HERE.encode(), None, 0, called, None, None)
    while True:
        lib.g_main_context_iteration(context, 1)


def watch(leave, back):
    def work():
        try:
            _listen(leave, back)
        except OSError as error:
            logging.info("Sleep is not noticed: %s", str(error).removeprefix("Bluetooth: "))
    threading.Thread(target=work, name="sleep", daemon=True).start()
