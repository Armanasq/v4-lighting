#!/usr/bin/env python3
"""Checks tests/hardware/read_capture.py on recordings built here byte by byte. Needs no device.

    python3 tests/capture_check.py

The recordings follow the pcapng draft (draft-ietf-opsawg-pcapng) and USBPcap's own header USBPcap.h, not
the reader. Pass criteria, written before the reader:
 find      the mouse is found by the device descriptor in the recording, and another device is not listed
 commands  exactly the feature reports, output reports and reads that were built in, in order, with their bytes
 private   bytes of another device and the mouse's own movement never appear in the output
 changes   commands more than a second apart are separate changes; only the byte that differs is named
 old       USBPcap before 1.5 (data in a packet of its own) gives the same commands as the new form
 clock     nanosecond and big-endian files give the same result
 refused   a command the mouse refused is marked
 cipher    the published example 0c 00 00 ff .. f4 with key 64A3E2 decodes from 26 ac e6 7f e1 a2 4e 76,
           which was recorded from an MSI M99 (OpenRGB issue 1393), and a wrong key is reported as wrong
 rear      --rear on recordings of the rear lights, 1038:1146, put together here from docs/HARDWARE.md: 524 bytes,
           0c 00 1d 00, 29 times (zone, ff, 00, 00), then zeros is PROVEN, exit code 0. One thing changed at a time is
           DIFFERENT, exit code 3, and names it: count, order of zones, a zone missing, ff at the end, length, refused, one
           wrong report among good ones. NOT DECIDED, exit code 4: no color report, effects only, another color than red.
           Other commands beside good colors are named. Data of another device is warned about and never printed
 damage    a cut file, a cut packet, a foreign file and a recording without the mouse end with a message
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

READER = Path(__file__).resolve().parent / "hardware" / "read_capture.py"
MOUSE, OTHER = 5, 9
failed = 0


def check(name, good, detail=""):
    global failed
    failed += not good
    print(f"{'ok  ' if good else 'FAIL'} {name}" + ("" if good else f"\n{detail}"))


def block(e, kind, body):
    body += bytes(-len(body) % 4)
    size = struct.pack(e + "I", len(body) + 12)
    return struct.pack(e + "I", kind) + size + body + size


def pcapng(packets, e="<", nano=False, link=249):
    """Section header, one interface, an ignored statistics block, then one enhanced packet block each."""
    out = block(e, 0x0A0D0D0A, struct.pack(e + "IHHq", 0x1A2B3C4D, 1, 0, -1))
    option = struct.pack(e + "HHB3xHH", 9, 1, 9, 0, 0) if nano else b""
    out += block(e, 1, struct.pack(e + "HHI", link, 0, 0) + option)
    out += block(e, 5, struct.pack(e + "III", 0, 0, 0))
    for seconds, data in packets:
        t = int(1_700_000_000 * 10**6 + round(seconds * 10**6)) * (1000 if nano else 1)
        out += block(e, 6, struct.pack(e + "5I", 0, t >> 32, t & 0xFFFFFFFF, len(data), len(data)) + data)
    return out


def packet(irp, device, endpoint, transfer, data=b"", done=False, status=0, stage=None):
    extra = b"" if stage is None else bytes([stage])
    head = struct.pack("<HQIHBHHBBI", 27 + len(extra), irp, status, 0x1B, done, 1, device, endpoint, transfer, len(data))
    return head + extra + data


def descriptor(t, irp, device, vendor, product):
    setup = bytes.fromhex("8006000100001200")
    answer = struct.pack("<BBHBBBBHHHBBBB", 18, 1, 0x200, 0, 0, 0, 8, vendor, product, 0x306, 1, 2, 0, 1)
    return [(t, packet(irp, device, 0x80, 2, setup, stage=0)),
            (t, packet(irp, device, 0x80, 2, answer, True, stage=3))]


def feature(t, irp, data, old=False, status=0, device=MOUSE):
    setup = struct.pack("<BBHHH", 0x21, 9, 0x300, 2, len(data))
    if old:
        return [(t, packet(irp, device, 0, 2, setup, stage=0)), (t, packet(irp, device, 0, 2, data, stage=1)),
                (t, packet(irp, device, 0, 2, b"", True, status, stage=2))]
    return [(t, packet(irp, device, 0, 2, setup + data, stage=0)),
            (t, packet(irp, device, 0, 2, b"", True, status, stage=3))]


def read(t, irp, data, old=False):
    setup = struct.pack("<BBHHH", 0xA1, 1, 0x300, 2, len(data))
    out = [(t, packet(irp, MOUSE, 0x80, 2, setup, stage=0)),
           (t, packet(irp, MOUSE, 0x80, 2, data, True, stage=1 if old else 3))]
    return out + [(t, packet(irp, MOUSE, 0x80, 2, b"", True, stage=2))] * old


def interrupt(t, irp, endpoint, data, device=MOUSE):
    if endpoint & 0x80:
        return [(t, packet(irp, device, endpoint, 1)), (t, packet(irp, device, endpoint, 1, data, True))]
    return [(t, packet(irp, device, endpoint, 1, data)), (t, packet(irp, device, endpoint, 1, b"", True))]


def recording(old=False):
    a, b = bytes.fromhex("0c000000000000f3"), bytes.fromhex("0c0000ff000000f4")
    table = bytes(range(32))
    return [*descriptor(0, 1, OTHER, 0x046D, 0xC31C), *descriptor(0, 2, MOUSE, 0x04D9, 0xA31C),
            *interrupt(1, 3, 0x81, b"\xde\xad\xbe\xef", OTHER), *interrupt(1.1, 4, 0x81, b"\xca\xfe\xba\xbe"),
            *feature(1.2, 5, b"\x99" * 8, device=OTHER),
            *feature(2, 6, a, old), *interrupt(2.1, 7, 0x03, table), *read(2.2, 8, b"\x83\x01\x02\x03\0\0\0\0", old),
            *feature(9, 6, b, old), *interrupt(9.1, 7, 0x03, table), *read(9.2, 8, b"\x83\x01\x02\x03\0\0\0\0", old)]


def run(data, *options):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "test.pcapng"
        path.write_bytes(data)
        r = subprocess.run([sys.executable, READER, path, *options], capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr


code, text = run(pcapng(recording()))
lines = [line.strip() for line in text.splitlines()]
check("find", code == 0 and "04d9:a31c" in text and "046d" not in text and "3.06" in text, text)
sent = [line for line in lines if line[:4] in ("SET ", "OUT ", "GET ")]
expected = ["0c 00 00 00 00 00 00 f3", bytes(range(32)).hex(" "), "83 01 02 03 00 00 00 00",
            "0c 00 00 ff 00 00 00 f4", bytes(range(32)).hex(" "), "83 01 02 03 00 00 00 00"]
check("commands", len(sent) == 6 and all(e in s for e, s in zip(expected, sent)), text)
check("private", not any(x in text for x in ("de ad", "ca fe", "99 99")), text)
check("changes", text.count("Change ") == 2 and "byte 3: 00 -> ff, byte 7: f3 -> f4" in text
      and text.count("->") == 2, text)
check("old", run(pcapng(recording(old=True)))[1] == text)
check("clock", run(pcapng(recording(), nano=True))[1] == text and run(pcapng(recording(), e=">"))[1] == text)

start = descriptor(0, 1, MOUSE, 0x04D9, 0xA31C)
code, text = run(pcapng(start + feature(1, 2, b"\x0c" * 8, status=0xC0000004)))
check("refused", "REFUSED" in text and "REFUSED" not in run(pcapng(recording()))[1], text)
wire = pcapng(start + feature(1, 2, bytes.fromhex("26ace67fe1a24e76")))
check("cipher", "0c 00 00 ff 00 00 00 f4" in run(wire, "--key", "64A3E2")[1]
      and "1 of 1" in run(wire, "--key", "64A3E2")[1] and "0 of 1" in run(wire, "--key", "FB1255")[1])

# the first bytes a mouse gives after it was plugged in, made from two published keys with the formula in PROTOCOL.md
for key, fresh in {'64A3E2': '26a7867fe17d7676', 'FB1255': '2728f5ffd8fd8e76'}.items():
    done = subprocess.run([sys.executable, READER, "--fresh", fresh], capture_output=True, text=True)
    check(f"key {key}", done.stdout == f"key {key}\n", done.stdout + done.stderr)
done = subprocess.run([sys.executable, READER, "--fresh", "00" * 8], capture_output=True, text=True)
check("no key", "no key" in done.stdout, done.stdout + done.stderr)

def lights(*reports, product=0x1146, status=0):
    """A recording of the rear lights: the version question, then these reports a second apart."""
    out = [*descriptor(0, 1, MOUSE, 0x1038, product), (1, packet(2, MOUSE, 0x00, 2, bytes.fromhex("2109000200004000") + b"\x10" + bytes(63), stage=0)),
           (1, packet(2, MOUSE, 0x00, 2, b"", True, stage=3))]
    for i, data in enumerate(reports):
        setup = struct.pack("<BBHHH", 0x21, 9, 0x300, 0, len(data))
        out += [(2 + i, packet(9 + i, MOUSE, 0, 2, setup + data, stage=0)), (2 + i, packet(9 + i, MOUSE, 0, 2, b"", True, status, stage=3))]
    return out


def colors(zones=range(29), color="ff0000", head="0c001d00", fill=0, size=524):
    data = bytes.fromhex(head) + b"".join(bytes([zone]) + bytes.fromhex(color) for zone in zones)
    return data + bytes([fill]) * (size - len(data))


good, swapped = colors(), [1, 0, *range(2, 29)]
for name, reports, word, number, hint in (
        ("proven", [good], "PROVEN", 0, "29 zones"),
        ("proven, dark before", [colors(color="102030"), good], "PROVEN", 0, "2 color reports"),
        ("proven, others", [b"\x0b" + bytes(523), good], "PROVEN", 0, "0b"),
        ("count", [colors(head="0c003500")], "DIFFERENT", 3, "0c 00 35 00"),
        ("order", [colors(swapped)], "DIFFERENT", 3, "1, 0, 2"),
        ("missing", [colors(range(28))], "DIFFERENT", 3, "zones"),
        ("end", [colors(fill=255)], "DIFFERENT", 3, "ff ff ff ff"),
        ("length", [colors(size=520)], "DIFFERENT", 3, "520"),
        ("one of three", [good, colors(swapped), good], "DIFFERENT", 3, "1, 0, 2"),
        ("nothing", [], "NOT DECIDED", 4, "no color"),
        ("effects only", [b"\x0b" + bytes(523)], "NOT DECIDED", 4, "0b"),
        ("blue", [colors(color="0000ff")], "NOT DECIDED", 4, "00 00 ff")):
    code, text = run(pcapng(lights(*reports)), "--rear")
    words = [w for w in ("PROVEN", "DIFFERENT", "NOT DECIDED") if text.count(w + ":")]
    check(f"rear: {name}", code == number and words == [word] and hint in text and "Traceback" not in text and "WARNING" not in text, text)
code, text = run(pcapng(lights(good, status=0xC0000004)), "--rear")
check("rear: refused", code == 3 and "refused" in text, text)
code, text = run(pcapng([*descriptor(0, 1, OTHER, 0x1532, 0x0287), *interrupt(1, 3, 0x81, b"\xde\xad\xbe\xef", OTHER), *lights(good)]), "--rear")
check("rear: another device", code == 0 and "WARNING" in text and "de ad" not in text, text)
code, text = run(pcapng(lights(good, product=0x113A)), "--rear")
check("rear: the keyboard instead", code == 1 and "not in this recording" in text, text)

whole = pcapng(recording())
short = packet(3, MOUSE, 0x03, 1, bytes(32))[:-4]
for name, data in {"cut file": whole[:-7], "cut packet": pcapng(start + [(1, short)]), "foreign file": b"PK\3\4" * 9,
                   "empty file": b"", "wrong link type": pcapng(recording(), link=1),
                   "no mouse": pcapng(recording()[:2]), "block of size 0": whole[:28] + bytes(40),
                   "header too long": pcapng(start + [(1, b"\xff\xff" + bytes(40))])}.items():
    code, text = run(data)
    check(f"damage: {name}", code == 1 and "Traceback" not in text and len(text.splitlines()) == 1, text)
for cut in range(0, len(whole), 7):  # whatever the length, a message and never a crash or a hang
    code, text = run(whole[:cut])
    if "Traceback" in text:
        check(f"damage: cut at {cut}", False, text)
        break
else:
    check("damage: cut anywhere", True)
print("Capture check: " + ("FAIL" if failed else "PASS"))
sys.exit(bool(failed))
