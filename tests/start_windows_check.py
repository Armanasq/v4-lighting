"""The service from end to end in an instance of its own and with no drivers: it starts, shows frames, is started again after
a crash, and ends when asked.

    python tests/start_windows_check.py
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
folder = Path(tempfile.mkdtemp())
os.environ.update(V4_INSTANCE=f"start-{os.getpid()}", V4_DATA=str(folder), V4_CRASH=str(folder / "crash"))
(folder / "crash").touch()

from v4.core import ipc  # noqa: E402

live = ipc.Live()
process = subprocess.Popen([sys.executable, str(HERE / "support" / "quiet_service.py")])


def wait(what, seconds=90):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        frame = live.read()
        if frame and what(frame):
            return frame
        assert process.poll() is None, (process.returncode, ipc.last_error())
        time.sleep(.1)
    raise AssertionError(f"no such frame: {live.read()} {ipc.last_error()}")


try:
    first = wait(lambda frame: frame["stamp"] and time.monotonic() - frame["stamp"] < 1)
    assert not (folder / "crash").exists()
    assert first["release"] and first["folder"] == str(HERE.parent), first
    later = wait(lambda frame: frame["stamp"] > first["stamp"] + 1)
    ipc.send("quit")
    assert process.wait(30) == 0, (process.returncode, ipc.last_error())
    log = (folder / "status.log").read_text(encoding="utf-8")
    assert "crashed (exit code 7). Starting it again" in log and "Service started" in log and "Service ended" in log, log
    assert (folder / "looks.json").exists()
finally:
    if process.poll() is None:
        ipc.send("quit")
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            process.kill()

print("PASS start")
