"""The service with a simulated SP548E in reach:  python3 fake_strip.py <folder of the app> <log> [number of an effect of its own, or "pieces"]

Everything is real but the Bluetooth link. The log gets one line for each message to the strip: the command and its values.
"""
import sys
from pathlib import Path

app, log = sys.argv[1], Path(sys.argv[2])
sys.path.insert(0, app)
from v4.core import secrets
from v4.devices import power
from v4.devices.network import bluetooth, manage
from v4.service import loop

power.STRIP, power.PLUG = 100, 10 ** 6  # a supply that is large enough


class Link:
    """Its answer has the layout of tests/network_check.py, as one part."""
    overdone = staticmethod(lambda: False)

    def __init__(self, address, characteristic, fast=False):
        self.path, self.answer = "", None

    def send(self, data, sure=True):
        with log.open("a") as file:
            print(*data[1:2], *data[6:], file=file)
        if data[1] == 2:
            now = bytes((1, 6, 0, 1, 0, 0, 1, 1, 1, 200, 255, 9, 8, 7, 0, 0, 4, 10, 1, 16, 0, 255, 0, 0, 0, 255, 0, 0, 0, 0))
            if "pieces" in sys.argv:  # it has the table of 14 pieces, each of so many chips in one color
                now = now[:27] + bytes((14, 150, 9, 8, 7)) + bytes(13 * 4)
            chunks = b"\1" + b"".join(bytes((kind, 0, len(c))) + c for kind, c in ((1, b"\0\x28V3.0.19 \6\3\3\0\1\0\1"), (3, now)))
            self.answer = bytes((0x53, 2, 0, 1, 0, len(chunks))) + chunks

    def receive(self, timeout):
        answer, self.answer = self.answer, None
        return answer

    def close(self):
        pass


bluetooth.Link = Link
bluetooth.seen = lambda *_, **_how: [{"address": "AA:BB:CC:12:34:56", "name": "SP548E", "maker": 20563, "data": bytes((0x63, 0x10))}]
if __name__ == "__main__":
    if secrets.folder().is_relative_to(Path.home()):  # it once added this strip to the real ones of the user
        sys.exit("fake_strip.py needs XDG_CONFIG_HOME in a folder of the test")
    number = manage.add("banlanx", manage.search()["found"][0]["address"])["added"]
    if sys.argv[3:] and sys.argv[3] != "pieces":
        manage.play(number, int(sys.argv[3]))
    loop.run()
