"""Pretended lights for tests/network_check.py. They run in containers on a private network.

    fake_lights.py wled LEDS [NAME] [WIDTHxHEIGHT] [0 to ignore live colors] | hostile

wled runs WLED's own receiver (wled_receiver.cpp) and answers /json/info with the sample of WLED's documentation.
hostile answers everything with garbage. What happened is read from http://ADDRESS:8099/events as
[[seconds, ...], ...], in the clock that all containers share.
"""
import json
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

OWN = socket.gethostbyname(socket.gethostname())
events, flags = [], {}


def event(*values):
    events.append([time.monotonic(), *values])


def serve(port, handle):
    """handle(method, path, body, headers) -> (status, object or bytes)"""
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def answer(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            status, value = handle(self.command, self.path, body, self.headers)
            data = value if isinstance(value, bytes) else b"" if value is None else json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        do_GET = do_PUT = do_POST = do_DELETE = answer

        def log_message(self, *_):
            pass
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()


def control(method, path, body, headers):
    if path == "/clear":
        events.clear()
    elif path.startswith("/set/"):
        name, _, value = path[5:].partition("=")
        flags[name] = value
    return 200, events


def announce(service, port, text):
    from zeroconf import ServiceInfo, Zeroconf
    info = ServiceInfo(service, f"{socket.gethostname()}.{service}", port, addresses=[socket.inet_aton(OWN)], properties=text,
                       server=f"{socket.gethostname()}.local.")
    Zeroconf(interfaces=[OWN]).register_service(info)


def udp(port, group=None):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", port))
    if group:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group) + socket.inet_aton(OWN))
    return sock


def wled(count, name="Desk strip", matrix="", receive="1"):
    pages = re.findall(r"```json\n(.*?)```", Path("/wled/json-api.md").read_text(), re.S)
    info = json.loads(pages[0])["info"]
    info["leds"]["count"], info["name"] = int(count), name
    info["mac"] = "".join(f"{int(b):02x}" for b in OWN.split(".")) + "beef"
    if matrix:
        info["leds"]["matrix"] = dict(zip("wh", map(int, matrix.split("x"))))

    def web(method, path, body, headers):
        event("web", method, path, body.decode())
        info["live"] = bool(flags.get("live"))
        info["leds"]["count"] = int(flags.get("count", count))
        return (200, info) if path == "/json/info" else (404, None)
    serve(80, web)
    announce("_wled._tcp.local.", 80, {"mac": info["mac"]})
    receiver = subprocess.Popen(["/wled/wled", count, "1", receive], stdout=subprocess.PIPE, text=True)
    for line in receiver.stdout:
        event(*line.split())
        flags["live"] = line.startswith("show")


def hostile():
    """Every kind of wrong answer, one per port, and garbage to everyone who searches."""
    def hear(sock):
        try:
            event("heard", sock.recv(4096).decode("latin-1"))
        except TimeoutError:
            pass

    def drip(sock):
        hear(sock)
        sock.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 5000\r\n\r\n")
        while True:
            time.sleep(.3)
            sock.sendall(b" ")

    def reply(data):
        def run(sock):
            hear(sock)
            sock.sendall(data)
            sock.settimeout(.2)
            hear(sock)
        return run

    def page(body, extra=b""):
        return b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n%s\r\n%s" % (len(body), extra, body)

    def endless(sock):
        hear(sock)
        sock.sendall(b"HTTP/1.1 200 OK\r\n\r\n")
        while True:
            sock.sendall(b"9" * 65536)
    ports = {7001: drip, 7002: endless, 7003: reply(b"HTTP/1.1 200 OK\r\nContent-Length: 99999999999\r\n\r\n{}"),
             7004: reply(f"HTTP/1.1 302 Found\r\nLocation: http://{OWN}:7009/json/info\r\nContent-Length: 0\r\n\r\n".encode()),
             7005: reply(page(b"[" * 60000)), 7006: reply(os.urandom(5000)),
             7007: reply(page(b'{"mac":"aabbccddeeff","leds":{"count":1e99}}')),
             7008: reply(page(b'{"mac":{"a":1},"leds":[1,2],"name":7}')), 7009: lambda sock: event("followed"),
             7010: reply(page(b'{"mac":"aabbccddeeff","name":"\\u202e; rm -rf ~ \\u0000\\n<b>$(id)</b>' + b"A" * 500 + b'","leds":{"count":5}}'))}

    def listen(port, run):
        def one(sock):
            with sock:
                try:
                    run(sock)
                except OSError:
                    pass
        with socket.create_server(("", port)) as server:
            while True:
                threading.Thread(target=one, args=(server.accept()[0],), daemon=True).start()
    for port, run in ports.items():
        threading.Thread(target=listen, args=(port, run), daemon=True).start()

    def shout(port, group):
        sock = udp(port, group)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(OWN))
        circle = struct.pack(">6H", 0, 0x8400, 0, 1, 0, 0) + b"\xc0\x0c" + struct.pack(">HHIH", 12, 1, 9, 2) + b"\xc0\x0c"
        while True:
            _, (source, _) = sock.recvfrom(9000)
            if source == OWN:
                continue
            for data in (os.urandom(700), circle, struct.pack(">6H", 0, 0x8400, 0, 65535, 65535, 65535) + b"\0" * 40, b"{", b"[" * 5000):
                sock.sendto(data, (group, port))
    shout(5353, "224.0.0.251")


if __name__ == "__main__":
    serve(8099, control)
    {f.__name__: f for f in (wled, hostile)}[sys.argv[1]](*sys.argv[2:])
