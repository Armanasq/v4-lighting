"""Talking to lights on the local network. Everything that comes back is untrusted.

Answers have a size limit and a deadline, redirects are not followed, and names are only ever shown as text.
"""
import hashlib
import http.client
import ipaddress
import json
import socket
import ssl
import threading
import time

LOCAL = [ipaddress.ip_network(n) for n in
         ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8")]
TROUBLE = (OSError, ValueError, http.client.HTTPException, RecursionError)  # what a bad light can cause


class Refused(ValueError):
    """The light does not accept our key, or needs the user to do something first. The message is shown."""
    pause = None  # seconds until it is worth another try, if that is soon: when finding out costs nothing


class Busy(ValueError):
    """The light asks for fewer messages."""


def local(address):
    """The address as text if it is a plain IPv4 address of a home network, else ValueError."""
    try:
        address = ipaddress.IPv4Address(address)
    except ValueError:
        raise ValueError("Enter an address such as 192.168.1.40") from None
    if not any(address in network for network in LOCAL) or str(address).endswith((".0", ".255")):
        raise ValueError("Only addresses of the local network are allowed, such as 192.168.1.40")
    return str(address)


def text(value, limit=60, default=""):
    """A name from the network, safe to show: printable, one line, limited."""
    if not isinstance(value, str):
        return default
    return " ".join("".join(c if c.isprintable() else " " for c in value[:4 * limit]).split())[:limit].strip() or default


def number(value, low, high, default=None):
    if type(value) in (int, float) and low <= value <= high:
        return value
    if default is None:
        raise ValueError("The light sent a value that makes no sense")
    return default


def part(value, *path, kind=dict):
    """value[path[0]][path[1]]... if it exists and has the right type, else an empty one."""
    for key in path:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, kind) else kind()


def parse(data):
    """JSON from the network."""
    try:
        return json.loads(data)
    except RecursionError:
        raise ValueError("nested too deeply") from None


def udp(address, port, bind=0):
    """A socket that talks to exactly one light. The system drops packets from anyone else."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        if bind:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", bind))
        sock.connect((local(address), port))
        sock.settimeout(.8)
    except BaseException:
        sock.close()
        raise
    return sock


def reachable(address, port, timeout=.8):
    """Seconds a connection takes, which is one round trip. Raises OSError if the light is not there."""
    start = time.monotonic()
    socket.create_connection((local(address), port), timeout).close()
    return time.monotonic() - start


class Shared:
    """One connection that all lights behind the same bridge use, each from its own thread and under `lock`."""
    _all, _guard = {}, threading.Lock()

    def __init__(self):
        self.lock, self.users, self.broken = threading.Lock(), 0, False

    @classmethod
    def join(cls, door, *how):
        with cls._guard:  # ponytail: one lock for all bridges, so one that is off delays the start of others by seconds
            found = cls._all.get(door)
            if not found or found.broken:
                found = cls._all[door] = cls(door, *how)
            found.users += 1
            return found

    def leave(self):
        with self._guard:
            self.users -= 1
            if not self.users:
                self.close()
                for door in [door for door, one in self._all.items() if one is self]:
                    del self._all[door]


class Http:
    """One light's web interface over one kept connection.

    With `tls` the certificate is compared with `pin`, its SHA-256, before anything is sent. These devices sign
    their own certificates, so the first pairing decides which one is right. `seen` is the one it showed, `reply`
    the headers of the last answer.
    """
    def __init__(self, address, port, tls=False, pin=None, headers=None):
        self.address, self.port, self.tls, self.pin, self.seen = local(address), port, tls, pin, None
        self.headers = {"Accept": "application/json", **(headers or {})}
        self.connection, self.reply = None, {}

    def close(self):
        if self.connection:
            self.connection.close()
            self.connection = None

    def connect(self, timeout):
        if self.tls:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname, context.verify_mode = False, ssl.CERT_NONE  # replaced by the pin below
            self.connection = http.client.HTTPSConnection(self.address, self.port, timeout=timeout, context=context)
        else:
            self.connection = http.client.HTTPConnection(self.address, self.port, timeout=timeout)
        self.connection.connect()
        self.connection.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        if self.tls:
            self.seen = hashlib.sha256(self.connection.sock.getpeercert(True)).hexdigest()
            if self.pin and self.seen != self.pin:
                self.close()
                raise Refused("The device shows another certificate than when it was paired. Remove it and pair again")

    def ask(self, method, path, body=None, limit=1 << 18, timeout=1.5):
        """The answer's JSON, or None if it is empty."""
        data = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        headers = {**self.headers, **({"Content-Type": "application/json"} if data else {})}
        fresh = self.connection is None
        while True:
            try:
                return self._ask(method, path, data, headers, limit, timeout)
            except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError):
                self.close()
                if fresh:
                    raise
                fresh = True  # it had closed the idle connection: once more with a new one
            except BaseException:
                self.close()
                raise

    def _ask(self, method, path, data, headers, limit, timeout):
        late = threading.Event()

        def stop():  # a socket's own timeout restarts with every byte, so a slow drip would hold us for ever
            late.set()
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        if self.connection is None:
            self.connect(timeout)
        connection, sock = self.connection, self.connection.sock  # http.client forgets the socket at "Connection: close"
        sock.settimeout(timeout)
        deadline = threading.Timer(2 * timeout, stop)
        deadline.daemon = True
        deadline.start()
        try:
            connection.request(method, path, data, headers)
            response = connection.getresponse()
            self.reply = response.headers
            if response.length is not None and response.length > limit:
                raise ValueError("The answer is too long")
            answer = response.read(limit + 1)
        except (http.client.HTTPException, OSError):
            if late.is_set():
                raise TimeoutError("The light answers too slowly") from None
            raise
        finally:
            deadline.cancel()
        if late.is_set():
            raise TimeoutError("The light answers too slowly")
        if len(answer) > limit:
            raise ValueError("The answer is too long")
        if response.will_close:
            self.close()
        if response.status in (401, 403):
            raise Refused("The light refuses our key. Remove it and pair again")
        if response.status in (429, 503):
            raise Busy("The light is busy")
        if not 200 <= response.status < 300:  # also 3xx: redirects are never followed
            raise ValueError(f"Unexpected answer {response.status}")
        return parse(answer) if answer.strip() else None
