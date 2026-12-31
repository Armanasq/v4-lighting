"""A screen saver as QML draws it: what core/savers says of a moment, as the numbers of its shader. SaverPicture.qml shows one monitor of it."""
import math
import time

from PySide6.QtCore import QObject, Property, Signal, Slot
from PySide6.QtGui import QMatrix4x4, QVector2D, QVector4D

from ..core import savers

BLOCKS = savers.PLACES // 4
WANDER = 1.6, 900., 1370.   # mm that the whole picture wanders, and seconds in which it does, across and up: no edge ever rests on the same pixels


class Numbers(QObject):
    """What a shader of a screen saver is told: 64 x 4 numbers, as 16 matrices."""
    changed = Signal()

    def __init__(self, name, parent=None):
        super().__init__(parent)
        self.shader, self.blocks, self.wander, self.around = name, [QMatrix4x4() for _ in range(BLOCKS)], QVector2D(), QVector4D()

    def take(self, rows):
        self.blocks = [QMatrix4x4(*(row[4 * c + r] for r in range(4) for c in range(4))) for row in rows.reshape(BLOCKS, 16).tolist()]    # GLSL takes column after column
        self.changed.emit()

    name = Property(str, lambda self: self.shader, constant=True)
    shift = Property(QVector2D, lambda self: self.wander, notify=changed)
    ring = Property(QVector4D, lambda self: self.around, notify=changed)
    for _n in range(BLOCKS):
        locals()[f"m{_n}"] = Property(QMatrix4x4, lambda self, n=_n: self.blocks[n], notify=changed)
    del _n


class Showing(Numbers):
    def __init__(self, said, stage, began, ahead=0., parent=None):
        super().__init__(said["name"], parent)
        self.said, self.stage, self.world = said, stage, savers.world(said, stage)
        self.began, self.ahead = began, ahead    # when the world began on time.monotonic(), and seconds until a picture drawn now is seen
        self.touch = None

    @Slot()
    def tick(self, now=None):
        """Take the moment at which the next picture is seen."""
        t = (time.monotonic() if now is None else now) + self.ahead - self.began
        most, across, up = WANDER
        self.wander = QVector2D(most * math.sin(t * 2 * math.pi / across), most * math.sin(t * 2 * math.pi / up))
        if self.touch:      # where on the picture the wave began, how far it has come, and how strong it still is
            x, _, z, at = self.touch
            self.around = QVector4D(x, z, *savers.wave(t - at))
        self.take(self.world.picture(max(t, 0.)))

    def wave(self, at):
        """A wave of light goes out from (x, y, z), seconds after the start: the world answers a touch."""
        self.touch = at
