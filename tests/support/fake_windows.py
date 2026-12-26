"""The drivers on native/hid_light.h as Windows runs them, over a made-up device: all of them and native/hid_windows.c, with
fake_hid_windows.c in place of the calls to Windows. Nothing of it can reach a real device."""
import ctypes
import importlib.util
import sys
from pathlib import Path

from v4.system import windows_hid

SHIM = Path(__file__).with_name("fake_hid_windows.c")


def compiler():
    """What compiles here, zig first as the shipped library is built with it, or None."""
    if importlib.util.find_spec("ziglang"):
        return [sys.executable, "-m", "ziglang", "cc"]
    try:
        return windows_hid._compiler()
    except OSError:
        return None


def build(folder):
    """Compile it in `folder`."""
    path = Path(folder) / "fake-drivers.dll"
    windows_hid.compile(compiler(), path, shim=[f'-DHW_FAKE="{SHIM.as_posix()}"'])
    return path


def use(path):
    """Make this process drive the made-up devices, in the folder that V4_HIDRAW names."""
    made = ctypes.CDLL(str(path))
    made.hw_serial.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    windows_hid.library = lambda: made
    return made
