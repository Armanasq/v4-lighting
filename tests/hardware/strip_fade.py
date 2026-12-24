"""Fades a real SP548E eight times at 30 colors a second. PASS if it reports each last color exactly, with mode, power, speed and brightness\nas they were: no two messages mixed. Close V4 Lighting first:  /usr/bin/python3 tests/hardware/strip_fade.py  (from the folder of the app)"""
import colorsys, sys, time
sys.path.insert(0, "."); sys.dont_write_bytecode = True
from v4.devices.network import banlanx as b, store
c = b.Controller(store.lights()[0]["address"]); c.state(); c.send(b.MODE, b.SOLID, 1); good = 0
for run in range(8):
    start, n, slow = time.monotonic(), 0, 0
    while (now := time.monotonic() - start) < 4:
        color = [round(255 * v) for v in colorsys.hsv_to_rgb((run * .3 + now / 5) % 1, 1, 1)]
        t = time.monotonic(); c.send(b.COLOR, *color, 255, sure=False); n += 1; slow = max(slow, time.monotonic() - t); time.sleep(max(0, start + n / 30 - time.monotonic()))
    s = c.state(); ok = (s["color"], s["mode"], s["power"], s["speed"], s["brightness"]) == (color, 1, 1, 5, 255) and n / 4 >= 28; good += ok
    print("PASS" if ok else "FAIL", f"{n / 4:.1f} a second, slowest send {slow * 1000:.0f} ms, last {color} reported {s['color']}", flush=True)
print("safe:", "PASS" if good == 8 else "FAIL", good, "of 8"); c.close()
