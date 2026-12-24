"""The client side of a WebSocket (RFC 6455) for text messages, which Python's library lacks. Not for several threads at once."""
import base64
import hashlib
import os
import struct
import time

from . import net

TEXT, CLOSE, PING, PONG = 1, 8, 9, 10


class WebSocket:
    def __init__(self, address, port, path, tls=False, pin=None, limit=16 << 20):
        web = net.Http(address, port, tls, pin)
        web.connect(3)
        self.sock, self.seen, self.limit = web.connection.sock, web.seen, limit
        self.arrived, self.parts = bytearray(), None
        try:
            key = base64.b64encode(os.urandom(16)).decode()
            self.sock.sendall((f"GET {path} HTTP/1.1\r\nHost: {address}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            end = time.monotonic() + 3
            while b"\r\n\r\n" not in self.arrived:
                if len(self.arrived) > 1 << 14 or not self._more(end):
                    raise ValueError("The answer makes no sense")
            head, _, rest = bytes(self.arrived).partition(b"\r\n\r\n")
            self.arrived = bytearray(rest)
            first, *lines = head.decode("latin-1").split("\r\n")
            headers = {name.strip().lower(): value.strip() for name, _, value in (line.partition(":") for line in lines)}
            proof = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
            if first.split()[1:2] != ["101"] or headers.get("sec-websocket-accept") != proof:
                raise ValueError("There is no WebSocket at this address")
        except BaseException:
            self.close()
            raise

    def _more(self, end):
        """Wait for more bytes until `end`. False if there are none."""
        self.sock.settimeout(max(.001, end - time.monotonic()))
        try:
            data = self.sock.recv(1 << 16)
        except TimeoutError:
            return False
        if not data:
            raise ConnectionError("The connection was closed")
        self.arrived += data
        return True

    def _frame(self):
        """(kind, last, content) of the next whole frame, or None."""
        data = self.arrived
        if len(data) < 2:
            return None
        size, start = data[1], 2  # a server never masks, so the top bit is 0
        if size > 127 or data[0] & 0x70:
            raise ValueError("The answer makes no sense")
        if size > 125:
            start = 4 if size == 126 else 10
            if len(data) < start:
                return None
            size = int.from_bytes(data[2:start], "big")
        if size + sum(map(len, self.parts or ())) > self.limit:
            raise ValueError("The answer is too long")
        if len(data) < start + size:
            return None
        found = data[0] & 15, bool(data[0] & 128), bytes(data[start:start + size])
        del data[:start + size]
        return found

    def receive(self, timeout):
        """The next message, or None if none is complete after `timeout` seconds."""
        end, late = time.monotonic() + timeout, False
        while True:
            frame = self._frame()
            if frame is None:
                if late:
                    return None
                late = not self._more(end) or time.monotonic() >= end
                continue
            kind, last, content = frame
            if kind == PING:
                self._send(PONG, content[:125])
            elif kind == CLOSE:
                raise ConnectionError("The connection was closed")
            elif kind in (0, TEXT) and (kind == 0) == (self.parts is not None):
                self.parts = [*(self.parts or ()), content]
                if last:
                    whole, self.parts = b"".join(self.parts), None
                    return whole.decode()
            elif kind != PONG:
                raise ValueError("The answer makes no sense")

    def send(self, message):
        self._send(TEXT, message.encode())

    def _send(self, kind, content):
        size, mask = len(content), os.urandom(4)
        head = bytes((128 | kind, 128 | (size if size < 126 else 126))) + (struct.pack(">H", size) if size > 125 else b"")
        if size > 0xFFFF:
            raise ValueError("This message is too long")
        self.sock.settimeout(3)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(content)))

    def close(self):
        self.sock.close()
