"""The pictures that QML asks for by name: image://v4/<name>/<anything>.

    colors        one row per picture, one pixel per light, of all devices after each other. Row 0 is live
    glow<n>       the light around device n
    mask<n> shade<n> lights<n> body<n> shadow<n>    the surface of device n and its shadow, see keycaps.py
    icon/<file>/<color>           an icon in one color
"""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer


class Pictures(QQuickImageProvider):
    def __init__(self, icons):
        super().__init__(QQuickImageProvider.Image)
        self.images, self.icons = {}, icons

    def requestImage(self, name, size, wanted):
        kind, *rest = name.split("/")
        if kind == "icon":
            return self._icon(*rest, max(wanted.width(), 16))
        found = self.images.get(kind)
        if callable(found):  # made only if it is looked at
            found = self.images[kind] = found()
        if found is None:
            found = QImage(1, 1, QImage.Format_RGB888)
            found.fill(Qt.black)
        return found

    def _icon(self, file, color, edge):
        source = (self.icons / f"{file}.svg").read_text(encoding="utf-8").replace("currentColor", "#" + color)
        picture = QImage(edge, edge, QImage.Format_ARGB32_Premultiplied)
        picture.fill(Qt.transparent)
        p = QPainter(picture)
        QSvgRenderer(QByteArray(source.encode())).render(p)
        p.end()
        return picture
