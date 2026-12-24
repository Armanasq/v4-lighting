"""What a search may send, for the checks that record it. One file for each family in tests/searches/:

    {"service": "_wled._tcp.local", "source": "..."}                               a name that it asks for by mDNS
    {"to": "broadcast", "port": 5555, "hex": "01646973...", "source": "..."}       a question of its own, byte for byte, to the broadcast
                                                                                   address of the network or to a group. Both may be in one file
Written from the makers' documents and not from the drivers, so the two can disagree.
"""
import collections
import json
import struct
from pathlib import Path

TIMES = 2  # each question is sent twice in a search, against loss
GROUPS = "224.0.0.251", "239.255.255.250"


def allowed(broadcast):
    """{(address, port, bytes)} of one search."""
    known = [json.loads(path.read_text()) for path in sorted((Path(__file__).parents[1] / "searches").glob("*.json"))]
    names = sorted(one["service"] for one in known if "service" in one)
    mdns = struct.pack(">6H", 0, 0, len(names), 0, 0, 0) + b"".join(  # RFC 1035, 4.1: header, then name, type PTR and class IN of each question
        b"".join(bytes([len(part)]) + part.encode() for part in name.split(".")) + b"\0\0\x0c\0\x01" for name in names)
    asked = {("224.0.0.251", 5353, mdns)}
    for one in known:
        if "to" in one:
            asked.add((broadcast if one["to"] == "broadcast" else one["to"], one["port"], bytes.fromhex(one["hex"])))
    assert all(to in (*GROUPS, broadcast) for to, _, _ in asked), "only these groups and the broadcast address"
    return asked


def wrong(packets, broadcast, pressed=1):
    """What is not as it should be in Recorder.last, after Search was pressed so many times."""
    seen = collections.Counter(packet for packet in packets if packet != ("224.0.0.22", "IGMP", b""))  # the system tells that it listens to a group
    want = {packet: TIMES * pressed for packet in allowed(broadcast)} if pressed else {}
    return [f"{seen[packet]} instead of {want.get(packet, 0)} to {packet[0]} port {packet[1]}: {packet[2][:60]}"
            for packet in {**want, **seen} if seen[packet] != want.get(packet, 0)]
