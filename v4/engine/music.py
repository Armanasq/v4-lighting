"""Hears what the played sound is made of. native/music.c does the work and says how."""
import ctypes
import functools
from ctypes import POINTER, byref, c_double, c_float, c_int, c_size_t, c_void_p

import numpy as np

from . import native

SOURCES = [native.NATIVE / "music.c", native.NATIVE / "engine.h"]


@functools.lru_cache(maxsize=1)
def _library():
    path = native.build(sources=SOURCES)
    try:
        lib = ctypes.CDLL(str(path))
    except OSError as error:
        raise native.EngineError(f"The part that hears music could not be loaded: {error}") from None
    for name, result, arguments in (("create", c_void_p, [c_double, c_int]), ("destroy", None, [c_void_p]), ("loudness", c_double, [c_void_p]),
                                    ("hear", c_int, [c_void_p, POINTER(c_float), c_size_t, POINTER(native.Music)]),
                                    ("levels", None, [c_void_p, POINTER(c_double), POINTER(c_double)])):
        function = getattr(lib, "v4a_" + name)
        function.restype, function.argtypes = result, arguments
    return lib


class Listener:
    """For one stream of samples, on one thread."""
    def __init__(self, rate, channels):
        self._lib, self.channels, self._now = _library(), channels, native.Music()
        self._ear = self._lib.v4a_create(rate, channels)
        if not self._ear:
            raise ValueError(f"No sound can be heard at {rate} Hz with {channels} channels")
        self._peaks, self._note = (c_double * 110)(), (c_double * 2)()

    def __del__(self):
        if getattr(self, "_ear", None):
            self._lib.v4a_destroy(self._ear)
            self._ear = None

    def hear(self, samples):
        """The Music after the next samples: a row for each moment, a column for each channel. It changes about each 5 ms."""
        samples = np.ascontiguousarray(samples, np.float32)
        now = native.Music()
        if self._lib.v4a_hear(self._ear, samples.ctypes.data_as(POINTER(c_float)), samples.size // self.channels, byref(now)):
            self._now = now
        return self._now

    def levels(self):
        """How strong the sound is in 110 ranges from 30 Hz to 20 kHz, 1 for a sine at full scale, and (strength, frequency) of its strongest note."""
        self._lib.v4a_levels(self._ear, self._peaks, self._note)
        return np.array(self._peaks), tuple(self._note)

    @property
    def loudness(self):
        """In LKFS, over about the last half second."""
        return self._lib.v4a_loudness(self._ear)
