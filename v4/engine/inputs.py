"""What the effects react to: key presses, idle time and system playback, per platform."""
import collections
import ctypes
import ctypes.util
import logging
import math
import os
import subprocess
import sys
import threading
import time
import weakref

import numpy as np

from ..core.layout import WINDOWS_KEYS, X11_KEYS

WINDOWS = sys.platform == "win32"


def _x11():
    name = ctypes.util.find_library("X11")
    if not name:
        raise RuntimeError("Key presses need an X11 session.")
    x = ctypes.CDLL(name)
    x.XOpenDisplay.restype = ctypes.c_void_p
    x.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x.XDefaultRootWindow.restype = ctypes.c_ulong
    x.XCloseDisplay.argtypes = [ctypes.c_void_p]
    display = x.XOpenDisplay(None)
    if not display:
        raise RuntimeError("Key presses need an X11 session.")
    return x, display


def key_reader():
    """Return a function giving the LED positions held down now. No text, no history."""
    if WINDOWS:
        state = ctypes.windll.user32.GetAsyncKeyState
        return lambda: {place for vk, place in WINDOWS_KEYS.items() if state(vk) & 0x8000}
    if os.environ.get("XDG_SESSION_TYPE") == "wayland":
        raise RuntimeError("Wayland hides key presses from apps. Log in with 'Ubuntu on Xorg' for this effect.")
    x, display = _x11()
    held = ctypes.create_string_buffer(32)

    def read():
        x.XQueryKeymap(display, held)
        return {place for code, place in X11_KEYS.items() if held.raw[code >> 3] >> (code & 7) & 1}
    # X allows 256 connections, so close this one with its reader. Not at exit, when a thread may still be reading.
    weakref.finalize(read, x.XCloseDisplay, display).atexit = False
    return read


def idle_reader():
    """Return a function giving seconds since the last input, or None if the system can't say."""
    if WINDOWS:
        class Info(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]

        def read():
            info = Info(ctypes.sizeof(Info))
            ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
            return ((ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000
        return read

    class Info(ctypes.Structure):
        _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                    ("until", ctypes.c_ulong), ("idle", ctypes.c_ulong), ("mask", ctypes.c_ulong)]
    name = ctypes.util.find_library("Xss")
    if not name or os.environ.get("XDG_SESSION_TYPE") == "wayland":
        return None
    try:
        x, display = _x11()
    except RuntimeError:
        return None
    query = ctypes.CDLL(name).XScreenSaverQueryInfo
    query.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Info)]
    root, info = x.XDefaultRootWindow(display), Info()

    def read():
        return info.idle / 1000 if query(display, root, ctypes.byref(info)) else 0
    return read


class Keys:
    """Collects new key presses as LED positions."""
    def __init__(self):
        self.info = ""
        self.pressed = collections.deque(maxlen=32)
        self.stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            read = key_reader()
        except RuntimeError as error:
            self.info = str(error)
            return
        before = read()
        while not self.stop.wait(.005):
            now = read()
            self.pressed.extend(now - before)
            before = now


class _RawEvent(ctypes.Structure):  # XIRawEvent, of which XGenericEventCookie shares the start
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("sent", ctypes.c_int),
                ("display", ctypes.c_void_p), ("extension", ctypes.c_int), ("evtype", ctypes.c_int),
                ("time", ctypes.c_ulong), ("device", ctypes.c_int), ("source", ctypes.c_int), ("detail", ctypes.c_int)]


class _Cookie(ctypes.Structure):
    _fields_ = [*_RawEvent._fields_[:6], ("cookie", ctypes.c_uint), ("data", ctypes.POINTER(_RawEvent)),
                ("rest", ctypes.c_long * 24)]


class _Selection(ctypes.Structure):  # XIEventMask
    _fields_ = [("device", ctypes.c_int), ("length", ctypes.c_int), ("mask", ctypes.c_void_p)]


def _raw_events():
    """X11: a function giving every press and release since its last call, or None without XInput 2.

    The server queues them with its own 1 ms clock and without auto-repeat, so reading late loses nothing."""
    name = ctypes.util.find_library("Xi")
    if WINDOWS or not name:
        return None
    x, display = _x11()
    xi = ctypes.CDLL(name)
    xi.XIQueryVersion.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_int)] * 2
    xi.XISelectEvents.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_int]
    x.XQueryExtension.argtypes = [ctypes.c_void_p, ctypes.c_char_p] + [ctypes.POINTER(ctypes.c_int)] * 3
    x.XPending.argtypes = [ctypes.c_void_p]
    for function in (x.XNextEvent, x.XGetEventData, x.XFreeEventData):
        function.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    extension, major, minor, bits = ctypes.c_int(), ctypes.c_int(2), ctypes.c_int(1), (ctypes.c_ubyte * 2)(0, 0x60)
    selection = _Selection(1, 2, ctypes.cast(bits, ctypes.c_void_p))  # key press and release of every keyboard
    if (not x.XQueryExtension(display, b"XInputExtension", ctypes.byref(extension), ctypes.byref(ctypes.c_int()),
                              ctypes.byref(ctypes.c_int()))
            or xi.XIQueryVersion(display, ctypes.byref(major), ctypes.byref(minor))
            or xi.XISelectEvents(display, x.XDefaultRootWindow(display), ctypes.byref(selection), 1)):
        x.XCloseDisplay(display)
        return None
    x.XFlush.argtypes = [ctypes.c_void_p]
    x.XFlush(display)  # start now, not at the first take()
    event = _Cookie()

    def take():
        events = []
        while x.XPending(display):
            x.XNextEvent(display, ctypes.byref(event))
            if event.type == 35 and event.extension == extension.value and x.XGetEventData(display, ctypes.byref(event)):
                raw = event.data.contents
                if raw.detail in X11_KEYS:
                    events.append((raw.time, X11_KEYS[raw.detail], raw.evtype == 13))
                x.XFreeEventData(display, ctypes.byref(event))
        return events
    weakref.finalize(take, x.XCloseDisplay, display).atexit = False
    return take


class KeyEvents:
    """Presses and releases as (milliseconds, LED position, is down), for the key tester. Close it after use.

    Exact on X11. On Windows, or without XInput, a thread compares the held keys every 5 ms instead, so a release
    and press within one interval look like nothing happened. Raises RuntimeError where keys can't be read."""
    def __init__(self):
        self.held = key_reader()
        self.take = _raw_events()
        self.exact = bool(self.take)
        self.stop = threading.Event()
        if not self.exact:
            self.queue = collections.deque(maxlen=4096)
            self.take = lambda: [self.queue.popleft() for _ in range(len(self.queue))]
            threading.Thread(target=self._poll, args=(key_reader(),), daemon=True).start()

    def _poll(self, read):
        before = read()
        while not self.stop.is_set():
            time.sleep(.005)  # finer than Event.wait on Windows
            now, ms = read(), round(time.monotonic() * 1000)
            self.queue.extend([(ms, place, False) for place in before - now] + [(ms, place, True) for place in now - before])
            before = now

    def close(self):
        self.stop.set()
        self.held = self.take = None


class Analyzer:
    """Turns samples into 110 log-spaced bands from 30 Hz to 20 kHz, plus the peak frequency."""
    def __init__(self, rate):
        self.rate = rate
        self.size = 8192 * max(1, round(rate / 48000))
        self.windows = [np.hanning(self.size // div) for div in (1, 2, 8)]
        self.edges = np.geomspace(30, min(20000, rate * .48), 111)
        self.centers = np.sqrt(self.edges[:-1] * self.edges[1:])
        self.env = np.zeros(110)
        self.last = time.monotonic()

    def analyze(self, samples, gain=0, release=.14):
        # Long windows resolve bass, short ones follow treble. Channel powers are
        # combined, so opposite phases do not cancel.
        peaks = np.zeros(110)
        top = (0., 0.)
        for w, lo, hi in zip(self.windows, (0, 180, 1200), (180, 1200, 22000)):
            n = len(w)
            size = n * (4 if lo == 0 else 2)
            z = np.fft.rfft(samples[-n:] * w[:, None], n=size, axis=0)
            a = np.sqrt(np.mean(np.abs(z) ** 2, axis=1)) * 2 / w.sum()
            f = np.fft.rfftfreq(size, 1 / self.rate)
            mask = (self.centers >= lo) & (self.centers < hi)
            peaks[mask] = np.interp(self.centers[mask], f, a)
            idx = np.searchsorted(self.edges, f) - 1
            keep = (f >= max(lo, 30)) & (f < min(hi, self.edges[-1])) & (idx >= 0) & (idx < 110)
            np.maximum.at(peaks, idx[keep], a[keep])
            if keep.any():
                k = np.argmax(np.where(keep, a, 0))
                if a[k] > top[0] and 0 < k < len(a) - 1:
                    l, m, r = np.log(a[k - 1:k + 2] + 1e-14)
                    shift = np.clip(.5 * (l - r) / (l - 2 * m + r + 1e-14), -.5, .5)
                    top = (a[k], (k + shift) * self.rate / size)
        now = time.monotonic()
        target = np.clip((20 * np.log10(peaks + 1e-10) + 68 + gain) / 68, 0, 1)
        self.env = np.maximum(target, self.env * math.exp(-(now - self.last) / release))
        self.last = now
        return self.env.copy(), float(top[1]) if top[0] > .0004 else 0.


class Sound:
    """Analyzes system playback. It never opens a microphone and never stores audio."""
    def __init__(self):
        self.info, self.fix = "Opening playback...", None
        self.bands, self.peak = np.zeros(110), None
        self.gain, self.release = 0, .14
        self.chunks = collections.deque(maxlen=40)
        self.stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while not self.stop.is_set():
            try:
                (self._windows if WINDOWS else self._linux)()
            except ImportError:
                self.info = "Install PyAudioWPatch to use this effect (see README)."
            except FileNotFoundError:
                self.info, self.fix = "Reading playback needs one more system package", "sound"
            except Exception as error:
                self.info = "Playback unavailable. Retrying..."
                logging.warning("Playback: %s", error)
            self.bands, self.peak = np.zeros(110), None
            self.stop.wait(2)

    def _linux(self):
        rate, channels = 48000, 2
        process = subprocess.Popen(
            ["parec", "--device=@DEFAULT_MONITOR@", "--format=float32le", f"--rate={rate}",
             f"--channels={channels}", "--latency-msec=20", "--client-name=V4 Lighting"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

        def pump():
            rest = b""
            while data := process.stdout.read1(8192):
                data = rest + data
                whole = len(data) // (4 * channels) * 4 * channels
                rest = data[whole:]
                if whole:
                    self.chunks.append(data[:whole])
        threading.Thread(target=pump, daemon=True).start()
        try:
            self._analyze(rate, channels, lambda: process.poll() is None)
        finally:
            process.kill()
            process.wait()

    def _windows(self):
        import pyaudiowpatch as pa
        with pa.PyAudio() as audio:
            device = audio.get_default_wasapi_loopback()
            rate, channels = int(device["defaultSampleRate"]), device["maxInputChannels"]

            def callback(data, count, info, flags):
                if data:
                    self.chunks.append(data)
                return None, pa.paContinue
            stream = audio.open(format=pa.paFloat32, channels=channels, rate=rate, input=True,
                                input_device_index=device["index"], frames_per_buffer=256,
                                stream_callback=callback)
            try:
                self._analyze(rate, channels, stream.is_active)
            finally:
                stream.close()

    def _analyze(self, rate, channels, alive):
        analyzer = Analyzer(rate)
        buffer = np.zeros((analyzer.size, channels), dtype="float32")
        self.info, self.fix = f"{rate / 1000:g} kHz, {channels} channels", None
        last = time.monotonic()
        while not self.stop.wait(.012):
            if not alive():
                raise RuntimeError("the playback device closed")
            if self.chunks:
                data = b"".join(self.chunks.popleft() for _ in range(len(self.chunks)))
                part = np.frombuffer(data, dtype=np.float32).reshape(-1, channels)[-analyzer.size:]
                buffer = np.roll(buffer, -len(part), axis=0)
                buffer[-len(part):] = part
                last = time.monotonic()
            elif time.monotonic() - last > .09:
                buffer.fill(0)
            else:
                continue
            self.bands, self.peak = analyzer.analyze(buffer, self.gain, self.release)
