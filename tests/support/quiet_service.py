"""The lighting service as it starts for real, but with no drivers, so it touches no device. For start_windows_check.py.
With --worker it is the service, without it the keeper. V4_CRASH names a file: the worker crashes while that exists, and removes it."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from v4.core import ipc  # noqa: E402

ipc.command = lambda *arguments: [sys.executable, str(Path(__file__).resolve()), *arguments]

if "--worker" in sys.argv:
    from v4.devices import hub
    hub.BACKENDS = ()
    crash = os.environ.get("V4_CRASH")
    if crash and Path(crash).exists():
        Path(crash).unlink()
        os._exit(7)  # as a fault in native code would end it
    from v4.service import loop
    loop.former.end = lambda: None
    loop.run()
else:
    from v4.service import keeper
    keeper.main()
