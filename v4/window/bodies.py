"""What a device looks like around its lights: its outline, what is raised or sunk in its surface, the diffusers that
its light comes through, and the shadow it throws.

All of it is our own drawing of a kind of device, placed by the device's own size and lights, so that one the app has never
seen is recognised too. Nothing here moves a light. Sizes are millimetres from the device's back left corner.
"""

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen, QRadialGradient

LEVEL = 128    # the tone of a surface that is neither raised nor sunk
AROUND = 30    # mm that the picture of a shadow reaches beside its device


def pitch(places):
    """The usual distance between a light and the one nearest to it."""
    if len(places) < 2:
        return 0.
    apart = np.linalg.norm(places[:, None] - places[None], axis=-1) + np.eye(len(places)) * 1e9
    return float(np.median(apart.min(1)))


def form(device, found):
    """Which drawing fits."""
    if any(spot.cap for spot in found):
        return "laptop" if device.inside else "keyboard"
    if device.kind in ("mousepad", "mouse", "headset", "strip"):
        return device.kind
    places = np.array([led.points[0] for led in device.leds], float)
    if device.kind == "other":
        if len(device.leds) == 1 and len(device.leds[0].points) == 1:
            return "lamp"
        if len(places) >= 6 and min(device.width, device.height) >= 40:
            far = np.hypot(*(places - (device.width / 2, device.height / 2)).T)
            if far.mean() > .25 * min(device.width, device.height) and far.std() < .08 * far.mean():
                return "ring"
        if device.rows > 1 and len(places) >= 9:
            return "panel"
    return "box"


def ring(device):
    """(middle, radius of the circle that the lights are on, width of the diffuser over them)"""
    middle = np.array([device.width / 2, device.height / 2])
    radius = float(np.hypot(*(np.array([led.points[0] for led in device.leds]) - middle).T).mean())
    return middle, radius, max(6., min(radius * .3, 2 * (min(middle) - radius) - 2))


def grey(level, alpha=255):
    return QColor(level, level, level, alpha)


def _box(p, box, corner, fill, edge=None, wide=.8):
    p.setPen(QPen(grey(edge), wide) if edge is not None else Qt.NoPen)
    p.setBrush(grey(fill) if isinstance(fill, int) else fill)
    p.drawRoundedRect(box, corner, corner)


def _down(top, bottom, a, b):
    """A tone that goes from a at the height `top` to b at `bottom`."""
    shade = QLinearGradient(0, top, 0, bottom)
    shade.setColorAt(0, grey(a))
    shade.setColorAt(1, grey(b))
    return shade


def _line(p, a, b, level, wide, alpha=255):
    p.setPen(QPen(grey(level, alpha), wide, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(*a), QPointF(*b))


def _mouse(w, h):
    """The outline of a mouse from above, its front at the top."""
    path = QPainterPath(QPointF(.5 * w, 0))
    right = [((.79, 0), (.95, .07), (.97, .23)), ((.99, .36), (.955, .40), (.965, .50)), ((.975, .61), (1., .63), (1., .74)),
             ((1., .91), (.80, 1.), (.5, 1.))]
    for a, b, c in right:
        path.cubicTo(a[0] * w, a[1] * h, b[0] * w, b[1] * h, c[0] * w, c[1] * h)
    starts = [(.5, 0)] + [c for *_, c in right]
    for (a, b, _), start in zip(reversed(right), reversed(starts[:-1])):
        path.cubicTo((1 - b[0]) * w, b[1] * h, (1 - a[0]) * w, a[1] * h, (1 - start[0]) * w, start[1] * h)
    path.closeSubpath()
    return path


def cups(w, h):
    return [QRectF(x * w - .2 * w, .34 * h, .4 * w, .54 * h) for x in (.25, .75)]


def _band(w, h):
    arc = QPainterPath(QPointF(.17 * w, .46 * h))
    arc.cubicTo(.12 * w, 0., .88 * w, 0., .83 * w, .46 * h)
    stroke = QPainterPathStroker()
    stroke.setWidth(.085 * w)
    stroke.setCapStyle(Qt.RoundCap)
    return stroke.createStroke(arc), arc


def outline(device, found, kind):
    """The path around the device, filled where there is something of it."""
    w, h, path = device.width, device.height, QPainterPath()
    path.setFillRule(Qt.WindingFill)
    if kind == "mouse":
        path.addPath(_mouse(w, h))
    elif kind == "headset":
        for cup in cups(w, h):
            path.addEllipse(cup)
        path.addPath(_band(w, h)[0])
    elif kind == "lamp":
        path.addEllipse(QPointF(w / 2, h / 2), .48 * min(w, h), .48 * min(w, h))
    elif kind == "ring":
        middle, radius, band = ring(device)
        outer, inner = min(radius + band / 2 + 4, min(w, h) / 2), max(0., radius - band / 2 - 4)
        hole = QPainterPath()
        path.addEllipse(QPointF(*middle), outer, outer)
        hole.addEllipse(QPointF(*middle), inner, inner)
        return path.subtracted(hole)
    else:
        path.addRect(QRectF(0, 0, w, h))  # the shader rounds its corners, sharp at every zoom
        return path
    for led in device.leds:  # a light is always on the device, wherever it is
        for x, y in led.points:
            disc = QPainterPath()
            disc.addEllipse(QPointF(x, y), 2.5, 2.5)
            path = path.united(disc)
    return path


def _keyboard(p, device, found, laptop):
    w, h = device.width, device.height
    keys = [QRectF(s.x, s.y, s.w, s.h) for s in found if s.cap]
    around = keys[0]
    for key in keys[1:]:
        around = around.united(key)
    well = around.adjusted(-3, -3, 3, 3).intersected(QRectF(1.6, 1.6, w - 3.2, h - 3.2))
    if not laptop:  # a chamfer all around, lit from the back
        p.setPen(QPen(_down(0, h, 182, 108), 1.7))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(.85, .85, w - 1.7, h - 1.7), 6.3, 6.3)
    _box(p, well, 4, _down(well.top(), well.bottom(), 88, 108), 72, .9)
    _line(p, (well.left() + 4, well.bottom() + .9), (well.right() - 4, well.bottom() + .9), 162, .8)  # the lip under the keys
    if not laptop:
        return
    # A hinge along the back, a touchpad below the keys, grilles where there is room beside them, and the notch to open the lid.
    top = max(4., min(11., around.top() - 6))
    _box(p, QRectF(2, 1.5, w - 4, top - 2), 2.5, 104)
    for x in (.08, .72):
        _box(p, QRectF(x * w, 1.5, .2 * w, top - 1), 3, _down(1.5, top, 178, 112), 70)
    space = h - well.bottom()
    if space > 34:
        pad = QRectF(0, 0, min(.38 * w, 160.), min(space - 18, 100.))
        under = next((s for s in found if s.name == "Space"), None)
        pad.moveCenter(QPointF(under.x + under.w / 2 if under else w / 2, well.bottom() + space / 2 - 1))
        _box(p, pad, 4, _down(pad.top(), pad.bottom(), 146, 132), 84, 1.)
        _line(p, (pad.center().x(), pad.bottom() - 9), (pad.center().x(), pad.bottom() - 1), 96, .7)
    for x0, x1 in ((4., well.left() - 4), (well.right() + 4, w - 4.)):
        if x1 - x0 > 9:
            p.setPen(Qt.NoPen)
            p.setBrush(grey(60))
            for i, y in enumerate(np.arange(well.top() + 4, well.bottom() - 2, 3.4)):
                for x in np.arange(x0 + 1.7 * (i % 2), x1, 3.4):
                    p.drawEllipse(QPointF(x, y), .75, .75)
    _box(p, QRectF(w / 2 - 30, h - 4, 60, 6), 3, 72)


def _surface(p, device, found, kind):
    w, h = device.width, device.height
    places = np.array([point for led in device.leds for point in led.points], float)
    if kind in ("keyboard", "laptop"):
        _keyboard(p, device, found, kind == "laptop")
    elif kind == "mousepad":
        stitch = QPen(grey(168), .9)
        stitch.setDashPattern([3.2, 2.2])
        p.setPen(stitch)
        p.setBrush(Qt.NoBrush)
        if min(w, h) > 60:
            p.drawRoundedRect(QRectF(5.2, 5.2, w - 10.4, h - 10.4), 6, 6)
            hub = QRectF(w / 2 - min(23., w * .06), 0, 2 * min(23., w * .06), 9)
            _box(p, hub, 2.5, _down(0, 9, 188, 140), 84)
    elif kind == "mouse":
        dome = QRadialGradient(QPointF(.44 * w, .62 * h), .62 * h)
        for at, level in ((0, 170), (.45, 140), (1, 104)):
            dome.setColorAt(at, grey(level))
        p.fillRect(QRectF(0, 0, w, h), dome)
        _line(p, (.5 * w, 1), (.5 * w, .42 * h), 62, 1.1)  # between the two buttons
        p.setPen(QPen(grey(70), 1.))
        p.setBrush(Qt.NoBrush)
        edge = QPainterPath(QPointF(.035 * w, .37 * h))
        edge.cubicTo(.2 * w, .45 * h, .8 * w, .45 * h, .965 * w, .37 * h)
        p.drawPath(edge)
        slot = QRectF(w / 2 - .085 * w, .105 * h, .17 * w, .19 * h)
        _box(p, slot, .06 * w, 52)
        wheel = slot.adjusted(.03 * w, .012 * h, -.03 * w, -.012 * h)
        _box(p, wheel, .045 * w, _down(wheel.top(), wheel.bottom(), 168, 112))
        for y in np.arange(wheel.top() + 2.4, wheel.bottom() - 1.5, 2.6):
            _line(p, (wheel.left() + .8, y), (wheel.right() - .8, y), 72, .7)
        _box(p, QRectF(w / 2 - .045 * w, .325 * h, .09 * w, .055 * h), .03 * w, 158, 70, .6)
        for y in (.40, .515):  # the two buttons under the thumb
            _box(p, QRectF(.035 * w, y * h, .085 * w, .10 * h), .04 * w, 176, 66, .7)
        for side, sign in ((.035 * w, 1), (.965 * w, -1)):  # the grips
            for i, y in enumerate(np.arange(.66 * h, .86 * h, 3.1)):
                _line(p, (side + sign * (.01 * w + .2 * i), y), (side + sign * (.075 * w + .2 * i), y + 1.6), 84, .9)
    elif kind == "headset":
        stroke, arc = _band(w, h)
        p.setPen(Qt.NoPen)
        p.setBrush(_down(0, .5 * h, 172, 108))
        p.drawPath(stroke)
        p.setPen(QPen(grey(96), .02 * w))
        p.setBrush(Qt.NoBrush)
        p.drawPath(arc)
        for cup in cups(w, h):
            shell = QRadialGradient(cup.center() - QPointF(.02 * w, .06 * h), cup.height() * .7)
            shell.setColorAt(0, grey(172))
            shell.setColorAt(1, grey(100))
            p.setPen(QPen(grey(80), 1.2))
            p.setBrush(shell)
            p.drawEllipse(cup.adjusted(1, 1, -1, -1))
            p.setPen(QPen(grey(88), 1.6))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(cup.adjusted(.06 * w, .06 * w, -.06 * w, -.06 * w))
            _box(p, QRectF(cup.center().x() - .025 * w, cup.top() - 4, .05 * w, .07 * h), 3, 164, 72)  # the yoke
    elif kind == "strip":
        apart = pitch(places) or w
        side = max(2., min(h * .66, apart * .5, 12.))
        for i, (x, y) in enumerate(places):
            _box(p, QRectF(x - side / 2, y - side / 2, side, side), side * .18, 182, 74, max(.3, side * .08))
            if i and apart > 12 and np.hypot(*(places[i] - places[i - 1])) < 1.6 * apart:  # where it can be cut
                mx, my = (places[i] + places[i - 1]) / 2
                _line(p, (mx, max(.6, my - h * .42)), (mx, min(h - .6, my + h * .42)), 70, .8)
                for dy in (-.24, .24):
                    for dx in (-2.2, 2.2):
                        p.setPen(Qt.NoPen)
                        p.setBrush(grey(170))
                        p.drawEllipse(QPointF(mx + dx, my + dy * h), min(1., h * .1), min(1., h * .1))
        for x in (0., w - min(7., w * .03)):  # the connectors at its ends
            _box(p, QRectF(x, .16 * h, min(7., w * .03), .68 * h), 1.2, 168, 88, .5)
    elif kind == "lamp":
        r, middle = .48 * min(w, h), QPointF(w / 2, h / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(grey(112))
        p.drawEllipse(middle, r, r)
        glass = QRadialGradient(middle - QPointF(r * .2, r * .25), r * 1.1)
        glass.setColorAt(0, grey(188))
        glass.setColorAt(1, grey(136))
        p.setBrush(glass)
        p.setPen(QPen(grey(76), max(.8, r * .025)))
        p.drawEllipse(middle, r * .78, r * .78)
    elif kind == "ring":
        middle, radius, band = ring(device)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(grey(178), band))
        p.drawEllipse(QPointF(*middle), radius, radius)
        for r, level in ((radius + band / 2, 74), (radius - band / 2, 74)):
            p.setPen(QPen(grey(level), .9))
            p.drawEllipse(QPointF(*middle), r, r)
    else:  # a box: a frame, and a diffuser over each light
        _box(p, QRectF(.8, .8, w - 1.6, h - 1.6), 6, _down(0, h, 138, 116), 172, 1.4)
        cell = min(pitch(places) or min(w, h), w, h) * (.8 if kind == "panel" else .55)
        cell = max(3., min(cell, 26.))
        for x, y in places:
            _box(p, QRectF(x - cell / 2, y - cell / 2, cell, cell), cell * (.18 if kind == "panel" else .5), 160, 92, .6)


def _pixels(picture):
    return np.frombuffer(picture.constBits(), np.uint8).reshape(picture.height(), picture.width(), 4)[..., 0].copy()


def body(device, found, size, scale, blur):
    """(coverage, tone) of the surface, `size` pixels with `scale` of them to the millimetre. `blur` is keycaps._blur."""
    kind = form(device, found)

    def paint(ground, draw):
        picture = QImage(*size, QImage.Format_RGB32)
        picture.fill(ground)
        p = QPainter(picture)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(scale, scale)
        draw(p)
        p.end()
        return _pixels(picture)

    path = outline(device, found, kind)

    def fill(p):
        p.fillPath(path, Qt.white)
    cover = paint(Qt.black, fill)
    tone = paint(grey(LEVEL), lambda p: _surface(p, device, found, kind))
    if kind in ("mouse", "headset", "lamp", "ring"):  # a rounded rim: the side toward the back catches light, the other is in shade
        reach = max(1, round(1.6 * scale))
        soft = blur(np.pad(cover.astype(np.float32), 4 * reach), reach)[4 * reach:-4 * reach, 4 * reach:-4 * reach]
        rim = np.clip((cover - soft) / 255, 0, 1)
        back = np.clip(np.gradient(soft, axis=0) * reach / 120, -1, 1)
        tone = np.clip(tone + rim * (40 + 150 * back), 0, 255).astype(np.uint8)
    return cover, tone


def openings(device, found, x, y):
    """Where light comes out of the surface beside any keys, 0 to 255, at the places x and y (arrays in mm)."""
    w, h, kind = device.width, device.height, form(device, found)
    total = np.zeros(x.shape, np.float32)

    def add(part, where=None):
        np.maximum(total, part, out=total)

    def soft(distance, edge=.8):
        """1 inside, 0 outside, over `edge` mm."""
        return np.clip(.5 - distance / edge, 0, 1)

    if kind == "mousepad":
        return 255 * np.exp(-((np.minimum.reduce([x, y, w - x, h - y]) - 1.9) / 1.1) ** 4)
    if kind == "lamp":
        far = np.hypot(x - w / 2, y - h / 2) / (.48 * min(w, h) * .78)
        return (255 - 70 * np.clip(far, 0, 1) ** 2) * soft((far - 1) * .48 * min(w, h), 2.)
    if kind == "ring":
        middle, radius, band = ring(device)
        return 245 * soft(np.abs(np.hypot(x - middle[0], y - middle[1]) - radius) - band * .42, 2.)
    places = np.array([point for led in device.leds for point in led.points], float)
    if kind == "strip":
        side = max(2., min(h * .66, (pitch(places) or w) * .5, 12.))
        total += 112
    elif kind in ("panel", "box"):
        side = max(3., min(min(pitch(places) or min(w, h), w, h) * (.8 if kind == "panel" else .55), 26.))
    for px, py in places:
        dx, dy = np.abs(x - px), np.abs(y - py)
        if kind == "strip":
            add(255 * soft(np.maximum(dx, dy) - side / 2, max(1., side * .5)))
        elif kind == "panel":
            add(250 * soft(np.maximum(dx, dy) - side * .42, side * .25))
        elif kind == "box":
            add(250 * soft(np.hypot(dx, dy) - side * .4, side * .4))
        elif kind == "headset":  # a disc in the middle of a cup and a thin circle around it
            far = np.hypot(dx, dy)
            add(np.maximum(255 * soft(far - .065 * w, 2.5), 190 * soft(np.abs(far - .13 * w) - .009 * w, 1.6)))
        elif kind == "mouse":
            if px < .15 * w or px > .85 * w:  # a strip of light along the side
                add(255 * soft(np.hypot(dx, np.maximum(dy - .12 * h, 0)) - 2.2, 1.8))
            elif abs(px - w / 2) < .14 * w and py < .38 * h:  # the wheel
                add(235 * soft(np.hypot(np.maximum(dx - .015 * w, 0), np.maximum(dy - .065 * h, 0)) - .04 * w, 1.5))
            else:  # a logo: a disc in a thin circle
                far = np.hypot(dx, dy)
                add(np.maximum(255 * soft(far - .07 * w, 1.6), 170 * soft(np.abs(far - .14 * w) - .7, 1.)))
    return total


def shadow(device, found, blur):
    """A soft shadow in the shape of the device, `AROUND` mm larger on each side, as premultiplied black."""
    w, h = device.width, device.height
    scale = min(1., 640 / (max(w, h) + 2 * AROUND))
    picture = QImage(max(2, round((w + 2 * AROUND) * scale)), max(2, round((h + 2 * AROUND) * scale)), QImage.Format_RGB32)
    picture.fill(Qt.black)
    p = QPainter(picture)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(scale, scale)
    p.translate(AROUND, AROUND)
    kind, path = form(device, found), QPainterPath()
    if kind in ("mouse", "headset", "lamp", "ring"):
        path = outline(device, found, kind)
    else:
        corner = min(9., h / 2, w / 2)
        path.addRoundedRect(QRectF(0, 0, w, h), corner, corner)
    p.fillPath(path, Qt.white)
    p.end()
    alpha = blur(_pixels(picture).astype(np.float32), max(1, round(min(9., 2 + h / 8) * scale)))
    cells = np.zeros((*alpha.shape, 4), np.uint8)
    cells[..., 3] = np.clip(alpha * .82, 0, 255)
    return QImage(cells.tobytes(), cells.shape[1], cells.shape[0], cells.shape[1] * 4, QImage.Format_ARGB32_Premultiplied).copy()
