#!/usr/bin/env python3
"""Checks effects that follow Counter-Strike 2 and Dota 2 through Valve's Game State Integration: the file that asks a game to send its values, in a
made-up folder of Steam, and the messages, from HTTP to the bytes that made-up lights get. No game, no device and nothing of the real Steam is
touched. No game was run for this check either: its messages were recorded by others.

    python3 tests/games_check.py [part ...]

What each part must show stands in its docstring, written before its first run.

The messages are parts of recorded ones, see THIRD-PARTY-NOTICES.md. Those of CS2 are from k0valik/Gegenschlag (MIT),
crates/engine/fixtures/gsi/recorded-ggsc-testtool, with its made-up ids of players; those of Dota 2 from MrBean355/dota2-gsi (Apache-2.0),
lib/src/test/resources."""
import contextlib
import copy
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import signals_check as base  # noqa: E402  first: it gives a part a home of its own before anything looks for one
from signals_check import KB, NAMES, ROOT, WHITE, Seen, ipc, loop, programs, secrets, serving  # noqa: E402
from v4.service import games  # noqa: E402
from v4.system import gamefiles  # noqa: E402

ME, OTHER = "76561198000000001", "76561198000000002"
PARTS = {}


def part(function):
    PARTS[function.__name__] = function
    return function


def gun(name, state, clip=None, full=None):
    return {"name": name, "state": state, **({} if clip is None else {"ammo_clip": clip, "ammo_clip_max": full, "ammo_reserve": 90})}


def cs2(health=59, armor=99, flashed=0, weapons=(gun("weapon_ak47", "holstered", 10, 30), gun("weapon_flashbang", "active")), steamid=ME, **more):
    """rec-08-warmup-health-armor-change.json, without what nothing here reads."""
    return {"provider": {"name": "local_player", "appid": 730, "version": 14096, "steamid": ME, "timestamp": 1755707836},
            "player": {"steamid": steamid, "activity": "playing", "state": {"health": health, "armor": armor, "helmet": True, "flashed": flashed, "smoked": 0, "burning": 0},
                       "weapons": {f"weapon_{i}": weapon for i, weapon in enumerate(weapons)}}, **more}


SPECTATING = cs2(health=90, armor=94, steamid=OTHER, round={"phase": "over", "win_team": "CT"})  # rec-01-round-over-spectating-other.json
PLANTED = cs2(health=68, armor=86, weapons=(gun("weapon_knife_t", "holstered"), gun("weapon_deagle", "active", 7, 7)),  # curated-01-bomb-planted-added-round.json,
              round={"phase": "live", "bomb": "planted"}, added={"round": {"bomb": True}})                          # which its source wrote by hand
MENU = {"provider": cs2()["provider"], "player": {"steamid": ME, "name": "local_player", "activity": "menu"}, "previously": {"map": True, "round": True}}  # rec-06
DOTA = {"provider": {"name": "Dota 2", "appid": 570, "version": 47, "timestamp": 1658428769},  # provider.json and hero_playing.json
        "hero": {"id": 111, "name": "npc_dota_hero_oracle", "level": 1, "alive": True, "respawn_seconds": 3, "health": 600, "max_health": 600, "health_percent": 100,
                 "mana": 387, "max_mana": 387, "mana_percent": 100, "stunned": True}}
WATCHING = {"provider": DOTA["provider"], "hero": {"team2": {"player0": {"alive": True, "health_percent": 96, "mana_percent": 79}}}}  # hero_spectating.json


def body(message, token=None):
    return json.dumps({**message, "auth": {"token": token or gamefiles.access()[1]}}, indent="\t").encode()


def wrapped(data, head=None):
    return (head if head is not None else f"POST / HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n\r\n".encode()) + data


def sent(port, data, seconds=5):
    """What comes back for these bytes: b"" if it hung up without a word."""
    with socket.create_connection(("127.0.0.1", port), seconds) as link:
        found = b""
        try:
            link.sendall(data)
            while more := link.recv(1000):
                found += more
        except ConnectionError:
            pass
        return found


def post(run, port, message, token=None):
    """sent() while the service runs."""
    answer = []
    thread = threading.Thread(target=lambda: answer.append(sent(port, wrapped(body(message, token)))))
    thread.start()
    while thread.is_alive():
        run(.02)
    run(.7)
    return answer[0]


def free():
    """A port of 127.0.0.1 that nothing listens on, kept in games.json as a user could."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    secrets.write(gamefiles.KEY, {"version": 1, "port": port})
    return gamefiles.access()[0]


def switched(on):
    with loop.Store().edit("Games") as data:
        data["app"]["games"] = on


def listening(port):
    with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), 1):
        return True
    return False


@part
def smoke():
    """One recorded message, from HTTP to a keyboard. Health 59 of 100, and a layer of white whose strength follows it: strength has 20 steps, so .6, and
    255 x .6 = 153 for each color of every key. Dark before the message, as nobody knows the health. The answer is HTTP 200 and nothing else. While
    games are switched off nothing listens, before and after."""
    port, keys = free(), Seen(KB)
    service, run = serving([{**WHITE, "signal": {"name": "cs2_health", "as": "strength"}}], keys)
    off = not listening(port)
    switched(True)
    run(1.)
    dark = not any(keys.frames[-1][1])
    answer = post(run, port, cs2())
    seen = {bytes(keys.frames[-1][1][3 * (led.row * KB.columns + led.column):][:3]) for led in KB.leds}
    switched(False)
    run(1.)
    closed = not listening(port) and service.readings == {}
    return (off and dark and answer == games.ANSWER and seen == {bytes([153] * 3)} and closed,
            f"off before {off}, dark {dark}, answer {answer[:15]}, then {[tuple(c) for c in seen]}, off after {closed}")


@part
def messages():
    """What each recorded message says, worked out by hand. rec-08: health 59, armor 99, no flash, a grenade in the hand, so no ammunition. With the
    AK-47 of the same message in the hand, 10 of 30: 33.3 %. Spectating: the health is another player's, so only the round, over = 3, and no bomb.
    Planted: bomb 1, live = 2, 68, 86, 7 of 7 = 100 %. In the menu nothing. Flashed 255 is 100 %. Dota: 100, 100, alive 1; while watching, and without a hero,
    nothing. Numbers that are none or out of range are left out. Another game, an app id that is no number, or none at all gives nothing."""
    def said(message):
        found = games.told(message)
        return found and {name: value if value is games.KEEP else round(value, 1) for name, value in found[1].items()}
    own = {"cs2_health": 59, "cs2_armor": 99, "cs2_flash": 0}
    held = cs2(weapons=(gun("weapon_ak47", "active", 10, 30),))
    reloading = cs2(weapons=(gun("weapon_ak47", "reloading", 0, 30),))
    absent = copy.deepcopy(cs2())
    del absent["player"]["weapons"]  # rec-03: a message may leave the weapons out
    wrong = cs2(health="59", armor=float("nan"), flashed=256, weapons=(gun("x", "active", 31, 30), gun("y", "active", True, 30), gun("z", "active", 1, 0)))
    got = [said(cs2()), said(held), said(reloading), said(SPECTATING), said(PLANTED), said(MENU), said(cs2(flashed=255))["cs2_flash"], said(absent).get("cs2_ammo") is games.KEEP,
           said(wrong), said(DOTA), said(WATCHING), said({"provider": DOTA["provider"]})]
    want = [own, {**own, "cs2_ammo": 33.3}, {**own, "cs2_ammo": 0}, {"cs2_bomb": 0, "cs2_round": 3}, {"cs2_bomb": 1, "cs2_round": 2, "cs2_health": 68, "cs2_armor": 86, "cs2_flash": 0, "cs2_ammo": 100},
            {}, 100, True, {}, {"dota_health": 100, "dota_mana": 100, "dota_alive": 1}, {}, {}]
    none = [games.told(message) for message in ({}, {"provider": {"appid": 440}}, {"provider": {"appid": "730"}}, {"provider": {"appid": [730]}}, {"provider": 730})]
    labelled = all(name in base.signals.GAMES for found in got if isinstance(found, dict) for name in found)
    return got == want and none == [None] * 5 and labelled, f"{'as worked out' if got == want else got}, {none}"


@part
def refuses():
    """Every request that is not a whole one with the right token is hung up on without a word and changes nothing: wrong, missing or odd tokens, broken
    and huge bodies, another method, no length, two, one that is too large, a chunked one, endless headers, garbage. Only 127.0.0.1 is listened on.
    After all of them the right one is answered with 200."""
    port = free()
    door = games.Games()
    door.switch(True)
    end = time.monotonic() + 5
    while time.monotonic() < end and not listening(port):
        time.sleep(.02)
    token, good = gamefiles.access()[1], json.dumps(cs2()).encode()
    head = lambda *lines: ("\r\n".join(("POST / HTTP/1.1", *lines)) + "\r\n\r\n").encode()  # noqa: E731
    right = body(cs2())
    bad = [wrapped(body(cs2(), "0" * len(token))), wrapped(body(cs2(), token[:-1])), wrapped(good), wrapped(json.dumps({**cs2(), "auth": token}).encode()),
           wrapped(json.dumps({**cs2(), "auth": {"token": 5}}).encode()), wrapped(json.dumps({**cs2(), "auth": {"token": "é" + token}}).encode()),
           wrapped(json.dumps({**cs2(), "note": token}).encode()),
           wrapped(right[:-2]), wrapped(b"[" + right + b"]"), wrapped(b"[" * 20000), wrapped(b"\xff\xfe" + right), wrapped(b""),
           f"GET / HTTP/1.1\r\nContent-Length: {len(right)}\r\n\r\n".encode() + right, wrapped(right, head()),
           wrapped(right, head(f"Content-Length: {len(right)}", f"Content-Length: {len(right)}")), wrapped(right, head(f"Content-Length: {games.LARGEST + 1}")),
           wrapped(right, head(f"Content-Length: -{len(right)}")), wrapped(right, head(f"Content-Length: {len(right)}", "Transfer-Encoding: chunked")),
           b"POST / HTTP/1.1\r\n" + b"X: " + b"x" * games.HEADER + b"\r\n\r\n", b"x" * 200000, b"\r\n\r\n"]
    answers = [sent(port, data) for data in bad]
    clean = not door.given
    last = sent(port, wrapped(right))
    taken = set(door.given)
    others = []
    with contextlib.suppress(OSError):
        others = [one[4][0] for one in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET) if not one[4][0].startswith("127.")]
    open_ = [one for one in others if not socket.socket().connect_ex((one, port))]
    thread = door.thread
    door.switch(False)
    thread.join(5)
    wrong = [i for i, answer in enumerate(answers) if answer]
    return (not wrong and clean and last == games.ANSWER and taken == {"cs2_health", "cs2_armor", "cs2_flash"} and not open_ and not listening(port),
            f"{len(bad)} wrong ones, answered: {wrong}, nothing taken {clean}, then {last[:15]} {sorted(taken)}, other addresses open {len(open_)}")


@part
def slow():
    """A sender that gives a byte every .3 s is hung up on between 2 and 4 s after it connected, and a game's message is answered meanwhile, also while ten
    such senders, more than there are places, are connected. Then twelve threads send wrong and endless messages for 6 s: a keyboard with a moving effect gets at least 85 % of the
    pictures it got in the 6 s before, with no gap .1 s longer than the longest before (speed is only judged with eight cores or more), a right message
    is answered within 3 tries, and the thread lives."""
    port, keys = free(), Seen(KB)
    service, run = serving([{"pattern": "wave", "seconds": 2}], keys)
    switched(True)
    run(1.5)
    ends = []

    def drip():
        start = time.monotonic()
        with socket.create_connection(("127.0.0.1", port), 5) as link:
            link.settimeout(.3)
            for byte in wrapped(body(cs2())):
                if time.monotonic() - start > 10:  # nobody hung up
                    break
                try:
                    link.sendall(bytes([byte]))
                    if not link.recv(1):
                        break
                except TimeoutError:
                    continue
                except OSError:
                    break
        ends.append(time.monotonic() - start)
    one = threading.Thread(target=drip)
    one.start()
    run(.5)
    meanwhile = post(run, port, cs2())
    many = [threading.Thread(target=drip) for _ in range(10)]
    [thread.start() for thread in many]
    run(.3)
    crowded = post(run, port, cs2())
    while any(thread.is_alive() for thread in (one, *many)):
        run(.1)

    def pictures(seconds):
        start = len(keys.frames)
        run(seconds)
        when = [at for at, _ in keys.frames[start:]]
        return len(when), max(b - a for a, b in zip(when, when[1:]))
    calm = pictures(6)
    attack = """
import socket, sys, threading, time
port, end = int(sys.argv[1]), time.time() + 6.5
def flood(data):
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), 1) as link:
                link.sendall(data); link.recv(100)
        except OSError: pass
big = b'{"a":[' + b'{},' * 21000 + b'{}]}'
whole = lambda body: b"POST / HTTP/1.1\\r\\nContent-Length: %d\\r\\n\\r\\n" % len(body) + body
texts = [whole(big), whole(b"[" * 60000), whole(b'{"auth":{"token":"x"}}'), b"x" * 65536, b"POST / HTTP/1.1\\r\\nContent-Length: 60000\\r\\n\\r\\n", b"P"]
threads = [threading.Thread(target=flood, args=(text,)) for text in texts * 2]
[thread.start() for thread in threads]; [thread.join() for thread in threads]
"""
    rude = subprocess.Popen([sys.executable, "-c", attack, str(port)])
    under = pictures(6)
    rude.wait(30)
    run(1.)
    after = [post(run, port, cs2()) for _ in range(3)]
    quick = (os.cpu_count() or 1) < 8 or under[0] >= .85 * calm[0] and under[1] < calm[1] + .1
    return (meanwhile == crowded == games.ANSWER and len(ends) == 11 and 2 <= max(ends) < 4 and quick and games.ANSWER in after and service.games.thread.is_alive(),
            f"answered beside one {meanwhile == games.ANSWER} and beside ten {crowded == games.ANSWER}, slow ones ended after {[round(end, 1) for end in ends]} s, "
            f"{calm[0]} pictures before and {under[0]} under attack, longest gap {calm[1]:.3f} and {under[1]:.3f} s, answered after that {after.count(games.ANSWER)} of 3")


@part
def gone():
    """What a game said is forgotten when it sends no more: with the time set to 2 s, there at once and gone after 2.5. A message without weapons keeps the
    ammunition, one with a knife in the hand drops it, and each game drops only its own. A program can't set a game's signal. Switched off all is forgotten,
    nothing listens, and switching on again works at once."""
    port, keys = free(), Seen(KB)
    service, run = serving([WHITE], keys)
    switched(True)
    run(1.)
    post(run, port, cs2(weapons=(gun("weapon_ak47", "active", 10, 30),)))
    post(run, port, DOTA)
    both = set(service.readings)
    absent = cs2(health=5)
    del absent["player"]["weapons"]
    post(run, port, absent)
    kept = service.readings.get("cs2_ammo", {}).get("value"), service.readings["cs2_health"]["value"]
    post(run, port, cs2(weapons=(gun("weapon_knife", "active"),)))
    knife = "cs2_ammo" not in service.readings
    post(run, port, MENU)
    menu = set(service.readings)
    refused = False
    try:
        programs.Programs(lambda: None).answer({"do": "signal", "name": "cs2_health", "value": 1})
    except programs.Refused:
        refused = True
    games.AWAY = 2
    post(run, port, cs2())
    there = "cs2_health" in service.readings
    run(2.5)
    later = set(service.readings)
    switched(False)
    run(1.)
    off = not listening(port) and service.readings == {}
    switched(True)
    run(1.)
    again = post(run, port, cs2()) == games.ANSWER and service.games.trouble == ""
    dota = {"dota_health", "dota_mana", "dota_alive"}
    good = (both == {"cs2_health", "cs2_armor", "cs2_flash", "cs2_ammo", *dota} and abs(kept[0] - 100 / 3) < .01 and kept[1] == 5 and knife and menu == dota
            and refused and there and later == dota and off and again)
    return good, f"{sorted(both)}, ammunition and health {kept}, knife {knife}, menu {sorted(menu)}, refused {refused}, there {there}, later {sorted(later)}, off {off}, again {again}"


def steam(root):
    """A made-up Steam at `root`: CS2 in a second library whose name has a blank, Dota 2 in the first. Returns their two cfg folders."""
    other = root.parent / "Games Library"
    base.put(root / "steamapps/libraryfolders.vdf", '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t' + json.dumps(str(root))
             + '\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t' + json.dumps(str(other)) + '\n\t\t"apps"\n\t\t{\n\t\t\t"730"\t\t"1"\n\t\t}\n\t}\n}\n')
    base.put(other / "steamapps/appmanifest_730.acf", '"AppState"\n{\n\t"appid"\t\t"730"\n\t"installdir"\t\t"Counter-Strike Global Offensive"\n}\n')
    base.put(root / "steamapps/appmanifest_570.acf", '"AppState"\n{\n\t"appid"\t\t"570"\n\t"installdir"\t\t"dota 2 beta"\n}\n')
    cs = other / "steamapps/common/Counter-Strike Global Offensive/game/csgo/cfg"
    dota = root / "steamapps/common/dota 2 beta/game/dota/cfg"
    cs.mkdir(parents=True), dota.mkdir(parents=True)
    return cs, dota


@part
def files():
    """In a made-up home, whose Steam is found through its library list: CS2 in another library, Dota 2 in the first, whose folder for the file is made. Looking
    writes nothing. The file is what was shown, with mode 0600, the token, the address 127.0.0.1 and the port. After another port it is out of date and
    written again. A file that is not this app's stays, when writing and removing, and so does a link. Removing takes ours away, uninstalling all
    that were written. A library list or manifest that would lead elsewhere finds nothing."""
    root = base.TMP / ".local/share/Steam"
    if os.name == "nt":
        gamefiles.roots = lambda: [root]
    none = [gamefiles.state(game) for game in gamefiles.GAMES]
    cs, dota = steam(root)
    first = [gamefiles.state(game) for game in gamefiles.GAMES]
    nothing = not list(base.TMP.rglob("*.cfg")) and not (dota / "gamestate_integration").exists()
    port, token = gamefiles.access()
    paths = [cs / gamefiles.NAME, dota / "gamestate_integration" / gamefiles.NAME]
    for game in gamefiles.GAMES:
        gamefiles.write(game)
    written = [path.read_text() for path in paths]
    modes = [path.stat().st_mode & 0o777 if os.name == "posix" else 0o600 for path in paths]
    states = [gamefiles.state(game)["file"] for game in gamefiles.GAMES]
    secrets.write(gamefiles.KEY, {**secrets.read(gamefiles.KEY), "port": port + 1})
    old = gamefiles.state("cs2")["file"]
    gamefiles.write("cs2")
    again = gamefiles.state("cs2")["file"], f':{port + 1}/"' in paths[0].read_text()

    def kept(make):
        paths[0].unlink(missing_ok=True)
        make()
        before = paths[0].read_text()
        try:
            gamefiles.write("cs2")
            refused = False
        except ValueError:
            refused = True
        gamefiles.remove("cs2")
        return refused and paths[0].read_text() == before and gamefiles.state("cs2")["file"] == "foreign"
    foreign = kept(lambda: paths[0].write_text('"Another program"\n{\n}\n'))
    target = base.TMP / "elsewhere"
    target.write_text(gamefiles.OURS)
    link = os.name != "posix" or kept(lambda: paths[0].symlink_to(target)) and paths[0].is_symlink()
    paths[0].unlink(missing_ok=True)
    gamefiles.write("cs2")
    gamefiles.remove("cs2")
    removed = not paths[0].exists() and paths[1].exists()
    gamefiles.write("cs2")
    (cs / "gamestate_integration_other.cfg").write_text('"Another program"')
    gamefiles.remove_all()
    uninstalled = not any(path.exists() for path in paths) and (cs / "gamestate_integration_other.cfg").exists()
    manifest = root / "steamapps/appmanifest_570.acf"
    outside = []
    for name in ("..", "../../..", "a/b", "a\\\\b", "", "C:x"):
        manifest.write_text(f'"AppState"\n{{\n\t"installdir"\t\t"{name}"\n}}\n')
        outside.append(gamefiles.folder("dota"))
    (root / "steamapps/libraryfolders.vdf").write_bytes(b"\xff\0" * 5000)
    outside.append(gamefiles.folder("cs2"))
    try:
        gamefiles.write("cs2")
        missing = False
    except ValueError:
        missing = True
    leftovers = list(base.TMP.rglob("*.tmp"))
    good = ([(one["path"], one["file"]) for one in none] == [("", "none")] * 2 and [one["path"] for one in first] == list(map(str, paths)) and nothing
            and written == [one["text"] for one in first] and all(one.startswith(gamefiles.OURS) and f'"{token}"' in one and f"127.0.0.1:{port}/" in one for one in written)
            and modes == [0o600] * 2 and states == ["written"] * 2 and old == "old" and again == ("written", True) and foreign and link and removed and uninstalled
            and outside == [None] * 7 and missing and not leftovers and first[0]["below"] == f"game/csgo/cfg/{gamefiles.NAME}")
    return good, (f"not there {[one['path'] for one in none]}, found {[bool(one['path']) for one in first]}, looking wrote nothing {nothing}, modes {modes}, {states}, "
                  f"{old} then {again}, foreign kept {foreign}, link kept {link}, removed {removed}, uninstall {uninstalled}, led elsewhere {outside}, {missing}, left {leftovers}")


@part
def window():
    """Clicked in the window, on a screen of its own, with a made-up home: Settings, Apps, the switch for games. Until then no folder of Steam is looked at.
    Then both games are there with the full path and, opened, the text; no file yet. "Write the file" writes it, and the service takes a message with
    its token: health 59 is then in the service's picture for the window. "Remove the file" takes it away. Without a game the text and where to save it
    show. The clicks are in support/games_window.py, which runs on a bus of its own as the sections of window_check.py do."""
    steam(Path(os.environ["HOME"]) / ".local/share/Steam")
    for name in ("V4_CHECK", "V4_DATA", "V4_INSTANCE"):  # the section has its own folders and its own bus
        os.environ.pop(name, None)
    import smoke_test
    with smoke_test.sections(str(Path(__file__).resolve().parent / "support/games_window.py"), ["games_window"], 1) as running:
        for _, process in running:
            said = process.communicate(timeout=150)[0]
    return process.returncode == 0, said.strip().replace("\n", " | ")[-900:]


@part
def broken():
    """These checks can fail: with every token taken, a slow sender waited for, and a file of another program taken for ours, the parts for them must fail."""
    wrong = {"refuses": "any token", "slow": "patient", "files": "greedy"}
    failed = []
    for name, how in wrong.items():
        folder = Path(tempfile.mkdtemp(dir=base.TMP, prefix="b"))
        (folder / "rt").mkdir(mode=0o700)
        done = subprocess.run([sys.executable, __file__, "--part", name], env={**os.environ, "V4_CHECK": str(folder), "V4_BROKEN": how}, capture_output=True, text=True, timeout=100)
        failed += [name] if done.stdout.startswith("FAIL") else []
    return failed == list(wrong), f"broken on purpose: {', '.join(wrong)}; noticed: {', '.join(failed)}"


def spoil(how):
    """One fault, for broken()."""
    if how == "any token":
        games.randomness.compare_digest = lambda *_: True
    elif how == "patient":
        games.PATIENCE = 60
    elif how == "greedy":
        gamefiles._ours = lambda found: found is not None


if __name__ == "__main__":
    if sys.argv[1:2] != ["--part"]:
        base.main({name: run for name, run in PARTS.items() if name != "window" or os.name == "posix"}, __file__, "Games check")  # no private screen on Windows
    spoil(os.environ.get("V4_BROKEN"))
    ok, detail = PARTS[sys.argv[2]]()
    print(f"{'PASS' if ok else 'FAIL'}  {detail}", flush=True)
    os._exit(0)
