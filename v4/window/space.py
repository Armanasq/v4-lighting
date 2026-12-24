"""Hands shapes and light to Qt Quick 3D. It is in the Addons of Qt for Python, so a computer may not have it: then
importing this fails, and there is no Room page."""
import numpy as np
from PySide6.QtCore import QByteArray, QSize
from PySide6.QtGui import QVector3D
from PySide6.QtQuick3D import QQuick3DGeometry, QQuick3DTextureData

from .mesh import CORNER, TO_QT

A = QQuick3DGeometry.Attribute
PARTS = {"place": A.PositionSemantic, "normal": A.NormalSemantic, "light": A.TexCoord0Semantic, "own": A.TexCoord1Semantic, "color": A.ColorSemantic}


class Mesh(QQuick3DGeometry):
    kind = QQuick3DGeometry.PrimitiveType.Triangles

    def show(self, shape):
        corners, triangles = shape.arrays()
        corners = corners.copy()
        for name in ("place", "normal"):
            corners[name] = corners[name][:, TO_QT]
        self.clear()
        self.setStride(CORNER.itemsize)
        self.setPrimitiveType(self.kind)
        for name, meaning in PARTS.items():
            self.addAttribute(meaning, CORNER.fields[name][1], A.F32Type)
        self.addAttribute(A.IndexSemantic, 0, A.U32Type)
        self.setVertexData(QByteArray(corners.tobytes()))
        self.setIndexData(QByteArray(triangles.tobytes()))
        low, high = (getattr(corners["place"], end)(0).tolist() if len(corners) else (0, 0, 0) for end in ("min", "max"))
        self.setBounds(QVector3D(*low), QVector3D(*high))
        self.update()

    def again(self):
        """For a page that is opened again: Qt draws nothing there of what has not been set since."""
        self.setVertexData(self.vertexData())
        self.update()


class Wires(Mesh):
    kind = QQuick3DGeometry.PrimitiveType.Lines


class Picture(QQuick3DTextureData):
    """Linear light: rows x columns x 3, any float."""
    def __init__(self, parent):
        super().__init__()
        self.setParent(parent)
        self.setFormat(QQuick3DTextureData.Format.RGBA16F)
        self.cells = None
        self.show(np.zeros((1, 1, 3), "f4"))

    def show(self, light):
        if self.cells is None or self.cells.shape[:2] != light.shape[:2]:
            self.cells = np.ones((*light.shape[:2], 4), np.float16)
            self.setSize(QSize(light.shape[1], light.shape[0]))
        self.cells[..., :3] = light
        self.again()

    def again(self):
        self.setTextureData(QByteArray(self.cells.tobytes()))
        self.update()
