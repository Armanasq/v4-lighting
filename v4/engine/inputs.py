"""What the effects react to: key presses, idle time and system playback, per platform."""
import collections
import ctypes
import ctypes.util
import logging
import math
import os
import re
import subprocess
import sys
import threading
import time
import uuid

import numpy as np

from ..core.keys import presses, x11
from .music import Listener
from .native import EngineError, Music

WINDOWS = sys.platform == "win32"
# GNOME says over the session bus how long the computer was not used, on Wayland too
MUTTER = ["gdbus", "call", "--session", "--dest", "org.gnome.Mutter.IdleMonitor", "--object-path", "/org/gnome/Mutter/IdleMonitor/Core",
          "--method", "org.gnome.Mutter.IdleMonitor.GetIdletime"]
NO_IDLE = "This desktop does not tell apps when the computer is not used, so the lights can't go off by themselves."


def _mutter_idle():
    """As idle_reader(), from GNOME, or None. Asked once a second on a thread of its own, as each question starts a program."""
    def ask():
        try:
            said = subprocess.run(MUTTER, capture_output=True, text=True, timeout=2)
        except (OSError, subprocess.SubprocessError):
            return None
        found = None if said.returncode else re.search(r"uint64 (\d+)", said.stdout)
        return int(found[1]) / 1000 if found else None
    first = ask()
    if first is None:
        return None
    idle = [first]

    def watch():
        while True:
            time.sleep(1)
            idle[0] = ask() or 0.  # if it can't say any more, the computer counts as in use
    threading.Thread(target=watch, daemon=True).start()
    return lambda: idle[0]


def idle_reader():
    """Return a function giving seconds since the last input, or None if the system can't say: then NO_IDLE tells the user."""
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
    if not name or os.environ.get("XDG_SESSION_TYPE") == "wayland":  # there X only hears of input to the programs that use it
        return _mutter_idle()
    try:
        x, display = x11()
    except RuntimeError:
        return _mutter_idle()
    query = ctypes.CDLL(name).XScreenSaverQueryInfo
    query.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Info)]
    root, info = x.XDefaultRootWindow(display), Info()

    def read():
        return info.idle / 1000 if query(display, root, ctypes.byref(info)) else 0
    return read


def before_display_ends(act):
    """Run act() when the X server goes, as when the user logs out. Xlib then ends the process at once, whatever Python still wants to do.
    Keep what this returns as long as that should hold."""
    name = None if WINDOWS else ctypes.util.find_library("X11")
    if not name:
        return None
    handler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p)(lambda _: act() or 0)
    ctypes.CDLL(name).XSetIOErrorHandler(handler)
    return handler


class Keys:
    """Collects new key presses as (LED position, which keyboard)."""
    def __init__(self):
        self.info = ""
        self.pressed = collections.deque(maxlen=32)
        self.stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            read = presses()
        except RuntimeError as error:
            self.info = str(error)
            return
        wait, found = getattr(read, "wait", None), []
        while not self.stop.wait(0 if wait else .005):
            if wait and not found:
                wait(.2)  # and look whether to stop
            found = read()
            self.pressed.extend(found)


class Analyzer:
    """Turns samples into 110 log-spaced bands from 30 Hz to 20 kHz, plus the peak frequency."""
    def __init__(self, rate):
        self.rate = rate
        self.edges = np.geomspace(30, min(20000, rate * .48), 111)
        self.centers = np.sqrt(self.edges[:-1] * self.edges[1:])
        # Music gets weaker by about 4.5 dB with each octave, so without this what lies on the right of the desk stays nearly dark.
        self.tilt = 4.5 * np.log2(np.maximum(self.centers, 200) / 200)
        self.env = np.zeros(110)
        self.last = time.monotonic()

    def analyze(self, samples, gain=0, release=.14):
        """Of these samples alone."""
        listener = Listener(self.rate, samples.shape[1])
        listener.hear(samples)
        return self.bands(listener, gain, release)

    def bands(self, listener, gain=0, release=.14):
        # Long windows resolve bass, short ones follow treble. Channel powers are
        # combined, so opposite phases do not cancel.
        peaks, (size, note) = listener.levels()
        now = time.monotonic()
        target = np.clip((20 * np.log10(peaks + 1e-10) + 68 + self.tilt + gain) / 68, 0, 1)
        self.env = np.maximum(target, self.env * math.exp(-(now - self.last) / release))
        self.last = now
        return self.env.copy(), note if size > .0004 else 0.


def _default_output():
    """The id of the device that Windows plays to now, or None. Asked of Windows itself: PortAudio only knows what was there when it started."""
    ole = ctypes.WinDLL("ole32")
    ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]

    def guid(text):
        return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)

    def call(thing, number, types, *arguments):  # of the methods in its table
        table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[number])(thing, *arguments)

    started = ole.CoInitializeEx(None, 0)  # negative if this thread has COM in another way, which works too
    enumerator, device, name = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    try:
        if ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23, guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),
                                ctypes.byref(enumerator)) < 0:
            return None
        # GetDefaultAudioEndpoint, of what plays (0) for multimedia (1) as PortAudio asks, then GetId
        if call(enumerator, 4, [ctypes.c_int, ctypes.c_int, ctypes.c_void_p], 0, 1, ctypes.byref(device)) < 0:
            return None
        if call(device, 5, [ctypes.c_void_p], ctypes.byref(name)) < 0:
            return None
        return ctypes.wstring_at(name)
    finally:
        ole.CoTaskMemFree(name)
        for thing in (device, enumerator):
            if thing:
                call(thing, 2, [])  # Release
        if started >= 0:
            ole.CoUninitialize()


_portaudio = threading.Lock()     # for starting, opening, closing and ending: it must not be asked by two threads at once, and one Sound may still close while the next one opens


class Sound:
    """Analyzes system playback. It never opens a microphone and never stores audio."""
    def __init__(self):
        self.info, self.fix, self.open = "Opening playback...", None, False  # open: whether it can be read, also while nothing plays
        self.bands, self.peak, self.music, self.heard = np.zeros(110), None, Music(), 0.
        self.gain, self.release = 0, .14
        self.chunks, self.fresh = collections.deque(maxlen=40), threading.Event()
        self.stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def moment(self):
        """The Music now: the beat goes on between two parts of the sound."""
        now, passed = Music.from_buffer_copy(self.music), min(.1, time.monotonic() - self.heard)
        now.beat = (now.beat + passed * now.tempo / 60) % 1
        now.bar = (now.bar + passed * now.tempo / 240) % 1
        return now

    def _run(self):
        while not self.stop.is_set():
            try:
                (self._windows if WINDOWS else self._linux)()
            except ImportError:
                self.info = "Install PyAudioWPatch to use this effect (see README)."
            except FileNotFoundError:
                self.info, self.fix = "Reading playback needs one more system package", "sound"
            except EngineError as error:
                self.info = str(error)
            except Exception as error:
                self.info = "Playback unavailable. Retrying..."
                logging.warning("Playback: %s", error)
            self.bands, self.peak, self.music, self.open = np.zeros(110), None, Music(), False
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
                    self.fresh.set()
        threading.Thread(target=pump, daemon=True).start()
        try:
            self._analyze(rate, channels, lambda: process.poll() is None)
        finally:
            process.kill()
            process.wait()

    def _windows(self):
        import pyaudiowpatch as pa
        playing = _default_output()  # before PortAudio looks, so that a change in between is not missed
        audio = stream = None

        def callback(data, count, info, flags):
            if data:
                self.chunks.append(data)
                self.fresh.set()
            return None, pa.paContinue
        try:
            with _portaudio:
                audio = pa.PyAudio()
                device = audio.get_default_wasapi_loopback()
                rate, channels = int(device["defaultSampleRate"]), device["maxInputChannels"]
                stream = audio.open(format=pa.paFloat32, channels=channels, rate=rate, input=True,
                                    input_device_index=device["index"], frames_per_buffer=256,
                                    stream_callback=callback)
            self._analyze(rate, channels, stream.is_active, lambda: _default_output() != playing)
        finally:
            with _portaudio:
                if stream:
                    stream.close()
                if audio:
                    audio.terminate()

    def _analyze(self, rate, channels, alive, moved=None):
        """Until the stream ends, or moved() says that the sound goes to another device now. It is asked once a second."""
        analyzer, listener = Analyzer(rate), Listener(rate, channels)
        self.info, self.fix = f"{rate / 1000:g} kHz, {channels} channels", None
        last = asked = began = time.monotonic()
        shown, pause = 0., .09  # pause: seconds without samples after which nothing plays
        while not self.stop.is_set():
            self.fresh.wait(.012)
            self.fresh.clear()
            if not alive():
                raise RuntimeError("the playback device closed")
            if moved and time.monotonic() - asked >= 1:
                asked = time.monotonic()
                if moved():
                    return  # _run() starts over, on the new one
            now = time.monotonic()
            self.open = now - began > 1  # without a sound server the stream begins and ends at once, again and again
            if self.chunks:
                part = np.frombuffer(b"".join(self.chunks.popleft() for _ in range(len(self.chunks))), dtype=np.float32).reshape(-1, channels)
                pause = .09
            elif now - last > pause:
                part, pause = np.zeros((round(min(.2, now - last) * rate), channels), np.float32), 0
            else:
                continue
            last = now
            self.music, self.heard = listener.hear(part), now
            if now - shown >= .009:  # Windows brings samples each 5 ms, faster than any light shows bands
                shown = now
                self.bands, self.peak = analyzer.bands(listener, self.gain, self.release)
