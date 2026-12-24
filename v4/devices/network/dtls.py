"""DTLS 1.2 with a pre-shared key, which Python's ssl module lacks and Hue's entertainment stream needs.

It uses the OpenSSL library that Python itself has loaded, so there is nothing to install. OpenSSL sees only
memory; the packets go through an ordinary Python socket, in the way pyOpenSSL's documentation describes.
"""
import ctypes
import ctypes.util
import sys
import time
from pathlib import Path

CIPHER = b"PSK-AES128-GCM-SHA256"  # the only one a Hue bridge accepts
_ASK_KEY = ctypes.CFUNCTYPE(ctypes.c_uint, ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_char),
                            ctypes.c_uint, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_uint)
_P, _I, _B = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
_CALLS = {
    "DTLS_client_method": (_P,), "SSL_CTX_new": (_P, _P), "SSL_CTX_free": (None, _P), "SSL_new": (_P, _P),
    "SSL_free": (None, _P), "SSL_CTX_set_cipher_list": (_I, _P, _B), "SSL_set_bio": (None, _P, _P, _P),
    "SSL_CTX_set_psk_client_callback": (None, _P, _ASK_KEY), "SSL_connect": (_I, _P), "SSL_get_error": (_I, _P, _I),
    "SSL_write": (_I, _P, _B, _I), "SSL_shutdown": (_I, _P), "SSL_ctrl": (ctypes.c_long, _P, _I, ctypes.c_long, _P),
    "SSL_set_options": (ctypes.c_uint64, _P, ctypes.c_uint64), "BIO_new": (_P, _P), "BIO_s_mem": (_P,),
    "BIO_read": (_I, _P, _P, _I), "BIO_write": (_I, _P, _B, _I), "ERR_clear_error": (None,),
}
_WANT_READ, _NO_QUERY_MTU, _SET_MTU, _HANDLE_TIMEOUT = 2, 0x1000, 17, 74
_library = None


def library():
    """OpenSSL as Python uses it, or OSError."""
    global _library
    if _library is None:
        import _ssl
        module = Path(_ssl.__file__)
        names = [str(p) for kind in ("libssl", "libcrypto") for p in module.parent.glob(kind + "*.dll")
                 ] if sys.platform == "win32" else [str(module)]  # Linux finds what the module itself has loaded
        files = [ctypes.CDLL(name) for name in names]
        for name, (result, *arguments) in _CALLS.items():
            function = next((getattr(f, name) for f in files if hasattr(f, name)), None)
            if function is None:
                raise OSError(f"OpenSSL has no {name}")
            function.restype, function.argtypes = result, arguments
            _CALLS[name] = function
        _library = type("OpenSSL", (), {name: staticmethod(function) for name, function in _CALLS.items()})
    return _library


class Channel:
    """One encrypted connection over a connected UDP socket."""
    def __init__(self, sock, identity, key, timeout=3.):
        self.ssl = self.context = None
        lib = self.lib = library()
        self.sock = sock

        @_ASK_KEY
        def ask_key(_, __, name, most_name, value, most_value):
            if len(identity) >= most_name or len(key) > most_value:
                return 0
            ctypes.memmove(name, identity + b"\0", len(identity) + 1)
            ctypes.memmove(value, key, len(key))
            return len(key)
        self.ask_key = ask_key  # OpenSSL calls it later, so it must stay alive
        try:
            self.context = lib.SSL_CTX_new(lib.DTLS_client_method())
            if not self.context or not lib.SSL_CTX_set_cipher_list(self.context, CIPHER):
                raise OSError("OpenSSL does not offer the cipher that Hue needs")
            lib.SSL_CTX_set_psk_client_callback(self.context, ask_key)
            self.ssl = lib.SSL_new(self.context)
            lib.SSL_set_options(self.ssl, _NO_QUERY_MTU)
            lib.SSL_ctrl(self.ssl, _SET_MTU, 1200, None)
            self.inward, self.outward = lib.BIO_new(lib.BIO_s_mem()), lib.BIO_new(lib.BIO_s_mem())
            lib.SSL_set_bio(self.ssl, self.inward, self.outward)  # which owns both from now on
            self._shake_hands(time.monotonic() + timeout)
        except BaseException:
            self.close()
            raise

    def _shake_hands(self, end):
        self.sock.settimeout(.25)
        buffer = None
        while True:
            self.lib.ERR_clear_error()
            result = self.lib.SSL_connect(self.ssl)
            error = self.lib.SSL_get_error(self.ssl, result)
            self._flush()
            if result == 1:
                self.sock.settimeout(.2)
                return
            if error != _WANT_READ:
                raise OSError("The encrypted connection was refused")
            if time.monotonic() > end:
                raise TimeoutError("The encrypted connection got no answer")
            try:
                buffer = self.sock.recv(4096)
                self.lib.BIO_write(self.inward, buffer, len(buffer))
            except TimeoutError:
                self.lib.SSL_ctrl(self.ssl, _HANDLE_TIMEOUT, 0, None)  # sends again when it is due
                self._flush()

    def _flush(self):
        buffer = ctypes.create_string_buffer(4096)
        while (count := self.lib.BIO_read(self.outward, buffer, len(buffer))) > 0:
            self.sock.send(buffer.raw[:count])

    def send(self, data):
        self.lib.ERR_clear_error()
        if self.lib.SSL_write(self.ssl, data, len(data)) != len(data):
            raise OSError("The encrypted connection has ended")
        self._flush()

    def close(self):
        if self.ssl:
            self.lib.SSL_shutdown(self.ssl)
            try:
                self._flush()
            except (OSError, AttributeError):
                pass
            self.lib.SSL_free(self.ssl)
            self.ssl = None
        if self.context:
            self.lib.SSL_CTX_free(self.context)
            self.context = None
