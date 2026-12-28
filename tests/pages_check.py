"""Opens every page of the window off screen, at its usual size and at a small one, and what the window says when the lights
don't start, when another copy runs them and when SteelSeries GG is closed. Fails on any QML error. No service is started and
no device is touched.

    python tests/pages_check.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("V4_INSTANCE", f"pages-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ["V4_DATA"] = tempfile.mkdtemp()
os.environ["QT_QPA_PLATFORM"] = "offscreen"
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")

from v4.core import ipc, settings  # noqa: E402

started = []
ipc.start_service = lambda: started.append(1)  # a service of a check would still drive the real devices

from PySide6 import QtCore  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.window import app  # noqa: E402

catalog.connected = lambda: []
problems = []
QtCore.qInstallMessageHandler(lambda kind, where, text: problems.append(text) if kind != QtCore.QtMsgType.QtDebugMsg and ".qml" in text else None)
application = app.application()
view, bridge = app.window()
live = ipc.Live()


def spin(seconds, frame=None):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if frame is not None:
            live.publish({"stamp": time.monotonic(), "asleep": False, "devices": {}, "lights": {}, "ready": True, "follows": None,
                          "status": "Connecting...", "code": bridge.code, "folder": str(settings.FOLDER), "release": ipc.RELEASE, **frame})
        bridge.tick()
        application.processEvents()
        time.sleep(.02)


view.show()
for size in ((1440, 900), (820, 520)):
    view.resize(*size)
    for place in ("gear", "desk", "profiles", "studio", "settings", "adding", "calibration", "cooling"):
        view.rootObject().setProperty("place", place)
        spin(.4, {})
        assert not problems, (place, size, problems[:3])

view.rootObject().setProperty("place", "gear")
spin(.4, {"fix": "gg", "status": "SteelSeries GG is closed, so the laptop's lights are not drawn"})
said = bridge.status
assert said["action"] == "Start SteelSeries GG" and "closed" in said["text"] and not said["good"], said
spin(.4, {"folder": "/elsewhere", "code": "other"})
said = bridge.status
assert said["action"] == "Use this one" and "/elsewhere" in said["text"], said
spin(.4, {"version": ipc.VERSION})
live.memory[:80] = (b'{"version":%d,"stamp":0}' % (ipc.VERSION + 1)).ljust(80, b"\0")
bridge.frame, bridge.waited = None, 0.
spin(2.5)
assert "updated" in bridge.status["text"], bridge.status
assert not problems, problems[:3]
view.setSource(QtCore.QUrl())
print("PASS pages")
