"""Windows BLE transport for the existing Bluetooth light protocols."""
import asyncio
import queue
import threading
import time
from concurrent.futures import TimeoutError as FutureTimeout

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

from . import bluetooth

_runtime = None
_start = threading.Lock()
CACHE = 2.0


class Runtime:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, name="V4 Bluetooth", daemon=True)
        self.thread.start()
        self.scan = None
        self.found = {}
        self.scanned = float("-inf")

    def wait(self, coroutine, timeout):
        future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        try:
            return future.result(timeout)
        except FutureTimeout as error:
            future.cancel()
            raise TimeoutError("Bluetooth: timed out") from error
        except BleakError as error:
            if "powered off" in str(error).lower() or "disabled" in str(error).lower():
                raise OSError("Bluetooth is off") from error
            raise OSError("Bluetooth: Windows could not complete the request") from error

    async def devices(self, seconds):
        if time.monotonic() - self.scanned >= CACHE:
            if self.scan is None or self.scan.done():
                self.scan = asyncio.create_task(self._scan(seconds))
            await asyncio.shield(self.scan)
        return self.found

    async def _scan(self, seconds):
        found = await BleakScanner.discover(timeout=max(.5, seconds), return_adv=True)
        self.found = {address.upper(): pair for address, pair in found.items()}
        self.scanned = time.monotonic()


def runtime():
    global _runtime
    with _start:
        if _runtime is None:
            _runtime = Runtime()
        return _runtime


def seen(seconds=0., until=None, silent=False, asked=True):
    """Return one entry for each manufacturer payload, as the Linux driver does."""
    rt = runtime()
    try:
        devices = rt.wait(rt.devices(seconds), max(1., seconds) + 10)
    except OSError:
        if silent:
            return []
        raise
    entries = []
    for address, (device, advertisement) in devices.items():
        name = advertisement.local_name or device.name or ""
        content = advertisement.manufacturer_data or {None: b""}
        entries.extend(dict(address=address, name=name, maker=maker, data=bytes(data))
                       for maker, data in content.items())
    return entries


class Link:
    def __init__(self, address, characteristic, listen=5., notes=True, fast=False):
        if not bluetooth.ADDRESS.fullmatch(address):
            raise ValueError("This is not a Bluetooth address")
        self.rt = runtime()
        self.client = None
        self.handle = None
        self.notifications = queue.Queue(maxsize=256)
        self.rt.wait(self._connect(address, bluetooth.UUID.format(characteristic), listen, notes), listen + 19)

    async def _connect(self, address, uuid, listen, notes):
        previous = self.rt.found.get(address)
        device = previous[0] if previous else await BleakScanner.find_device_by_address(address, timeout=listen)
        if device is None:
            raise OSError("Bluetooth: not in range")
        client = BleakClient(device, timeout=12, winrt={"use_cached_services": False})
        try:
            await client.connect()
            self.characteristic = client.services.get_characteristic(uuid)
            if self.characteristic is None:
                raise bluetooth.Foreign("Bluetooth: another kind of device")
            self.handle = self.characteristic.handle
            if notes:
                await client.start_notify(self.characteristic, self._notified)
        except BaseException:
            try:
                await client.disconnect()
            except (OSError, BleakError):
                pass
            raise
        self.client = client

    def _notified(self, characteristic, data):
        if not self.notifications.full():
            self.notifications.put_nowait(bytes(data))

    def check(self):
        if self.client is None or not self.client.is_connected:
            raise OSError("Bluetooth: connection ended")

    def send(self, data, sure=True):
        self.check()
        char = self.characteristic
        response = sure or "write-without-response" not in char.properties or len(data) > char.max_write_without_response_size
        if response and "write" not in char.properties:
            if len(data) > char.max_write_without_response_size or "write-without-response" not in char.properties:
                raise OSError("Bluetooth: the controller cannot accept a message this long")
            response = False
        self.rt.wait(self.client.write_gatt_char(char, data, response=response), 4)

    def receive(self, timeout):
        try:
            return self.notifications.get(timeout=max(0., timeout))
        except queue.Empty:
            self.check()
            return None

    def overdone(self):
        return False

    def close(self):
        client, self.client = self.client, None
        if client is not None:
            try:
                self.rt.wait(client.disconnect(), 3)
            except OSError:
                pass
