#!/usr/bin/env python3
"""Keeps the parts of V4 Lighting apart: fails if a module uses one it must not know about.

ALLOWED says which parts each part may import. Everything may use itself and the standard library.
Every driver hands "keeps" of its families on, so that devices/base.py lets a light that may store each color have few of them.
Nobody but devices/base.py calls Light.draw(), as give() dims what a supply can't feed. And each driver says what feeds its lights.
All text in the window goes through Txt.qml, which shows it plain: names come from devices and files, and Qt fetches <img src=...>.
"""
import ast
import json
import re
import sys
from pathlib import Path

import run_checks

ROOT = Path(__file__).resolve().parent.parent
ALLOWED = {
    "core": set(),
    "system": {"core"},
    "engine": {"core"},
    "devices": {"core", "system"},
    "service": {"core", "engine", "devices", "system"},
    "window": {"core", "engine", "devices", "system"},
    "tools": {"core", "engine", "devices", "system"},
}
# What a window may use of a part: it may look for devices, but only the service may drive them, and it may draw
# small previews, but only the service plays looks and listens to keys and sound.
WINDOWS = {"devices": {"catalog", "detect", "power"}, "engine": {"native", "room_light", "samples", "silence"}}

OWN = {"backends.msi_mouse"}  # counts its changes itself, in a program that nobody else can start


def imports(path):
    """(part, module) for every import from inside the app."""
    package = path.relative_to(ROOT).parent.parts
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = [alias.name.split(".") for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = list(package[:len(package) - node.level + 1]) if node.level else []
            base += node.module.split(".") if node.module else []
            names = [base + [alias.name] for alias in node.names]
        else:
            continue
        for name in names:
            if name[0] == "v4" and len(name) > 1 and not name[1].startswith("__"):  # the version is a value, not a part
                yield name[1], name[2] if len(name) > 2 else ""


wrong = []
modules = sorted((ROOT / "v4").rglob("*.py"))
for path in modules:
    parts = path.relative_to(ROOT / "v4").parts
    if len(parts) == 1:
        if parts[0] != "__init__.py":
            wrong.append(f"{path.relative_to(ROOT)}: belongs in one of {', '.join(ALLOWED)}")
        continue
    for part, module in imports(path):
        if part != parts[0] and part not in ALLOWED[parts[0]]:
            wrong.append(f"{path.relative_to(ROOT)}: {parts[0]} must not use {part}")
        if parts[0] == "window" and module not in WINDOWS.get(part, {module}):
            wrong.append(f"{path.relative_to(ROOT)}: {parts[0]} must not use {part}.{module}")
window = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "v4/window").glob("*.py"))
fixed = "|".join(re.findall(r'(\w+) = Property\("QVariantList", .*constant=True\)', window) + re.findall(r'@Property\("QVariantList", constant=True\)\s+def (\w+)', window))
# Qt asks the app for all of a list again for each entry that is taken out of it, unless the page holds the list: in a const of a statement before,
# or in a property, and one that is declared constant only in a property. The list of 150 profiles took a second to open.
AGAIN = re.compile(r"^.*(?:\b[A-Z]\.\w+\.(?:filter|map|flatMap|slice|concat)\(|(?:\bof |\.\.\.)[A-Z]\.\w+\b(?!\()|\b(\w+) = [A-Z]\.\w+, [^;\n]*\b\1\.(?:filter|map|flatMap|slice|concat)\("
                   r"|(?:const |let |, )\w+ = [A-Z]\.(?:" + fixed + r")\b).*$", re.M)
for path in sorted((ROOT / "v4/window/qml").rglob("*.qml")):
    text = path.read_text(encoding="utf-8")
    if path.name == "Txt.qml" and "textFormat: Text.PlainText" not in text or path.name != "Txt.qml" and re.search(r"textFormat|\b(Text|Label|TextEdit|TextArea)\s*\{", text):
        wrong.append(f"{path.relative_to(ROOT)}: only Txt.qml shows text, and as Text.PlainText")
    for word in re.findall(r'"([a-z0-9-]+)"', " ".join(re.findall(r"\b(?:sign|icon): ([^;\n]*)", text))):  # one that is missing was an error only where the button was seen
        if "-" in word and not (ROOT / f"v4/window/icons/{word}.svg").exists():
            wrong.append(f"{path.relative_to(ROOT)}: there is no icon {word}")
    wrong += [f"{path.relative_to(ROOT)}: hold the list first, see AGAIN, in {line[0].strip()[:120]}" for line in AGAIN.finditer(re.sub(r"//.*", "", text))]
for path in sorted((ROOT / "v4/devices/products/families").glob("*.json")):  # "keeps" does nothing if the driver does not hand it on
    driver = json.loads(path.read_text(encoding="utf-8"))["driver"]
    if driver not in OWN and "belongs(" not in (ROOT / f"v4/devices/{driver.replace('.', '/')}.py").read_text(encoding="utf-8") and not driver.startswith("network."):
        wrong.append(f"{path.relative_to(ROOT)}: {driver} never calls Light.belongs()")
for path in modules:
    parts, text = path.relative_to(ROOT / "v4").parts, path.read_text(encoding="utf-8")
    if parts[0] in ("devices", "service") and parts != ("devices", "base.py"):
        for line in re.findall(r"^.*\b(?!self|super\(\)|hub)[\w\])]+\.draw\(.*$", text, re.M):
            if "lamp.draw(lamp.sent" not in line:  # what went out already, once more
                wrong.append(f"{path.relative_to(ROOT)}: use give(), which dims it, in {line.strip()}")
    if parts[0] == "devices" and re.search(r"^class \w+\((base\.)?Light\)", text, re.M) and not re.search(r"belongs\(|^    feed\b|self\.feed", text, re.M):
        wrong.append(f"{path.relative_to(ROOT)}: nothing says what feeds its lights, see feed in devices/base.py")
# CI shares the checks out over computers: no part may be missing there, and together they are every check, with all of its pieces, once
shares = re.findall(r"^ +part: \[(.*)\]$", (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), re.M)
for listed in (one.split(", ") for one in shares):
    if listed != [f"{i}/{len(listed)}" for i in range(1, len(listed) + 1)]:
        wrong.append(f".github/workflows/ci.yml: these are not all parts: {', '.join(listed)}")
    every, shared = run_checks.checks(), sorted(run_checks.arguments(one)[0] + " " + word for part in listed for one in run_checks.share(run_checks.checks(), part) for word in run_checks.arguments(one)[1] or [""])
    if shared != sorted(f"{name} {word}" for name in every for word in (run_checks.pieces(name) if name in run_checks.PIECES else [""])):
        wrong.append(f"tests/run_checks.py: {len(listed)} parts are not every check once")
if len(shares) != 2:
    wrong.append(".github/workflows/ci.yml: the checks of Linux and Windows are shared out by lines such as part: [1/2, 2/2]")
given = re.findall(r'setContextProperty\("(\w+)"', (ROOT / "v4/window/app.py").read_text(encoding="utf-8"))
wrong += [f"v4/window/app.py: two parts of the window are called {name}, so pages get the wrong one" for name in sorted(set(given)) if given.count(name) > 1]
print("\n".join(wrong) or f"Structure check: PASS, {len(modules)} modules")
sys.exit(bool(wrong))
