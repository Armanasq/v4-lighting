import QtQuick
// A screen saver on one monitor, or a part of one: `rect` says which place of the world it is a window into, in mm (left, lower edge, width, height).
Item {
    id: root
    property var world                  // a Showing, or null for none
    readonly property matrix4x4 none: Qt.matrix4x4()
    property vector4d rect
    property real dim: 1
    property real fine: 1               // less than 1: drawn in fewer pixels, for a graphics card that can't keep up
    readonly property real dots: Screen.devicePixelRatio * fine
    Loader {     // without a world there is no shader either
        anchors.fill: parent; active: !!root.world
        sourceComponent: ShaderEffect {
            layer.enabled: root.fine < 1; layer.smooth: true
            layer.textureSize: Qt.size(Math.ceil(width * root.dots), Math.ceil(height * root.dots))
            property vector4d rect: root.rect
            property vector2d size: Qt.vector2d(width * root.dots, height * root.dots)
            property real dim: root.dim
            property vector2d shift: root.world?.shift ?? Qt.vector2d(0, 0)
            property vector4d ring: root.world?.ring ?? Qt.vector4d(0, 0, 0, 0)
            property matrix4x4 m0: root.world?.m0 ?? root.none
            property matrix4x4 m1: root.world?.m1 ?? root.none
            property matrix4x4 m2: root.world?.m2 ?? root.none
            property matrix4x4 m3: root.world?.m3 ?? root.none
            property matrix4x4 m4: root.world?.m4 ?? root.none
            property matrix4x4 m5: root.world?.m5 ?? root.none
            property matrix4x4 m6: root.world?.m6 ?? root.none
            property matrix4x4 m7: root.world?.m7 ?? root.none
            property matrix4x4 m8: root.world?.m8 ?? root.none
            property matrix4x4 m9: root.world?.m9 ?? root.none
            property matrix4x4 m10: root.world?.m10 ?? root.none
            property matrix4x4 m11: root.world?.m11 ?? root.none
            property matrix4x4 m12: root.world?.m12 ?? root.none
            property matrix4x4 m13: root.world?.m13 ?? root.none
            property matrix4x4 m14: root.world?.m14 ?? root.none
            property matrix4x4 m15: root.world?.m15 ?? root.none
            fragmentShader: root.world ? "../shaders/saver_" + root.world.name + ".frag.qsb" : ""
        }
    }
}
