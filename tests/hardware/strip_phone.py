#!/usr/bin/env python3
"""This computer plays an SP548E, so that the BanlanX app on a phone shows which messages it sends. The real controller has no part in it.

    python3 tests/hardware/strip_phone.py answer FILE   once, with V4 Lighting closed: keep what the real one answers when asked for its state
    python3 tests/hardware/strip_phone.py FILE LOG      play it for 15 minutes and write what comes to LOG
    python3 tests/hardware/strip_phone.py               check without Bluetooth

What it plays has the model of the real one and an address of its own. Only messages about light, 0x50 to 0x7F, are written down; of
others, such as Wi-Fi settings, only the number and the length. Names in the kept answer are blanked.

Pass criteria, written before the first run:
  known     53 52 00 01 00 04 ff 00 01 fe, the source's example, is command 52 with ff 00 01 fe; so it is in two messages with 2 bytes each
  answer    asked for its state it gives parts of at most 20 bytes that our reader of the real one understands: firmware V3.0.19
  private   the text of a message 0x0C appears nowhere; a damaged message is written down as such and stops nothing
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.devices.network import banlanx, bluetooth  # noqa: E402

MINUTES = 15
SERVICE, CHARACTERISTIC = (bluetooth.UUID.format(n) for n in ("ffe0", "ffe1"))
ROOT = "/v4/strip"


class Played:
    """The controller without Bluetooth: messages in, answers and a log out."""
    def __init__(self, answer, write):
        self.parts = [answer[i:i + 14] for i in range(0, len(answer), 14)]
        self.write, self.waiting = write, {}

    def take(self, data):
        """The messages to answer with."""
        if len(data) < 6 or data[0] != 0x53 or data[5] != len(data) - 6 or data[4] >= data[3]:
            self.write(f"not understood: {len(data)} bytes, starts with {data[:2].hex(' ')}")
            return []
        command, key, total, number = data[1:5]
        kept = self.waiting.setdefault(command, {}) if number else self.waiting.update({command: {}}) or self.waiting[command]
        kept[number] = data[6:]
        if len(kept) < total:
            return []
        del self.waiting[command]
        whole = b"".join(kept[i] for i in sorted(kept))
        shown = whole.hex(" ") if 0x50 <= command < 0x80 or command == banlanx.QUERY else "(content not kept)"
        self.write(f"command {command:02x} key {key:02x} in {total}: {len(whole)} bytes {shown}")
        if command != banlanx.QUERY:
            return []
        return [bytes((0x53, 2, 0, len(self.parts), i, len(part))) + part for i, part in enumerate(self.parts)]


def blank(data):
    """The same answer without names: Wi-Fi network and address are texts in chunk 6."""
    data, at, width = bytearray(data), 1, data[0] + 1
    while at < len(data):
        start = at + 1 + width
        end = start + int.from_bytes(data[at + 1:start], "big")
        if data[at] == 6:
            place = start + 2
            for _ in range(int.from_bytes(data[start:start + 2], "big")):
                size = data[place] if place < end else 0
                data[place + 1:place + 1 + size] = b"x" * size
                place += 1 + size
        at = end
    return bytes(data)


def keep(file):
    device = next(d for d in bluetooth.seen(8, lambda found: [d for d in found if banlanx._mine(d)]) if banlanx._mine(d))
    controller, parts = banlanx.Controller(device["address"]), []
    real = banlanx.state
    banlanx.state = lambda got: parts.append(list(got)) or real(got)
    try:
        found = controller.state()
    finally:
        controller.close()
    data = blank(b"".join(part[6:] for part in parts[-1]))
    with open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as out:
        out.write(data)
    print(f"kept {len(data)} bytes, mode {found['mode']}, effect {found['effect']}")


def play(answer, log):
    import dbus
    import dbus.service
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
    DBusGMainLoop(set_as_default=True)
    bus, loop = dbus.SystemBus(), GLib.MainLoop()
    out = open(os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", buffering=1)

    def write(text):
        print(time.strftime("%H:%M:%S"), text, file=out)
        print(time.strftime("%H:%M:%S"), text, flush=True)
    played, props = Played(answer, write), "org.freedesktop.DBus.Properties"

    class Thing(dbus.service.Object):
        def __init__(self, path, interface, values):
            self.path, self.values = path, {interface: values}
            super().__init__(bus, path)

        @dbus.service.method(props, in_signature="s", out_signature="a{sv}")
        def GetAll(self, interface):
            return self.values[interface]

        @dbus.service.signal(props, signature="sa{sv}as")
        def PropertiesChanged(self, interface, changed, gone):
            pass

    class Root(dbus.service.Object):
        @dbus.service.method("org.freedesktop.DBus.ObjectManager", out_signature="a{oa{sa{sv}}}")
        def GetManagedObjects(self):
            return {dbus.ObjectPath(thing.path): thing.values for thing in (service, characteristic)}

    class Characteristic(Thing):
        @dbus.service.method("org.bluez.GattCharacteristic1", in_signature="aya{sv}")
        def WriteValue(self, value, options):
            for i, part in enumerate(played.take(bytes(value))):
                GLib.timeout_add(20 * i, lambda part=part: self.PropertiesChanged("org.bluez.GattCharacteristic1", {"Value": dbus.ByteArray(part)}, []) and False)

        @dbus.service.method("org.bluez.GattCharacteristic1")
        def StartNotify(self):
            write("the phone listens")

        @dbus.service.method("org.bluez.GattCharacteristic1")
        def StopNotify(self):
            write("the phone stopped listening")

    class Advertisement(Thing):
        @dbus.service.method("org.bluez.LEAdvertisement1")
        def Release(self):
            write("no longer shown to phones")
    root = Root(bus, ROOT)
    service = Thing(ROOT + "/s", "org.bluez.GattService1", {"UUID": SERVICE, "Primary": True})
    characteristic = Characteristic(ROOT + "/s/c", "org.bluez.GattCharacteristic1", {
        "UUID": CHARACTERISTIC, "Service": dbus.ObjectPath(ROOT + "/s"), "Flags": dbus.Array(["write-without-response", "write", "notify"], signature="s")})
    objects = dbus.Interface(bus.get_object("org.bluez", "/"), "org.freedesktop.DBus.ObjectManager").GetManagedObjects()
    path, adapter = next((p, i["org.bluez.Adapter1"]) for p, i in objects.items() if "org.bluez.LEAdvertisingManager1" in i)
    own = bytes.fromhex(str(adapter["Address"]).replace(":", ""))
    shown = Advertisement(ROOT + "/a", "org.bluez.LEAdvertisement1", {
        "Type": "peripheral", "LocalName": banlanx.NAME.split()[1], "ServiceUUIDs": dbus.Array([SERVICE], signature="s"),
        "ManufacturerData": dbus.Dictionary({dbus.UInt16(banlanx.MAKER): dbus.ByteArray(b"\x63\x10" + own)}, signature="qv")})
    failed = []

    def wrong(error):
        failed.append(error.get_dbus_name())
        loop.quit()
    here, options = bus.get_object("org.bluez", path), dbus.Dictionary({}, signature="sv")
    dbus.Interface(here, "org.bluez.GattManager1").RegisterApplication(ROOT, options, reply_handler=lambda: write("ready for the phone"), error_handler=wrong)
    dbus.Interface(here, "org.bluez.LEAdvertisingManager1").RegisterAdvertisement(shown.path, options, reply_handler=lambda: write("shown to phones as SP548E"), error_handler=wrong)
    GLib.timeout_add_seconds(60 * MINUTES, loop.quit)
    try:
        loop.run()
    except KeyboardInterrupt:
        pass
    write(f"ended {failed or ''}")  # BlueZ forgets the service and the advertisement when this program ends
    return bool(failed or not root)


def check():
    said = []
    about, now = b"\0\x28V3.0.19 \6\3\3\0\1\0\1", bytes((1, 6, 0, 1, 0, 0, 1, 1, 1, 200, 255, 9, 8, 7, 0, 0, 4, 10, 1, 16, 0, 255, 0, 0, 0, 255, 0, 0, 0, 0))
    names = b"\0\2\4home\3abc"
    answer = blank(b"\1" + b"".join(bytes((kind, 0, len(chunk))) + chunk for kind, chunk in ((1, about), (3, now), (6, names))))
    one = Played(answer, said.append)
    one.take(bytes.fromhex("535200010004ff0001fe"))
    one.take(bytes.fromhex("535200020002ff00")), one.take(bytes.fromhex("53520002010201fe"))
    known = said == ["command 52 key 00 in 1: 4 bytes ff 00 01 fe", "command 52 key 00 in 2: 4 bytes ff 00 01 fe"]
    parts = one.take(banlanx.message(banlanx.QUERY, 1))
    answered = max(map(len, parts)) <= 20 and banlanx.state(parts)["firmware"] == "V3.0.19" and b"home" not in answer
    del said[:]
    one.take(bytes((0x53, 0x0C, 0, 1, 0, 6)) + b"secret"), one.take(b"\x53\x52\0"), one.take(b""), one.take(bytes((0x53, 0x52, 0, 2, 1, 1, 7)))
    private = len(said) == 3 and not any("secret" in text or b"secret".hex(" ") in text for text in said)
    for name, good in (("known", known), ("answer", answered), ("private", private)):
        print(f"{'PASS' if good else 'FAIL'}  {name}")
    return not (known and answered and private)


if __name__ == "__main__":
    if sys.argv[1:2] == ["answer"]:
        keep(sys.argv[2])
    else:
        sys.exit(play(Path(sys.argv[1]).read_bytes(), sys.argv[2]) if len(sys.argv) == 3 else check())
