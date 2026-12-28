"""The section of games_check.py that clicks in the window: see window() there. It runs in a process of its own on a private bus, and imports
nothing of the app before smoke_test has given it its folders."""
import json
import os
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import smoke_test  # noqa: E402

NAME = "gamestate_integration_v4lighting.cfg"


def games_window():
    import window_check as windows
    from window_check import check
    windows.display()
    w = windows.Window()
    from v4.core import secrets as kept
    from v4.system import gamefiles
    with socket.socket() as probe:  # a free port, as a user could put it in games.json
        probe.bind(("127.0.0.1", 0))
        kept.write(gamefiles.KEY, {"version": 1, "port": probe.getsockname()[1]})
    looked, real = [], gamefiles.roots
    gamefiles.roots = lambda: looked.append(1) or real()
    games = Path(os.environ["HOME"]) / ".local/share/Games Library"
    said = lambda start: [text for text, *_ in w.controls() if text.startswith(start)]  # noqa: E731

    def press(name, **how):
        w.reach(name, **how)
        w.key("Space")
        w.spin(.8)

    w.click("Settings", seconds=.6)
    w.click("Apps")
    untouched = not looked
    press("Effects can follow Counter-Strike 2 and Dota 2")
    paths = said("The file would be: ")
    check("switch", untouched and len(paths) == 2 and paths[0].endswith(NAME) and str(games) in paths[0], f"looked before {not untouched}, {paths}")
    press("Show the text")
    check("text", bool(said('"V4 Lighting"')), str(said('"V4 Lighting"'))[:80])
    w.shot("games")
    press("Write the file", back=True)  # that of CS2 is before its "Show the text"
    target = Path(paths[0].removeprefix("The file would be: "))
    check("write", target.is_file() and len(said("The file is there: ")) == 1 and len(said("The file would be: ")) == 1, f"{target.is_file()}, {said('The file')}")
    port, token = gamefiles.access()
    message = json.dumps({"provider": {"appid": 730, "steamid": "1"}, "player": {"steamid": "1", "state": {"health": 59}}, "auth": {"token": token}}).encode()
    answer = []

    def send():
        try:
            with socket.create_connection(("127.0.0.1", port), 5) as link:
                link.sendall(b"POST / HTTP/1.1\r\nContent-Length: %d\r\n\r\n%s" % (len(message), message))
                answer.append(link.recv(1000)[:15])
        except OSError as error:
            answer.append(error)
    health = lambda: (w.bridge.frame or {}).get("signals", {}).get("cs2_health", {}).get("value")  # noqa: E731
    end = time.monotonic() + 20
    while time.monotonic() < end and health() != 59:
        thread = threading.Thread(target=send)
        thread.start()
        w.spin(5, lambda: not thread.is_alive())
        w.spin(2, lambda: health() == 59)
    check("message", answer[-1:] == [b"HTTP/1.1 200 OK"] and health() == 59, f"{answer[-1:]}, {health()}, {(w.bridge.frame or {}).get('status')}")
    press("Remove the file")
    check("remove", not target.exists() and len(said("The file would be: ")) == 2, f"{target.exists()}")
    shutil.rmtree(games / "steamapps")
    press("Look again")
    missing = said("Not found. ")
    check("not found", len(missing) == 1 and "game/csgo/cfg/" in missing[0] and bool(said('"V4 Lighting"')), f"{missing}")
    check("messages of Qt", not w.problems, w.problems[:3])


smoke_test.games_window = games_window
if not os.environ.get("V4_PRIVATE_BUS"):
    sys.exit("games_check.py runs this")
try:
    smoke_test.section(sys.argv[1])
except SystemExit as end:
    print(end.code if isinstance(end.code, str) else "", end="", flush=True)
    os._exit(1 if end.code else 0)  # now, as in window_check.py: Qt would call the display that is gone already an error
