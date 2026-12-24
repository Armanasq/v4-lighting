"""Trial of Qt Quick 3D for the room: does this computer draw, pick, drag and light it fast enough?

Run it with a Python that has PySide6 with its Addons, on the screen it finds. `soft` as argument: drawn by the
processor, where only the speed that is asked for differs.

  picture   the renderer and Qt are named, and the texture's red, green and blue faces come out as red, green and blue
            at places that a projection worked out here, without Qt, gives (within 6 of 255)
  pick      a click on the middle of the visible top of each of the 30 boxes finds that box, unless this file's own
            line-against-box sum says that another one is in front
  drag      a box that is dragged by (417, -266) mm lands on the 50 mm grid point that is worked out by hand
  camera    orbit, zoom and pan change the camera by the amounts asked for
  light     of 30 new textures in a second at least 28 are seen in different pictures
  speed     at 2880 x 1800 with antialiasing, tone mapping and glow, the camera turning: at least 55 pictures a second
            and 95 of 100 come within 25 ms (drawn by the processor: 8 a second at 1440 x 900)
            If it fails, look at `control`: the same for a window with nearly nothing in it. Where that one is late too,
            the computer is busy with other things and the check says nothing about 3D; it stays failed until it is run
            again on a quiet computer.
  load      at most half of one processor core for all of it (not asked for when the processor draws)
"""
import math
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QSize, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QWheelEvent
from PySide6.QtQuick import QQuickView, QSGRendererInterface
from PySide6.QtQuick3D import QQuick3DTextureData
from PySide6.QtTest import QTest

SOFT = "soft" in sys.argv
HERE = Path(__file__).parent / "support"
failed = []


def check(name, good, said):
    print(f"{'PASS' if good else 'FAIL'}  {name:9} {said}", flush=True)
    failed.extend([] if good else [name])


class Light(QQuick3DTextureData):
    def __init__(self):
        super().__init__()
        self.setSize(QSize(128, 128))
        self.setFormat(QQuick3DTextureData.Format.RGBA16F)
        self.cells = np.ones((128, 128, 4), np.float16)
        self.send()

    def face(self, number, side, color):
        row, column = divmod(number * 6 + side, 16)
        self.cells[row * 8:row * 8 + 8, column * 8:column * 8 + 8, :3] = color

    def send(self):
        self.setTextureData(self.cells.tobytes())
        self.update()


app = QGuiApplication([sys.argv[0]])
view, light = QQuickView(), Light()
context = view.rootContext()
context.setContextProperty("lightData", light)
context.setContextProperty("glowing", False)
view.setResizeMode(QQuickView.SizeRootObjectToView)
start = time.perf_counter()
view.setSource(QUrl.fromLocalFile(str(HERE / "space.qml")))
if view.errors():
    sys.exit("\n".join(e.toString() for e in view.errors()))
view.show()
swaps = []
view.frameSwapped.connect(lambda: swaps.append(time.perf_counter()))  # queued: Python in Qt's drawing thread would lock up
while not swaps and time.perf_counter() - start < 30:
    app.processEvents()
first = time.perf_counter() - start
QTest.qWait(500)
root = view.rootObject()


def camera():
    """Eye and axes (right, up, back) of the camera, worked out here."""
    yaw, tilt = math.radians(root.property("yaw")), math.radians(root.property("tilt"))
    right = np.array([math.cos(yaw), 0, -math.sin(yaw)])
    back = np.array([math.sin(yaw) * math.cos(tilt), -math.sin(tilt), math.cos(yaw) * math.cos(tilt)])
    m = root.property("middle")
    return np.array([m.x(), m.y(), m.z()]) + back * root.property("away"), (right, np.cross(back, right), back)


def seen(point):
    """Where a point of the room is in the window."""
    eye, (right, up, back) = camera()
    way = np.asarray(point, float) - eye
    k = view.height() / 2 / math.tan(math.radians(20)) / -(way @ back)
    return float(view.width() / 2 + way @ right * k), float(view.height() / 2 - way @ up * k)


def box(i):
    size = np.array([250 + i % 3 * 50, 200 + i % 5 * 100, 250.])
    return np.array([-1500 + i % 6 * 600, size[1] / 2, -1200 + i // 6 * 600]), size


def front(point):
    """The box that the line from the eye to this point meets first."""
    eye, _ = camera()
    way, best = point - eye, (9e9, None)
    for i in range(30):
        center, size = box(i)
        a, b = (center - size / 2 - eye) / way, (center + size / 2 - eye) / way
        near, far = np.minimum(a, b).max(), np.maximum(a, b).min()
        if near <= far:
            best = min(best, (near, i))
    return best[1]


# The picture. Unshaded and without tone mapping the colors of the texture come out as sRGB of the linear values.
for number, side, color in ((30, 2, (1, 0, 0)), (31, 4, (0, 1, 0)), (32, 0, (0, 0, 1))):
    light.face(number, side, color)
light.send()
QTest.qWait(300)
picture, scale = view.grabWindow(), view.devicePixelRatio()
found = [picture.pixelColor(*(round(v * scale) for v in seen(p))).getRgb()[:3] for p in ((1900, 0, 1600), (1500, 2300, -1750), (-2000, 2300, 1500))]
kind = view.rendererInterface().graphicsApi()
wrong = np.abs(np.array(found) - np.array([(255, 0, 0), (0, 255, 0), (0, 0, 255)])).max()
check("picture", wrong <= 6 and kind != QSGRendererInterface.Software, f"floor {found[0]}, back {found[1]}, left {found[2]}, "
      f"{kind.name}, first picture after {first:.2f} s")
if os.environ.get("V4_SHOTS"):
    picture.save(os.environ["V4_SHOTS"] + "/space.png")

tops = [box(i)[0] + [0, box(i)[1][1] / 2 - .01, 0] for i in range(30)]
picks = [(front(p), root.pick(*seen(p))) for p in tops]
check("pick", all(a == b for a, b in picks) and sum(a == i for i, (a, _) in enumerate(picks)) >= 20,
      f"{sum(a == b for a, b in picks)} of 30 as worked out, {sum(a == i for i, (a, _) in enumerate(picks))} not hidden")

i = next(i for i in range(12, 30) if picks[i][0] == i)
goal = tops[i] + [417, 0, -266]
QTest.mousePress(view, Qt.LeftButton, Qt.NoModifier, QPointF(*seen(tops[i])).toPoint())
for part in (.3, .6, 1, 1):
    QTest.mouseMove(view, QPointF(*seen(tops[i] + (goal - tops[i]) * part)).toPoint(), 20)
QTest.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, QPointF(*seen(goal)).toPoint())
want = np.round((box(i)[0] + [417, 0, -266]) / 50) * 50
now = root.spot(i)
check("drag", (now.x(), now.z()) == (want[0], want[2]), f"to {now.x():.0f}, {now.z():.0f} mm, worked out {want[0]:.0f}, {want[2]:.0f}")

EMPTY = QPoint(40, 40)  # no box is there
before = [root.property(p) for p in ("yaw", "tilt", "away", "middle")]
QTest.mousePress(view, Qt.LeftButton, Qt.NoModifier, EMPTY)
QTest.mouseMove(view, EMPTY + QPoint(100, 50), 20)
QTest.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, EMPTY + QPoint(100, 50))
turned = root.property("yaw") - before[0], root.property("tilt") - before[1]
app.sendEvent(view, QWheelEvent(QPointF(700, 400), QPointF(700, 400), QPoint(), QPoint(0, 120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
closer = root.property("away") / before[2]
m = root.property("middle")
goes = seen((m.x(), m.y(), m.z()))
QTest.mousePress(view, Qt.MiddleButton, Qt.NoModifier, QPoint(700, 400))
QTest.mouseMove(view, QPoint(760, 370), 20)
QTest.mouseRelease(view, Qt.MiddleButton, Qt.NoModifier, QPoint(760, 370))
went = np.array(seen((m.x(), m.y(), m.z()))) - goes
check("camera", np.allclose(turned, (-30, -15), atol=.01) and abs(closer - .999 ** 120) < 1e-3 and np.abs(went - (60, -30)).max() < 3,
      f"turned {turned[0]:.1f}, {turned[1]:.1f} degrees, distance times {closer:.3f}, moved {went[0]:.0f}, {went[1]:.0f} points")
for name, value in zip(("yaw", "tilt", "away", "middle"), before):
    root.setProperty(name, value)

# Light: every texture has another grey; the floor's corner is read in pictures taken as they come
shown = set()
if not SOFT:
    view.resize(400, 250)
    QTest.qWait(300)
begin = time.perf_counter()
for n in range(30):
    light.cells[..., :3] = (n + 1) / 31
    light.send()
    shown.add(view.grabWindow().pixelColor(*(round(v * scale) for v in seen((1900, 0, 1600)))).red())
    while time.perf_counter() - begin < (n + 1) / 30:
        app.processEvents()
check("light", len(shown) >= 28, f"{len(shown)} of 30 textures seen in {time.perf_counter() - begin:.2f} s")


def busy():
    """Seconds that the processor and the graphics card worked for this process."""
    card, clients = 0, set()
    for one in Path("/proc/self/fdinfo").iterdir():
        try:
            text = one.read_text()
        except OSError:
            continue
        client = re.search(r"drm-client-id:\s*(\d+)", text)
        if client and client[1] not in clients:
            clients.add(client[1])
            card += sum(int(v) for v in re.findall(r"drm-engine-render:\s*(\d+)", text)) / 1e9
    return time.process_time(), card


context.setContextProperty("glowing", True)
view.resize(*((1440, 900) if SOFT else (round(2880 / scale), round(1800 / scale))))
QTest.qWait(1000)
wide = QSize(view.width() * scale, view.height() * scale)
work, begin, sent = busy(), time.perf_counter(), 0
swaps.clear()
while time.perf_counter() - begin < 6:
    now = time.perf_counter() - begin
    if now * 30 > sent:
        sent += 1
        phase = np.linspace(0, 6, 128, dtype=np.float32) + now * 3
        light.cells[..., 0], light.cells[..., 1], light.cells[..., 2] = (np.sin(phase + k * 2) * .8 + .9 for k in range(3))
        light.send()
    root.setProperty("yaw", 35 + 20 * math.sin(now))
    app.processEvents()
    time.sleep(.001)
work = [(b - a) / (time.perf_counter() - begin) for a, b in zip(work, busy())]
gaps = np.diff(swaps) * 1000
rate, slow = len(gaps) / 6, np.percentile(gaps, 95)
if os.environ.get("V4_SHOTS"):
    view.grabWindow().save(os.environ["V4_SHOTS"] + "/space-lit.png")
check("speed", rate >= (8 if SOFT else 55) and (SOFT or slow <= 25), f"{rate:.1f} pictures a second at {wide.width()} x {wide.height()}, "
      f"middle {np.median(gaps):.1f} ms, 95 of 100 within {slow:.1f} ms, {sent / 6:.0f} textures a second")
check("load", SOFT or work[0] <= .5, f"{work[0]:.0%} of one processor core, {work[1]:.0%} of the graphics card, {work[1] / max(rate, 1) * 1000:.1f} ms a picture")
control, swaps = QQuickView(), []
control.setResizeMode(QQuickView.SizeRootObjectToView)
control.setSource(QUrl.fromLocalFile(str(HERE / "plain.qml")))
control.frameSwapped.connect(lambda: swaps.append(time.perf_counter()))
control.resize(view.size())
view.hide()
control.show()
QTest.qWait(1000)
swaps.clear()
QTest.qWait(3000)
idle = np.diff(swaps) * 1000
print(f"      control   {len(idle) / 3:.1f} pictures a second, 95 of 100 within {np.percentile(idle, 95):.1f} ms; "
      f"{os.getloadavg()[0]:.0f} programs want one of {os.cpu_count()} cores")
control.setSource(QUrl())
print("Trial of the 3D room:", "FAIL in " + ", ".join(failed) if failed else "PASS")
view.setSource(QUrl())
sys.exit(bool(failed))
