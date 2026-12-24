#!/usr/bin/env python3
"""List the commands in a USB recording made with Wireshark and USBPcap, and what changed between them.

    python3 tests/hardware/read_capture.py red.pcapng
    python3 tests/hardware/read_capture.py red.pcapng --key 64A3E2     also decode (see below)
    python3 tests/hardware/read_capture.py rear.pcapng --rear      the laptop's rear lights: PROVEN or DIFFERENT
    python3 tests/hardware/read_capture.py --fresh 0123456789abcdef    the key, from what mouse_read.c read

It only reads the file and talks to no device. docs/MSI_M99_CAPTURE.md says how to make a recording of the mouse, and
docs/REAR_LIGHTS_CAPTURE.md one of the rear lights.

SET is a report sent on the control channel, OUT one sent to an interrupt endpoint, GET an answer that was
asked for. Commands more than a second apart count as separate changes, and each is compared with the
one before. Other devices and the mouse's own movement are left out, because a recording can hold what was typed.

--key is the 6 letters and digits that Holtek's 04d9:a09f mice mix into each 8-byte command. The method is
described in github.com/salahmak/holtek-a09f-config (docs/PROTOCOL.md) and .../Abnegation/Gaming-Fury-Mouse-for-Linux.
04d9:a31c does the same: a real one answered with the key FB1464 on 24 December 2026.

Formats: pcapng, draft-ietf-opsawg-pcapng; USBPcap, USBPcapDriver/include/USBPcap.h in github.com/desowin/usbpcap.
"""
import argparse
import re
import struct
import sys
from pathlib import Path

USBPCAP = 249  # link type
HEAD = struct.Struct("<HQIHBHHBBI")  # length, request id, status, function, info, bus, device, endpoint, type, data
CONTROL = 2  # transfer type
SETUP, STATUS = 0, 2  # stages of a control transfer; the others carry data
PAUSE = 1.  # seconds without a command that separate two changes
REAR, ZONES, REPORT = "1038:1146", 29, 524  # what v4/native/steelseries.c would send, see docs/HARDWARE.md
ADD = (0x25, 0xF6, 0xE4, 0x76, 0x47, 0x54, 0xE6, 0x76)


class Bad(Exception):
    pass


def packets(data):
    """(seconds, bytes) for every packet."""
    at, order, ticks = 0, "<", []
    if data[:4] != b"\x0a\x0d\x0d\x0a":
        raise Bad("not a pcapng recording; in Wireshark use File, Save As, pcapng")
    while at < len(data):
        if data[at:at + 4] == b"\x0a\x0d\x0d\x0a":  # a new section sets the byte order and forgets the interfaces
            order, ticks = "<" if data[at + 8:at + 12] == b"\x4d\x3c\x2b\x1a" else ">", []
        if at + 12 > len(data):
            raise Bad("the recording is cut off")
        kind, size = struct.unpack_from(order + "II", data, at)
        if size < 12 or size % 4 or at + size > len(data):
            raise Bad("the recording is cut off or damaged")
        body = data[at + 8:at + size - 4]
        at += size
        if kind == 1:
            if struct.unpack_from(order + "H", body)[0] != USBPCAP:
                raise Bad("not recorded with USBPcap; choose a USBPcap interface in Wireshark")
            ticks.append(resolution(body[8:], order))
        elif kind == 6:
            card, high, low, held, real = struct.unpack_from(order + "5I", body)
            if card >= len(ticks) or held > len(body) - 20:
                raise Bad("the recording is damaged")
            if held < real:
                raise Bad("long packets were cut; leave the snapshot length in Wireshark as it was and record again")
            yield (high << 32 | low) * ticks[card], body[20:20 + held]
        elif kind in (2, 3):
            raise Bad("this kind of pcapng is not supported; open it in Wireshark and save it again as pcapng")


def resolution(options, order):
    """Seconds per clock tick of an interface."""
    while len(options) >= 4:
        code, size = struct.unpack_from(order + "HH", options)
        if code == 9 and size == 1 and len(options) > 4:
            power = options[4]
            return 2. ** -(power & 127) if power & 128 else 10. ** -power
        if code == 0:
            break
        options = options[4 + size + -size % 4:]
    return 1e-6


def transfers(data, wanted, number):
    """The commands sent to one device, as dicts, its own release number, and how many other devices sent something."""
    others = set()
    found, waiting, commands, release, start = set(), {}, [], None, None
    for time, packet in packets(data):
        start = time if start is None else start
        if len(packet) < HEAD.size:
            raise Bad("the recording is damaged")
        length, request, status, _, info, bus, device, endpoint, kind, size = HEAD.unpack_from(packet)
        load, done = packet[length:], info & 1
        if length < HEAD.size + (kind == CONTROL) or length > len(packet) or (kind <= 3 and len(load) < size):
            raise Bad("the recording is damaged or long packets were cut")
        who, load = (bus, device), load[:size]
        stage = packet[HEAD.size] if kind == CONTROL else None
        if kind == CONTROL and len(load) == 18 and load[:2] == b"\x12\x01" and stage != SETUP and done:
            if load[8:12] == wanted:  # a device descriptor: the address belongs to this product from here on
                found.add(who)
                release = load[13], load[12]
            else:
                found.discard(who)
        if number is not None:
            found = {who} if device == number else set()
        if who not in found:
            if kind == 1 and load:
                others.add(who)
            continue
        if kind == CONTROL and stage == SETUP:
            if len(load) < 8:
                raise Bad("the recording is damaged")
            way, what, value, index, _ = struct.unpack_from("<BBHHH", load)
            if not way & 0x60:  # standard requests: descriptors and the like, the same for every device
                waiting.pop(request, None)
                continue
            report = way & 0x7F == 0x21 and what in (1, 9) and {1: "input", 2: "output", 3: "feature"}.get(value >> 8)
            name = (f"{report} report {value & 255}, interface {index}" if report
                    else f"request {way:02x} {what:02x} {value:04x} {index:04x}")
            waiting[request] = {"time": time - start, "name": ("GET " if way & 128 else "SET ") + name,
                                "data": load[8:], "refused": False}
            commands.append(waiting[request])
        elif kind == CONTROL and request in waiting:
            if stage != STATUS:
                waiting[request]["data"] += load
            waiting[request]["refused"] |= bool(done and status)
        elif kind != CONTROL and not endpoint & 128:
            if not done:
                waiting[request] = {"time": time - start, "name": f"OUT endpoint {endpoint}", "data": load,
                                    "refused": False}
                commands.append(waiting[request])
            elif request in waiting:
                waiting[request]["refused"] |= bool(status)
    if start is None:
        raise Bad("the recording is empty")
    if not (release or commands):
        raise Bad("the device is not in this recording; plug it in again while Wireshark records")
    return commands, release, len(others - found)


def unscramble(wire, key):
    turned = [(byte - add) & 255 for byte, add in zip(wire, ADD)]
    q = [turned[i] >> 3 | (turned[i - 1] & 7) << 5 for i in range(8)]
    return bytes((q[5] ^ key[4], q[4] ^ key[3], q[7], q[6] ^ key[5], q[1] ^ key[0], q[0], q[3] ^ key[2], q[2] ^ key[1]))


def key_of(fresh):
    """The key, from the feature report of a mouse that was just plugged in: eight zeros, scrambled. None if it is not.
    Two bytes carry no key and must come out as 0; the other six must be letters or digits. That is a guess, not a proof:
    an M99 Pro's 2728f5ffe8058676 is zeros with its key FB1464, but with FB1255 it reads like a release number, 03 06.
    Only a question that the mouse answers settles it, see mouse_read.c."""
    plain = unscramble(fresh, bytes(6))
    key = bytes(plain[i] for i in (4, 7, 6, 1, 0, 3))
    return key.decode() if not plain[2] | plain[5] and re.fullmatch(rb"[0-9A-Za-z]{6}", key) else None


def difference(old, new):
    if len(old) != len(new):
        return f"length {len(old)} -> {len(new)}"
    return ", ".join(f"byte {i}: {a:02x} -> {b:02x}" for i, (a, b) in enumerate(zip(old, new)) if a != b)


def wrong(data):
    """What makes a color report another one than the driver's, or ""."""
    zones = list(data[4:4 + 4 * ZONES:4])
    if len(data) != REPORT:
        return f"it has {len(data)} bytes and not {REPORT}"
    if data[:4] != bytes((0x0C, 0, ZONES, 0)):
        return f"it starts with {data[:4].hex(' ')} and not 0c 00 1d 00"
    if zones != list(range(ZONES)):
        return f"its zones are {', '.join(map(str, zones))} and not 0 to 28 in order"
    rest = data[4 + 4 * ZONES:]
    return f"zeros are missing after the last zone, it goes on with {rest[:8].hex(' ')}" if any(rest) else ""


def rear(commands):
    """(verdict, exit code): did SteelSeries' own software send what our driver would? The user chose plain red."""
    sent = [c for c in commands if c["name"].startswith("SET feature") and c["data"][:1] == b"\x0c"]
    kinds = {}
    for c in commands:
        if c not in sent:
            kind = f"{c['name']} that starts with {c['data'][:4].hex(' ') or 'nothing'}"
            kinds[kind] = kinds.get(kind, 0) + 1
    print("".join(f"Also: {count} x {kind}\n" for kind, count in kinds.items()), end="")
    if not sent:
        return "NOT DECIDED: there is no color report (feature, 0c) in it. The software showed the color in another way, see above", 4
    for c in sent:
        problem = "the lights refused it" if c["refused"] else wrong(c["data"])
        if problem:
            return f"DIFFERENT: color report at {c['time']:.1f} s: {problem}", 3
    last = sent[-1]["data"]
    shown = {last[at + 1:at + 4] for at in range(4, 4 + 4 * ZONES, 4)}
    if not all(color[0] and not color[1] | color[2] for color in shown):
        return ("NOT DECIDED: the layout is right, but the last report is not plain red on all zones: "
                + ", ".join(sorted(color.hex(" ") for color in shown)) + ". Record once more with all of the rear lights red"), 4
    return f"PROVEN: {len(sent)} color reports, all {REPORT} bytes, 0c 00 1d 00, {ZONES} zones in order, red first, then zeros", 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path, nargs="?")
    parser.add_argument("--fresh", type=bytes.fromhex, help="the 8 bytes read from a mouse that was just plugged in")
    parser.add_argument("--id", default="04d9:a31c", help="the device as vendor:product (default %(default)s)")
    parser.add_argument("--rear", action="store_true", help="say whether the rear lights got what our driver would send")
    parser.add_argument("--device", type=int, help="its number in the recording, if it is not found by itself")
    parser.add_argument("--key", help="6 letters or digits, to decode 8-byte commands")
    args = parser.parse_args()
    if args.fresh is not None:
        if len(args.fresh) != 8:
            parser.error("--fresh is 8 bytes")
        print(f"key {key_of(args.fresh)}" if key_of(args.fresh) else "not a scrambled row of zeros: no key")
        return
    if not args.file:
        parser.error("name a recording")
    args.id = REAR if args.rear else args.id
    if not re.fullmatch("[0-9a-fA-F]{4}:[0-9a-fA-F]{4}", args.id):
        parser.error("--id looks like 04d9:a31c")
    if args.key and not re.fullmatch("[0-9A-Za-z]{6}", args.key):
        parser.error("--key is 6 letters or digits")
    vendor, product = (int(x, 16) for x in args.id.split(":"))
    commands, release, others = transfers(args.file.read_bytes(), struct.pack("<HH", vendor, product), args.device)

    print(f"{args.file.name}: {args.id.lower()}"
          + (f", release {release[0]:x}.{release[1]:02x}" if release else "") + f", {len(commands)} commands")
    if args.rear:
        if others:
            print(f"WARNING: it also holds data of {others} other devices, which can be typed keys. Do not pass this file on")
        verdict, code = rear(commands)
        print(verdict)
        sys.exit(code)
    changes = []
    for command in commands:
        short = len(command["data"]) == 8 and "feature" in command["name"]
        command["plain"] = unscramble(command["data"], args.key.encode()) if short and args.key else command["data"]
        if not changes or command["time"] - changes[-1][-1]["time"] > PAUSE:
            changes.append([])
        changes[-1].append(command)
    before = []
    # ponytail: compared by position. If one change has an extra command, the ones after it all show as different
    for i, change in enumerate(changes, 1):
        print(f"\nChange {i}, {change[0]['time']:.1f} s, {len(change)} commands"
              + (f" (the one before had {len(before)})" if before and len(before) != len(change) else ""))
        for j, command in enumerate(change):
            print(f"  {command['name']}: {command['data'].hex(' ')}"
                  + (f"  =  {command['plain'].hex(' ')}" if command["plain"] is not command["data"] else "")
                  + ("  REFUSED" if command["refused"] else ""))
            if j < len(before):
                other = before[j]
                note = (difference(other["plain"], command["plain"]) if other["name"] == command["name"]
                        else "another kind of command than before")
                if note:
                    print(f"      {note}")
        before = change
    sent = [c["plain"] for c in commands if c["name"].startswith("SET feature") and len(c["plain"]) == 8]
    if sent:
        print(f"\nChecksum (all 8 bytes add up to 255): right in {sum(sum(p) % 256 == 255 for p in sent)} of {len(sent)}"
              + (f" with key {args.key}" if args.key else " without a key"))


if __name__ == "__main__":
    try:
        main()
    except Bad as e:
        sys.exit(f"{sys.argv[1]}: {e}")
    except struct.error:
        sys.exit("The recording is damaged")
    except OSError as e:
        sys.exit(str(e))
