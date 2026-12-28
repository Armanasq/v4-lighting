#!/usr/bin/env python3
"""Writes docs/DEVICES.md from the lists that the app itself reads, so the page can't name what the app doesn't have.

    python packaging/device_list.py            write docs/DEVICES.md
    python packaging/device_list.py --check    change nothing, and end with 1 if the page is out of date

The USB devices, graphics cards and memory come from v4/devices/products. Most network lights are families there too; the rest are read from their modules in
v4/devices/network, as text, so this needs nothing but Python. tests/device_list_check.py runs the check.
"""
import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS = ROOT / "v4/devices/products"
NETWORK = ROOT / "v4/devices/network"
PAGE = ROOT / "docs/DEVICES.md"
# Windows reaches some devices another way than through the driver of their family, which then says "linux" only. See devices/catalog.py.
RAZER_KINDS = "keyboard", "mouse", "mousepad", "headset", "keypad"  # what Razer Synapse lights
WINDOWS_WAYS = {"1038:113a": "SteelSeries GG", "04d9:a31c": "yes"}
NOT_LIT = {"1038:1146"}  # the rear lights of the MSI Titan: there is a driver, but the window has no way to switch it on, see window/bridge.py
TRIED = {"TESTED": "**yes**", "PROGRAM": "no, only with the other project's own program", "WRITTEN": "no"}
BUSES = {"usb": "USB", "bluetooth": "Bluetooth", "network": "Network", "serial": "Serial port", "smbus": "Inside the computer"}


def read(folder):
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted((PRODUCTS / folder).glob("*.json"))}


def cell(text):
    return str(text).replace("|", "\\|")


def table(head, rows):
    return [f"| {' | '.join(head)} |", "|---" * len(head) + "|", *(f"| {' | '.join(map(cell, row))} |" for row in rows)]


def anchor(heading):
    """The address that GitHub gives a heading."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def system(family, name):
    return "yes" if name in family["systems"] else "-"


def windows(product, family):
    number = product["id"]
    if number.startswith("1532:") and product["kind"] in RAZER_KINDS:
        return "Razer Synapse"
    return WINDOWS_WAYS.get(number) or system(family, "win32")


def module_lights(families):
    """[(name, bus, proof, linux, windows)] of the network lights that are not a family in the product list."""
    listed = ast.parse((NETWORK / "__init__.py").read_text(encoding="utf-8"))
    names = next([key.value for key in node.value.keys] for node in listed.body
                 if isinstance(node, ast.Assign) and any(getattr(target, "id", "") == "FAMILIES" for target in node.targets))
    found = []
    for module in names:
        if any(family["driver"] == f"network.{module}" for family in families.values()):
            continue
        text = (NETWORK / f"{module}.py").read_text(encoding="utf-8")
        name = re.search(r'^NAME\b[^=\n]*=\s*"([^"]+)"', text, re.M)[1]
        proof = re.search(r"^ +proof = (TESTED|PROGRAM|WRITTEN)\b", text, re.M)
        bus = "Bluetooth" if re.search(r"^from \. import .*\bbluetooth\b", text, re.M) else "Network"
        found.append((name, bus, proof[1] if proof else "WRITTEN", "yes", "yes"))
    return found


def page():
    families, makers = read("families"), read("makers")
    products = {}
    for file in makers.values():
        products.setdefault(file["maker"], []).extend(file["products"])
    every = [product for found in products.values() for product in found]
    tried = [product for product in every if product["proof"] == "tested"]
    inside = sum(families[product["family"]]["bus"] == "smbus" for product in every)
    unlit = sum(bool(product.get("unlit")) for product in every)

    others = module_lights(families)
    used = {product["family"] for product in every}
    for key, family in families.items():
        if key not in used:  # devices that say themselves how they talk, and lights that are not on USB
            others.append((family["name"], BUSES.get(family["bus"], family["bus"]), "WRITTEN", system(family, "linux"), system(family, "win32")))
    others.sort(key=lambda row: (row[1], row[0].casefold()))
    tried_others = [row[0] for row in others if row[2] == "TESTED"]

    lines = [
        "# Supported devices",
        "",
        "<!-- Written by packaging/device_list.py. Do not edit: change the lists in v4/devices and run the script. -->",
        "",
        "**Most of these have never been lit on a real device.** Their drivers follow what other projects published, and were tested against",
        "simulated devices only. If you have one, [telling us what it did](https://github.com/Armanasq/v4-lighting/issues/new/choose) is the most",
        "useful thing you can do.",
        "",
        f"- {len(every)} products of {len(products)} makers have a driver: {len(every) - inside} on USB, and {inside} graphics cards and memory modules. "
        f"{len(tried)} of them were tried on a real one: "
        f"{', '.join(sorted((product['name'] for product in tried), key=str.casefold))}.",
        f"- {unlit} of them are not lit by the app: it only reaches what they keep themselves, such as the resolution of a mouse.",
        f"- Of the other kinds of lights, tried on a real one: {', '.join(tried_others) or 'none'}.",
        "",
        "## How to read the tables",
        "",
        "| Column | Meaning |",
        "|---|---|",
        "| Tried | **yes**: someone saw the right colors on a real one. **no**: only simulated. Such a device stays dark until you switch it on, unless a maker's program lights it |",
        "| Number | On USB: maker and product. Of a graphics card: the maker and model of the card on the PCI bus, and it has to be the listed chip too |",
        "| Linux, Windows | **yes**: the app has a way to light it there. **-**: it has none. **settings only**: it is not lit, but its settings are reached. A program's name: that program has to run, and lights it for the app |",
        "",
        "Under Windows, the app's own USB drivers are new and none of them has been tried on a real device there. On Linux, a Razer device without a",
        "driver here is lit through [OpenRazer](https://openrazer.github.io), if that is installed. A device that the app doesn't know gets nothing.",
        "What the app sees on your computer: **Gear → Add lights**.",
        "",
        "## Network, Bluetooth, serial and self-describing lights",
        "",
        *table(("Lights", "Connection", "Tried", "Linux", "Windows"), [(name, bus, TRIED[proof], linux, win) for name, bus, proof, linux, win in others]),
        "",
        "## Devices by maker",
        "",
        " · ".join(f"[{maker}](#{anchor(maker)})" for maker in sorted(products, key=str.casefold)),
    ]
    for maker in sorted(products, key=str.casefold):
        rows = []
        for product in sorted(products[maker], key=lambda one: (one["name"].casefold(), one["id"])):
            family = families[product["family"]]
            ways = ("settings only", "-") if product.get("unlit") else ("-", "-") if product["id"] in NOT_LIT else (system(family, "linux"), windows(product, family))
            rows.append((product["name"], product["kind"], f"`{product['id']}`", "**yes**" if product["proof"] == "tested" else "no",
                         *ways))
        lines += ["", f"### {maker}", "", *table(("Product", "Kind", "Number", "Tried", "Linux", "Windows"), rows)]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="change nothing, and end with 1 if the page is out of date")
    text = page()
    if not parser.parse_args().check:
        PAGE.write_text(text, encoding="utf-8", newline="\n")
        print(f"Wrote {PAGE.relative_to(ROOT)}")
    elif not PAGE.is_file() or PAGE.read_text(encoding="utf-8") != text:
        sys.exit("docs/DEVICES.md is out of date. Run: python packaging/device_list.py")


if __name__ == "__main__":
    main()
