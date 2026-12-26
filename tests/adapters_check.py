"""A search for network lights goes to every home network that Windows is part of, at its real size, and to no VPN or
made-up network. Nothing is sent.

    python tests/adapters_check.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.devices.network import discovery  # noqa: E402

ADAPTERS = [  # type, description, address, mask, gateway
    (6, "Realtek PCIe 2.5GbE Family Controller", "192.168.1.20", "255.255.255.0", "192.168.1.1"),
    (71, "Intel(R) Wi-Fi 6E AX211 160MHz", "10.20.30.40", "255.255.252.0", "10.20.28.1"),
    (6, "Realtek USB GbE", "192.168.50.2", "255.255.255.0", "0.0.0.0"),       # a cable straight to a lamp
    (71, "Intel(R) Wi-Fi 6E AX211 160MHz #2", "0.0.0.0", "0.0.0.0", "0.0.0.0"),  # not connected
    (6, "Hyper-V Virtual Ethernet Adapter", "172.20.0.1", "255.255.240.0", "0.0.0.0"),     # only inside this computer
    (6, "Hyper-V Virtual Ethernet Adapter #2", "192.168.2.7", "255.255.255.0", "192.168.2.1"),  # a switch to the real network
    (6, "VMware Virtual Ethernet Adapter for VMnet8", "192.168.80.1", "255.255.255.0", "0.0.0.0"),
    (6, "VirtualBox Host-Only Ethernet Adapter", "192.168.56.1", "255.255.255.0", ""),
    (6, "TAP-Windows Adapter V9", "10.8.0.2", "255.255.255.0", "10.8.0.1"),
    (53, "WireGuard Tunnel", "10.9.0.2", "255.255.255.0", "0.0.0.0"),
    (6, "Fortinet Virtual Ethernet Adapter (NDIS 6.30)", "10.10.0.2", "255.255.255.0", "10.10.0.1"),
    (23, "PPP connection", "10.11.0.2", "255.255.255.255", "10.11.0.1"),
    (6, "Public address", "203.0.113.9", "255.255.255.0", "203.0.113.1"),
]
found = [(own, str(network)) for _, own, network in discovery.home(ADAPTERS)]
assert found == [("192.168.1.20", "192.168.1.0/24"), ("10.20.30.40", "10.20.28.0/22"), ("192.168.50.2", "192.168.50.0/24"),
                 ("192.168.2.7", "192.168.2.0/24")], found
if sys.platform == "win32":  # the list of this computer is only read
    assert all(len(entry) == 5 and all(isinstance(part, str) for part in entry[1:]) for entry in discovery._adapters())
print("PASS adapters")
