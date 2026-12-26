"""Finding lights: only when the user presses Search, only on the networks this computer is part of.

One question is sent to the whole network in each family's own way; no address or port is ever tried in turn.
Sources: RFC 6762 and 6763 (mDNS) and the documentation named in each family.
"""
import ipaddress
import re
import select
import socket
import struct
import sys
import time

from . import net

MDNS = "224.0.0.251", 5353
VIRTUAL = "docker", "br-", "veth", "virbr", "vmnet", "vboxnet", "lxc", "cni", "tun", "tap", "wg", "tailscale", "zt", "ppp"
# What Windows calls such adapters. One that is only made up is a home network all the same if it has a gateway, such as a Hyper-V switch.
VPN = re.compile(r"vpn|\btap\b|tap-|wintun|wireguard|tailscale|zerotier|anyconnect|fortinet|tunnel|\bppp", re.I)
MADE_UP = re.compile(r"virtual|hyper-v|vmware|virtualbox|bluetooth|loopback|npcap", re.I)
MOST = 200     # lights
PACKETS = 3000


def networks():
    """[(name, own address, network)] of the home networks this computer is in, without VPNs and virtual machines."""
    if sys.platform == "win32":
        try:
            return home(_adapters())
        except OSError:
            return _route()
    import fcntl
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        def ask(number, name):
            return fcntl.ioctl(sock, number, struct.pack("256s", name.encode()[:15]))
        for _, name in socket.if_nameindex():
            try:
                flags = struct.unpack_from("H", ask(0x8913, name), 16)[0]
                if not flags & 1 or flags & 0x18 or name.startswith(VIRTUAL):  # down, loopback or point to point
                    continue
                own, mask = (socket.inet_ntoa(ask(number, name)[20:24]) for number in (0x8915, 0x891B))
                network = ipaddress.ip_network(f"{own}/{mask}", strict=False)
                if net.local(own) and network.prefixlen >= 16:
                    found.append((name, own, network))
            except (OSError, ValueError):
                continue
    return found


def _adapters():
    """[(type, description, address, mask, gateway)] of every address of every adapter, as Windows lists them."""
    import ctypes
    from ctypes import wintypes

    class Address(ctypes.Structure):
        pass

    Address._fields_ = [("next", ctypes.POINTER(Address)), ("address", ctypes.c_char * 16), ("mask", ctypes.c_char * 16),
                        ("context", wintypes.DWORD)]

    class Adapter(ctypes.Structure):  # the start of IP_ADAPTER_INFO, as far as it is read
        pass

    Adapter._fields_ = [("next", ctypes.POINTER(Adapter)), ("combo", wintypes.DWORD), ("name", ctypes.c_char * 260),
                        ("description", ctypes.c_char * 132), ("length", wintypes.UINT), ("mac", ctypes.c_ubyte * 8),
                        ("index", wintypes.DWORD), ("type", wintypes.UINT), ("dhcp", wintypes.UINT), ("current", ctypes.c_void_p),
                        ("addresses", Address), ("gateways", Address)]
    list_them = ctypes.WinDLL("iphlpapi").GetAdaptersInfo
    size = wintypes.ULONG(0)
    list_them(None, ctypes.byref(size))  # says how much room it needs
    room = ctypes.create_string_buffer(max(size.value, 1))
    if list_them(room, ctypes.byref(size)):
        raise OSError("Windows did not list the network adapters")
    found, adapter = [], ctypes.cast(room, ctypes.POINTER(Adapter))
    while adapter:
        one = adapter.contents
        entry = one.addresses
        while entry:
            found.append((one.type, one.description.decode("mbcs", "replace"), entry.address.decode("ascii", "replace"),
                          entry.mask.decode("ascii", "replace"), one.gateways.address.decode("ascii", "replace")))
            entry = entry.next.contents if entry.next else None
        adapter = one.next
    return found


def home(adapters):
    """Of those the home networks, as networks() gives them: on Ethernet or Wi-Fi, with their real size."""
    found = []
    for kind, description, own, mask, gateway in adapters:
        if kind not in (6, 71) or VPN.search(description) or MADE_UP.search(description) and gateway in ("", "0.0.0.0"):
            continue
        try:
            network = ipaddress.ip_network(f"{net.local(own)}/{mask}", strict=False)
        except ValueError:  # not connected, or not a home address
            continue
        if network.prefixlen >= 8:
            found.append((description, own, network))
    return found


def _route():
    """The one network that Windows would send through, taken to be of the usual size."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("192.168.255.254", 9))  # sends nothing, only asks which way it would go
            own = net.local(sock.getsockname()[0])
        except (OSError, ValueError):
            return []
    return [("", own, ipaddress.ip_network(own + "/24", strict=False))]


def question(services):
    """One mDNS packet that asks for all services."""
    return struct.pack(">6H", 0, 0, len(services), 0, 0, 0) + b"".join(
        b"".join(bytes([len(label)]) + label.encode() for label in service.split(".")) + b"\0" + struct.pack(">HH", 12, 1)
        for service in services)


def _name(data, at):
    """(labels, position after the name). Follows compression, but never in circles."""
    labels, after, jumps = [], None, 0
    while True:
        size = data[at]
        if size >= 0xC0:
            after, at, jumps = after or at + 2, (size & 0x3F) << 8 | data[at + 1], jumps + 1
            if jumps > 20:
                raise ValueError("circular name")
            continue
        if size > 63 or len(labels) > 30:
            raise ValueError("wrong name")
        at += 1
        if not size:
            return labels, after or at
        labels.append(data[at:at + size].decode("utf-8", "replace"))
        at += size


def services(data):
    """[{"service", "name", "port", "text", "address"}] announced in one mDNS packet. Raises on garbage."""
    _, flags, asked, *counts = struct.unpack_from(">6H", data)
    if not flags & 0x8000:
        return []
    at = 12
    for _ in range(asked):
        at = _name(data, at)[1] + 4
    found, places, texts, addresses = [], {}, {}, {}
    for _ in range(min(sum(counts), 100)):
        owner, at = _name(data, at)
        kind, _, _, size = struct.unpack_from(">HHIH", data, at)
        at += 10
        if at + size > len(data):
            raise ValueError("cut off")
        owner = tuple(owner)
        if kind == 12:
            found.append((tuple(owner), tuple(_name(data, at)[0])))
        elif kind == 33 and size > 6:
            places[owner] = struct.unpack_from(">H", data, at + 4)[0], tuple(_name(data, at + 6)[0])
        elif kind == 1 and size == 4:
            addresses[owner] = socket.inet_ntoa(data[at:at + 4])
        elif kind == 16:
            texts[owner], position = {}, at
            while position < at + size:
                length = data[position]
                key, _, value = data[position + 1:min(position + 1 + length, at + size)].partition(b"=")
                texts[owner][net.text(key.decode("utf-8", "replace"), 30).lower()] = net.text(value.decode("utf-8", "replace"), 200)
                position += 1 + length
        at += size
    return [{"service": ".".join(service).lower(), "name": net.text(name[0] if name else ""), "text": texts.get(name, {}),
             "port": places.get(name, (0, ()))[0], "address": addresses.get(places.get(name, (0, ()))[1])}
            for service, name in found]


def _socket(own, port, group=None):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if port == MDNS[1] and hasattr(socket, "SO_REUSEPORT"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)  # shared with the system's own service
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(own))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        sock.bind(("" if port else own, port))
        if group:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group) + socket.inet_aton(own))
        return sock
    except BaseException:
        sock.close()
        raise


def search(families, seconds=3.):
    """[{"family", "address", "port", "name", "serial", ...}] of everything that answered."""
    asked, found = {}, {}
    by_service = {module.SERVICE: family for family, module in families.items() if getattr(module, "SERVICE", None)}
    for _, own, network in networks():
        probes = [(None, MDNS, question(sorted(by_service)), MDNS[1], MDNS[0])] if by_service else []
        for family, module in families.items():
            if hasattr(module, "PROBE"):
                group, port, data, answers = module.PROBE
                group = str(network.broadcast_address) if group == "broadcast" else group
                probes.append((family, (group, port), data, answers, None))
        for family, goal, data, answers, group in probes:
            for port in {answers, 0} if group else (answers,):  # without the mDNS port, answers come directly
                try:
                    asked[_socket(own, port, group if port else None)] = family, goal, data, network, own
                    break
                except OSError:
                    continue
    end, again, packets = time.monotonic() + seconds, [0., 1.], 0
    start = end - seconds
    try:
        while (now := time.monotonic()) < end and len(found) < MOST and packets < PACKETS:
            if again and now - start >= again[0]:
                again.pop(0)
                for sock, (_, goal, data, *_) in asked.items():
                    try:
                        sock.sendto(data, goal)
                    except OSError:
                        pass
            wait = min(end, start + again[0] if again else end) - now
            for sock in select.select(list(asked), [], [], max(0., wait))[0] if asked else (time.sleep(wait), ())[1]:
                packets += 1
                family, _, _, network, own = asked[sock]
                try:
                    data, (source, _) = sock.recvfrom(9000)
                    if source == own or ipaddress.ip_address(source) not in network:
                        continue
                    for item in _read(families, by_service, family, data, source, network):
                        found.setdefault((item["family"], item["address"], item["port"]), item)
                except (OSError, ValueError, IndexError, struct.error):
                    continue
    finally:
        for sock in asked:
            sock.close()
    return list(found.values())


def _read(families, by_service, family, data, source, network):
    if family:
        item = families[family].heard(data)
        items = [(family, item, source, families[family].PORT)] if item else []
    else:
        items = []
        for service in services(data):
            family = by_service.get(service["service"])
            if family:
                named = service["address"]
                address = named if named and ipaddress.ip_address(named) in network else source
                items.append((family, families[family].found(service), address, service["port"] or families[family].PORT))
    for family, item, address, port in items:
        yield {"port": port, **item, "family": family, "address": net.local(address)}
