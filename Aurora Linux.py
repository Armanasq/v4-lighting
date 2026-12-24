#!/usr/bin/env python3
"""Play Aurora lighting on a BlackWidow V4 and an optional Goliathus Chroma."""

import argparse
import ast
import json
import os
from pathlib import Path
import random
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

PALETTES = {
    "aurora": (0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF),
    "sync": (0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF),
    "ember": (0x350300, 0xA61B00, 0xFF7505, 0xA61B00),
    "ice": (0x006CB3,),
    "chassis": (0x0300C9, 0xFF00FF, 0x0300C9, 0x00FFFF, 0x00C43E),
}
PERIODS = {"aurora": 7.5, "sync": 11.0, "ember": 4.1, "ice": 6.0, "chassis": 10.0}
SHORTCUTS = (
    ("sync", "Synced Rainbow", "F9"),
    ("aurora", "Per-Key Aurora", "F10"),
    ("ember", "Ember", "F11"),
    ("ice", "Ice Blue", "F12"),
)
CYCLE_ORDER = tuple(profile for profile, _, _ in SHORTCUTS)
MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM_KEYS = MEDIA_KEYS + ".custom-keybinding"
KEY_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"


def gsettings(action, schema, key, *value):
    return subprocess.check_output(
        ["gsettings", action, schema, key, *value], text=True, stderr=subprocess.PIPE
    ).strip()


def normalize_binding(binding):
    # GNOME may spell the same Ctrl modifier as Primary.
    parts = binding.casefold().replace("<primary>", "<ctrl>")
    return sorted(re.findall(r"<[^>]+>", parts)), parts.rsplit(">", 1)[-1]


def install_gnome_shortcuts():
    entries = [
        (f"{KEY_PATH}aurora-{profile}/", ["--profile", profile], label, f"<Ctrl><Alt><Shift>{i}")
        for i, (profile, label, _) in enumerate(SHORTCUTS, 1)
    ]
    entries.append((f"{KEY_PATH}aurora-cycle/", ["--cycle"], "Next lighting style", "<Ctrl>Menu"))
    entries.append((f"{KEY_PATH}aurora-stop/", ["--stop"], "Release lighting", "<Ctrl><Alt><Shift>0"))
    own_paths = {path for path, *_ in entries}
    existing = ast.literal_eval(gsettings("get", MEDIA_KEYS, "custom-keybindings").removeprefix("@as "))
    for path in existing:
        if path in own_paths:
            continue
        schema = f"{CUSTOM_KEYS}:{path}"
        binding = ast.literal_eval(gsettings("get", schema, "binding"))
        for _, _, _, shortcut in entries:
            if normalize_binding(binding) == normalize_binding(shortcut):
                name = ast.literal_eval(gsettings("get", schema, "name"))
                sys.exit(f"Shortcut {shortcut} is already assigned to {name}. GNOME settings were left intact.")

    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    installed_script = data_home / "aurora-lighting" / "aurora.py"
    installed_script.parent.mkdir(parents=True, exist_ok=True)
    if Path(__file__).resolve() != installed_script.resolve():
        shutil.copyfile(__file__, installed_script)
        profile_file = Path(__file__).with_name("profiles.json")
        if profile_file.exists():
            shutil.copyfile(profile_file, installed_script.with_name("profiles.json"))
    for path, arguments, label, shortcut in entries:
        schema = f"{CUSTOM_KEYS}:{path}"
        command = shlex.join([sys.executable, str(installed_script), *arguments])
        for key, value in (("name", f"Aurora RGB: {label}"), ("command", command), ("binding", shortcut)):
            gsettings("set", schema, key, repr(value))
    combined = existing + [path for path, *_ in entries if path not in existing]
    gsettings("set", MEDIA_KEYS, "custom-keybindings", repr(combined))
    startup = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart"
    startup.mkdir(parents=True, exist_ok=True)
    command = ' '.join('"' + str(part).replace('%','%%').replace('"',r'\"') + '"' for part in (sys.executable, installed_script))
    (startup / "v4-lighting.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName=V4 Lighting\nExec={command} --resume\n")
    print("Registered Ctrl+Alt+Shift+1 to 4, Ctrl+Menu and Ctrl+Alt+Shift+0 in GNOME.")


def write_profile(path, profile):
    # Publish a complete profile at once, even if key presses arrive rapidly.
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as file:
        file.write(profile)
        name = file.name
    Path(name).replace(path)


def sample(palette, phase):
    position = (phase % 1) * len(palette)
    index = int(position)
    fraction = position - index
    first = palette[index]
    second = palette[(index + 1) % len(palette)]
    return tuple(
        round(((first >> shift) & 255) * (1 - fraction) + ((second >> shift) & 255) * fraction)
        for shift in (16, 8, 0)
    )


class ColorOrder:
    """Choose targets independently of the clock and the way colors blend."""
    def __init__(self):
        self.rng = random.Random()
        self.states = {}
        self.fixed = {}
        self.previous = {}

    def next_index(self, colors, i, shuffle):
        if not shuffle or (shuffle < 1 and self.rng.random() >= shuffle):
            return (i+1) % len(colors)
        alternatives = list(dict.fromkeys(c for c in colors if c != colors[i]))
        return colors.index(self.rng.choice(alternatives)) if alternatives else i

    def step(self, key, colors, phase, shuffle, blend='linear'):
        t = phase * len(colors) if blend == 'linear' else phase
        n = int(t)
        last = self.states.get(key)
        if last is None or last[0] != tuple(colors) or n < last[1]:
            a = self.rng.randrange(len(colors)) if shuffle else n % len(colors)
            b = self.next_index(colors, a, shuffle)
        else:
            _, old, a, b = last
            if n > old:
                a = b
                b = self.next_index(colors, a, shuffle)
        self.states[key] = (tuple(colors), n, a, b)
        u = t-n
        if blend == 'hold':
            return sample([colors[a]], 0)
        if blend == 'fade':
            u = min(1, u*3)
            u = u*u*(3-2*u)
        return sample([colors[a], colors[b]], u/2)

    def pixel(self, key, colors, phase, offset, config, independent):
        if config.get('constant',False):
            seed = config.get('constant_seed',0)
            source = key if config.get('per_key',True) else (0,0)
            signature = (seed,source,tuple(colors))
            last = self.fixed.get(key)
            if last is None or last[0] != signature:
                unique = list(dict.fromkeys(colors))
                rng = random.Random(f'constant:{source}')
                rng.shuffle(unique)
                target = unique[seed % len(unique)]
                rgb = sample([target],0)
                last = (signature,target,self.previous.get(key,rgb),phase)
                self.fixed[key] = last
            _,target,origin,start = last
            t = min(1,max(0,phase-start)) if phase>=start else 1
            u = t*t*(3-2*t)
            result = tuple(round(a+(b-a)*u) for a,b in zip(origin,sample([target],0)))
        else:
            self.fixed.pop(key,None)
            result = self.moving(key,colors,phase,offset,config,independent)
        self.previous[key] = result
        return result

    def moving(self, key, colors, phase, offset, config, independent):
        shuffle = config.get('randomness',100)/100 if config.get('random_next',True) else 0
        if config.get('hold',False):
            source = key if config.get('per_key',True) else 'all'
            return self.step(('steps',source),colors,phase,shuffle,'fade' if config.get('fade') else 'hold')
        if config.get('independent',True):
            return independent.color(key,colors,phase,shuffle)
        if not shuffle:
            return sample(colors,phase+offset)
        return self.step(('cycle',key),colors,phase+offset,shuffle)


class IndependentKeys:
    """One random sequence and transition clock per LED, in units of average fade time."""
    def __init__(self):
        self.keys = {}
        self.order = ColorOrder()

    def color(self, key, palette, t, shuffle=True):
        if getattr(self,'last_palette',None)!=tuple(palette):
            self.keys.clear()
            self.last_palette=tuple(palette)
        if key not in self.keys:
            rng = random.Random(47477 + key[0]*1009 + key[1])
            duration = rng.uniform(.65, 1.35)
            begin = t - duration*rng.random()
            first = rng.randrange(len(palette))
            second = self.order.next_index(palette, first, shuffle)
            self.keys[key] = (rng, begin, duration, first, second)
        rng, begin, duration, first, second = self.keys[key]
        if t < begin or t - begin > 5:
            begin = t
        while t >= begin + duration:
            begin += duration
            duration = rng.uniform(.65, 1.35)
            first = second
            second = self.order.next_index(palette, first, shuffle)
        self.keys[key] = (rng, begin, duration, first, second)
        u = (t-begin)/duration
        u = u*u*(3-2*u)
        a,b = palette[first],palette[second]
        return tuple(round(((a>>s)&255)*(1-u)+((b>>s)&255)*u) for s in (16,8,0))


def key_offsets(rows, cols):
    rng = random.Random(47477)
    offsets = {}
    for row in range(rows):
        for col in range(cols):
            options = [rng.random() for _ in range(12)]
            neighbors = [offsets[key] for key in ((row - 1, col), (row, col - 1)) if key in offsets]

            def separation(phase):
                return min((abs((phase - other + 0.5) % 1 - 0.5) for other in neighbors), default=0)

            offsets[row, col] = max(options, key=separation)
    return offsets


def aurora_settings():
    path = Path(__file__).with_name("profiles.json")
    if not path.exists():
        return {}
    settings = json.loads(path.read_text(encoding="utf-8-sig"))["aurora"]
    PALETTES["aurora"] = tuple(settings["colors"])
    PERIODS["aurora"] = settings["seconds"]
    return settings


def play(selection, initial_profile, keyboard_only):
    try:
        from dbus.exceptions import DBusException
        from openrazer.client import DeviceManager
    except ImportError:
        sys.exit("Install OpenRazer and its Python bindings using your Linux package manager.")

    restore_sync = False
    try:
        manager = DeviceManager()
        devices = manager.devices
        keyboard = next(
            (d for d in devices if d.name.lower().strip().endswith("blackwidow v4")),
            None,
        )
        if keyboard is None or keyboard.fx.advanced is None:
            sys.exit("OpenRazer did not report a BlackWidow V4 with per-key lighting support.")
        matrix = keyboard.fx.advanced
        offsets = key_offsets(matrix.rows, matrix.cols)
        independent = IndependentKeys()
        order = ColorOrder()
        aurora = aurora_settings()
        pad_settings = aurora.get("pad", {})
        pad = next((d for d in devices if "goliathus" in d.name.lower()), None)
        pad_matrix = pad.fx.advanced if pad and not keyboard_only else None
        if pad_matrix is not None and (pad_matrix.rows, pad_matrix.cols) != (1, 1):
            pad_matrix = None
        if pad_matrix is None and not keyboard_only:
            print("No single-zone Goliathus reported. Playing the keyboard only.", file=sys.stderr)

        if manager.sync_effects:
            manager.sync_effects = False
            restore_sync = True
        profile = initial_profile
        start = next_check = time.monotonic()
        dirty = True
        while True:
            frame_start = time.monotonic()
            if frame_start >= next_check:
                requested = selection.read_text(encoding="utf-8").strip()
                if requested == "off":
                    # Hand off once so stopping Ice Blue doesn't freeze the last frame.
                    keyboard.fx.spectrum()
                    if pad_matrix is not None:
                        pad.fx.spectrum()
                    return
                if requested in PALETTES and requested != profile:
                    profile = requested
                    start = frame_start
                    dirty = True
                next_check = frame_start + 0.12
            palette = PALETTES[profile]
            if dirty or len(palette) > 1 or profile=='aurora':
                phase = (frame_start - start) / PERIODS[profile]
                use_key_offsets = profile in ("aurora", "chassis")
                followed = tuple(pad_settings.get("key", (3, 7)))
                follow_rgb = sample(palette, phase)
                for key, offset in offsets.items():
                    if profile == 'aurora':
                        pixel = order.pixel(key,palette,phase,offset,aurora,independent)
                    else:
                        pixel = sample(palette,phase+(offset if use_key_offsets else 0))
                    matrix.matrix[key] = pixel
                    if key == followed:
                        follow_rgb = pixel
                matrix.draw()
                if pad_matrix is not None:
                    mode = pad_settings.get("mode","shared") if profile == "aurora" else "shared"
                    if mode == "shared" and profile=="aurora" and (aurora.get("constant") or aurora.get("hold") or aurora.get("random_next",True)):
                        rgb = follow_rgb
                    elif mode == "key":
                        rgb = follow_rgb
                    elif mode == "solid":
                        rgb = sample([pad_settings["solid"]], 0)
                    elif mode == "cycle":
                        t = (frame_start-start)/pad_settings["seconds"]
                        colors = pad_settings["colors"]
                        rgb = order.step("pad",colors,t,True) if pad_settings.get("shuffle") else sample(colors,t)
                    else:
                        rgb = sample(palette, phase)
                    pad_matrix.matrix[0, 0] = rgb
                    pad_matrix.draw()
                dirty = False
            time.sleep(max(0, 1 / 30 - (time.monotonic() - frame_start)))
    except KeyboardInterrupt:
        return
    except DBusException as error:
        sys.exit(f"OpenRazer could not update the lighting: {error}")
    finally:
        if restore_sync:
            manager.sync_effects = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection_args = parser.add_mutually_exclusive_group()
    selection_args.add_argument("--profile", choices=PALETTES, default="sync")
    selection_args.add_argument("--stop", action="store_true")
    selection_args.add_argument("--resume", action="store_true")
    selection_args.add_argument("--cycle", action="store_true", help="Select the next of the four RGB styles")
    parser.add_argument("--keyboard-only", action="store_true")
    parser.add_argument("--install-gnome-shortcuts", action="store_true")
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        sys.exit("Run this version from your Linux desktop session.")
    if args.install_gnome_shortcuts:
        try:
            install_gnome_shortcuts()
        except subprocess.CalledProcessError as error:
            sys.exit(f"GNOME could not save the shortcuts: {error.stderr.strip()}")
        except FileNotFoundError as error:
            sys.exit(f"GNOME shortcut setup failed: {error}")
        args.resume = True

    import fcntl

    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime_dir:
        sys.exit("Run the player from your Linux desktop session with XDG_RUNTIME_DIR set.")
    directory = Path(runtime_dir) / "aurora-lighting"
    directory.mkdir(mode=0o700, exist_ok=True)
    settings = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "v4-lighting"
    settings.mkdir(parents=True, exist_ok=True)
    selection = settings / "profile"
    with (directory / "selection.lock").open("a") as selection_lock:
        fcntl.flock(selection_lock, fcntl.LOCK_EX)
        profile = args.profile
        current = selection.read_text(encoding="utf-8").strip() if selection.exists() else ""
        if args.stop:
            profile = "off"
        elif args.resume and current in (*PALETTES, "off"):
            profile = current
        elif args.cycle:
            position = CYCLE_ORDER.index(current) if current in CYCLE_ORDER else -1
            profile = CYCLE_ORDER[(position + 1) % len(CYCLE_ORDER)]
        write_profile(selection, profile)
    if profile == "off":
        return
    with (directory / "player.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        if args.resume:
            for attempt in range(10):
                try:
                    return play(selection, profile, args.keyboard_only)
                except SystemExit as exc:
                    if attempt == 9 or "Install OpenRazer" in str(exc):
                        raise
                    time.sleep(2)
                    profile = selection.read_text().strip()
                    if profile == "off":
                        return
        else:
            play(selection, profile, args.keyboard_only)


if __name__ == "__main__":
    main()
