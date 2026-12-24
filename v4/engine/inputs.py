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
