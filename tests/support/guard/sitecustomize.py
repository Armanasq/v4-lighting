"""run_checks.py puts this folder on PYTHONPATH, so every Python process of a check starts with it. A check brings its own made-up lights;
this is so that one that forgets to reaches no real light, maker's program, registry or other computer."""
import errno
import os
import socket
import sys

def _network():
    """Which network this process is in, on Linux: the kernel's number of it."""
    try:
        return os.readlink("/proc/self/ns/net")
    except OSError:
        return ""


OWN = os.environ.get("V4_OUTER_NET", "") not in ("", _network())  # a check started this in an empty network of its own, which has no way out
CHROMA = 54235  # Razer's service listens on this computer, so being local is not enough


def _guarded(method):
    def guard(sock, *arguments):
        address = arguments[-1]  # sendto() takes flags before it
        if sock.family in (socket.AF_INET, socket.AF_INET6) and not OWN:
            host, port = str(address[0]), address[1]
            if not (host.startswith(("127.", "::ffff:127.")) or host in ("", "0.0.0.0", "::", "::1", "localhost")) or port == CHROMA:
                raise OSError(errno.ENETUNREACH, f"A check must not reach {host}:{port}")
        return method(sock, *arguments)
    return guard


for name in ("connect", "connect_ex", "sendto"):
    setattr(socket.socket, name, _guarded(getattr(socket.socket, name)))

if sys.platform == "win32":
    import types
    import winreg

    def _no_hid(*_):
        raise OSError("A check must not open a real device")

    hid = types.ModuleType("hid")
    hid.enumerate, hid.device, hid.Device = lambda *_: [], _no_hid, _no_hid
    sys.modules["hid"] = hid
    sys.modules["bleak"] = None  # importing it fails, as where it is not installed: no real Bluetooth
    os.environ.setdefault("V4_HIDRAW", os.path.join(os.path.dirname(__file__), "no-devices"))  # with it system/windows_hid.py lists none

    def _no_write(*_, **__):
        raise PermissionError("A check must not write to the registry")

    for name in ("SetValue", "SetValueEx", "CreateKey", "CreateKeyEx", "DeleteKey", "DeleteKeyEx", "DeleteValue"):
        setattr(winreg, name, _no_write)

    def _query(key, value, _read=winreg.QueryValueEx):
        if value == "SteelSeriesGG":  # with it the app starts GG, with administrator rights
            raise OSError("A check must not start SteelSeries GG")
        return _read(key, value)

    winreg.QueryValueEx = _query
