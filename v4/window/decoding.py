"""Makes the small picture of core/pictures.py from a PNG, JPEG, GIF or SVG file, as a process of its own: python -m v4.window.decoding

It reads {"file": path} and writes what pictures.pack() makes, or {"error": a sentence for the user}. The file may be damaged or made to do harm, so
only this process opens it, with little memory and time, and if it ends badly the window goes on.
"""
import base64
import binascii
import json
import math
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.parsers import expat

import numpy as np

from ..core import ipc, pictures, settings

BYTES, SVG_BYTES = 40_000_000, 5_000_000
PIXELS = 40_000_000       # of one picture. JPEG comes in smaller at once, so it may have
JPEG_PIXELS = 250_000_000
MEMORY = 2_000_000_000    # bytes of addresses for this process, where the system can limit it
TIME, WAIT = 12, 40       # seconds of work, where the system can limit it, and until it is stopped in any case: a busy computer needs some to begin at all
ELEMENTS, DEPTH = 50_000, 200   # of an SVG
ODD = 50                  # times as long as it is wide, at most
KINDS = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpeg", b"GIF87a": "gif", b"GIF89a": "gif"}
NOT_OURS = "This is not a PNG, JPEG, GIF or SVG picture."
ET.register_namespace("", "http://www.w3.org/2000/svg")  # else what is written again has names that Qt doesn't know
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
DAMAGED = "This picture is damaged, or it is not what its name says."
LARGE = "This picture is too large. Save it smaller and choose it again."
SLOW = "This picture takes too long to read. Save it in a simpler form and choose it again."


class Refused(ValueError):
    """With the sentence for the user."""


def kind_of(data):
    return next((kind for mark, kind in KINDS.items() if data.startswith(mark)), "")


# In the window

def ask(path):
    """What pack() made of this file. Raises Refused. Takes up to WAIT seconds, so not in the thread that draws."""
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    try:
        done = subprocess.run(ipc.helper("v4.window.decoding"), input=json.dumps({"file": str(path)}).encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              cwd=settings.FOLDER, timeout=WAIT, **options)
    except subprocess.TimeoutExpired:
        raise Refused(SLOW) from None
    except OSError:
        raise Refused("The picture could not be read. Try again.") from None
    if done.returncode in (-9, -24):  # SIGKILL or SIGXCPU: it was at work for TIME
        raise Refused(SLOW)
    if done.stdout.startswith(b"{"):
        raise Refused(json.loads(done.stdout)["error"])
    try:
        pictures.unpack(done.stdout)
    except ValueError:  # it ended before it was through
        raise Refused(DAMAGED) from None
    return done.stdout


# In the process

def contained(data):
    """An SVG without all that lies outside of it: addresses and files that it names are taken out. Raises Refused for one that defines
    entities, with which a small file can grow without end."""
    count = [0, 0]

    def begin(*_):
        count[0] += 1
        count[1] += 1
        if count[0] > ELEMENTS or count[1] > DEPTH:
            raise Refused(LARGE)

    def end(*_):
        count[1] -= 1

    def entity(*_):
        raise Refused("This SVG defines parts of its own language, which is not safe to open. Save it as a plain SVG and choose it again.")
    reader = expat.ParserCreate()
    reader.StartElementHandler, reader.EndElementHandler, reader.EntityDeclHandler = begin, end, entity
    try:
        reader.Parse(data, True)
        root = ET.fromstring(data)
    except (expat.ExpatError, ET.ParseError, ValueError, LookupError) as error:
        raise error if isinstance(error, Refused) else Refused(DAMAGED) from None
    if root.tag.rpartition("}")[2] != "svg":
        raise Refused(NOT_OURS)

    def inside(text):
        text = re.sub(r"@import[^;]*;?", "", text)
        return re.sub(r"url\(\s*(['\"]?)(?!\s*['\"]?#)[^)]*\)", "none", text)
    for element in root.iter():
        for key, value in list(element.attrib.items()):
            if key.rpartition("}")[2] in ("href", "src"):
                if not value.strip().startswith("#") and not _own(value):
                    del element.attrib[key]
            elif "url" in value or "@" in value:
                element.set(key, inside(value))
        if element.tag.rpartition("}")[2] == "style" and element.text:
            element.text = inside(element.text)
    return ET.tostring(root)


def _own(address):
    """Whether this is a PNG, JPEG or GIF written out in the SVG itself. What it calls itself does not count."""
    head, _, body = address.partition(",")
    if not (head.startswith("data:") and head.endswith(";base64")):
        return False
    try:
        return bool(kind_of(base64.b64decode(re.sub(r"\s", "", body)[:64])))
    except (binascii.Error, ValueError):
        return False


def reduced(frame, side):
    """(height, width, 4) bytes, at most `side` long: means in amounts of light, weighted by how much each pixel covers. A small one stays as it is."""
    height, width = frame.shape[:2]
    if max(height, width) <= side:
        return frame.copy()
    table = pictures.linear(np.arange(256) / 255.).astype(np.float32)
    rough = min(1., 4 * side / max(height, width))  # first whole pixels together, a few rows at a time, so a large one needs no more memory
    rows, columns = max(1, round(height * rough)), max(1, round(width * rough))
    if rough < 1:
        tops, lefts = np.arange(rows + 1) * height // rows, np.arange(columns) * width // columns
        light, counts = np.empty((rows, columns, 4)), np.diff(np.append(lefts, width))[:, None]
        for row in range(rows):
            part = frame[tops[row]:tops[row + 1]]
            alpha = part[..., 3:] / np.float32(255)
            line = np.concatenate([table[part[..., :3]] * alpha, alpha], axis=2).mean(0, dtype=np.float64)
            light[row] = np.add.reduceat(line, lefts, axis=0) / counts
    else:
        alpha = frame[..., 3:] / 255.
        light = np.concatenate([table[frame[..., :3]] * alpha, alpha], axis=2)
    sums = np.pad(light, ((1, 0), (1, 0), (0, 0))).cumsum(0).cumsum(1)
    high, wide = max(1, round(height * side / max(height, width))), max(1, round(width * side / max(height, width)))
    y, x = (axis.ravel() for axis in np.meshgrid(np.arange(high + 1) * rows / high, np.arange(wide + 1) * columns / wide, indexing="ij"))
    at = pictures._sum(sums, x, y, (False, False)).reshape(high + 1, wide + 1, 4)
    mean = np.diff(np.diff(at, axis=0), axis=1) * (high * wide / (rows * columns))
    alpha = np.clip(mean[..., 3:], 0, 1)
    color = pictures.encoded(np.where(alpha > 1e-4, mean[..., :3] / np.maximum(alpha, 1e-4), 0))
    return (np.concatenate([color, alpha], axis=2) * 255 + .5).astype(np.uint8)


def _pixels(image, side):
    from PySide6.QtGui import QColorSpace, QImage
    if image.colorSpace().isValid() and image.colorSpace() != QColorSpace(QColorSpace.SRgb):
        image.convertToColorSpace(QColorSpace(QColorSpace.SRgb))
    image = image.convertToFormat(QImage.Format_RGBA8888)
    if image.isNull():
        raise Refused(LARGE)
    return reduced(np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.width(), 4), side)  # while `image` holds them


def _fits(width, height, most):
    if width < 1 or height < 1:
        raise Refused(DAMAGED)
    if width * height > most:
        raise Refused(LARGE)
    if max(width, height) > ODD * min(width, height):
        raise Refused("This picture is far too narrow to show anything on lights.")


def _drawn(data):
    """An SVG as one frame."""
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    if sys.platform != "win32":
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QGuiApplication.instance() or QGuiApplication([])  # for text in it. Kept until the end of this function
    renderer = QSvgRenderer(QByteArray(contained(data)))
    if not renderer.isValid():
        raise Refused(DAMAGED)
    size = renderer.viewBoxF() if renderer.viewBoxF().width() > 0 and renderer.viewBoxF().height() > 0 else QRectF(0, 0, renderer.defaultSize().width(), renderer.defaultSize().height())
    if not (math.isfinite(size.width()) and math.isfinite(size.height())) or size.width() <= 0 or size.height() <= 0:
        raise Refused(DAMAGED)
    if max(size.width(), size.height()) > ODD * min(size.width(), size.height()):
        raise Refused("This picture is far too narrow to show anything on lights.")
    scale = 4 * pictures.STILL / max(size.width(), size.height())
    image = QImage(max(1, round(size.width() * scale)), max(1, round(size.height() * scale)), QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, image.width(), image.height()))
    painter.end()
    del app
    return [_pixels(image, pictures.STILL)], [1.]


def _read(data, kind):
    """All frames of a PNG, JPEG or GIF, already small, and their seconds."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImageReader
    QImageReader.setAllocationLimit(4 * PIXELS // 1_000_000 + 1)
    held = QByteArray(data)
    buffer = QBuffer(held)
    buffer.open(QIODevice.ReadOnly)
    reader = QImageReader(buffer, kind.encode())
    reader.setAutoDetectImageFormat(False)
    reader.setAutoTransform(True)
    size = reader.size()
    _fits(size.width(), size.height(), JPEG_PIXELS if kind == "jpeg" else PIXELS)
    if kind == "jpeg" and max(size.width(), size.height()) > 8 * pictures.STILL:
        reader.setScaledSize(size.scaled(8 * pictures.STILL, 8 * pictures.STILL, Qt.KeepAspectRatio))
    many = min(max(1, reader.imageCount()), pictures.FRAMES) if kind == "gif" else 1
    side = pictures.STILL
    if many > 1:
        area = min(size.width(), size.height()) / max(size.width(), size.height())
        side = min(pictures.MOVING, int(math.sqrt(pictures.BYTES / 4 / many / area)))
    frames, delays = [], []
    while len(frames) < many and sum(delays) < pictures.SECONDS:
        image = reader.read()
        if image.isNull():
            break  # what came before the damage is shown
        frames.append(_pixels(image, side))
        said = reader.nextImageDelay() / 1000 if many > 1 else 1.
        delays.append(min(said if said >= pictures.LEAST else .1, pictures.SECONDS))
    if not frames:
        raise Refused(DAMAGED)
    return [frame for frame in frames if frame.shape == frames[0].shape], delays


def small(data):
    """What pack() makes of the bytes of a file."""
    kind = kind_of(data)
    if not kind and b"<" not in data[:1000]:
        raise Refused(NOT_OURS)
    if not kind and len(data) > SVG_BYTES:
        raise Refused(LARGE)
    frames, delays = _read(data, kind) if kind else _drawn(data)
    frames = np.stack(frames)
    seen = frames[..., 3].max(0) > 8  # what is empty around it would only take lights away
    if not seen.any():
        raise Refused("Nothing can be seen in this picture: all of it is transparent.")
    black = frames[..., :3][frames[..., 3] > 8].max() < 40 and (frames[..., 3] < 128).any()
    rows, columns = np.flatnonzero(seen.any(1)), np.flatnonzero(seen.any(0))
    frames = frames[:, rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1].copy()
    if black:
        frames[..., :3] = 255  # a black sign on nothing: lights can't show black, so it is white
    return pictures.pack(frames, delays[:len(frames)])


def main():
    if sys.platform != "win32":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        resource.setrlimit(resource.RLIMIT_CPU, (TIME, TIME))
        from ..system import qt
        qt.load()
    path = Path(json.loads(sys.stdin.buffer.read())["file"])
    try:
        with open(path, "rb") as file:
            data = file.read(BYTES + 1)
        if len(data) > BYTES:
            raise Refused(LARGE)
        said = small(data)
    except Refused as error:
        said = json.dumps({"error": str(error)}).encode()
    except MemoryError:
        said = json.dumps({"error": LARGE}).encode()
    except OSError as error:
        said = json.dumps({"error": f"The file could not be read: {error.strerror or error}."}).encode()
    sys.stdout.buffer.write(said)
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
