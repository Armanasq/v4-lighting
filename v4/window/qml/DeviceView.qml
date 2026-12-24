import QtQuick
import QtQuick.Effects
// A device as it is lit now, or with a preview: `row` is a row of the colors, 0 the live one and -1 dark.
Item {
    id: root
    property int number: 0          // in D.shapes
    property int row: 0
    property real mm: 1             // pixels per millimetre
    property real thin: 14          // pixels: a strip is drawn at least this high, or it could not be seen
    property real fill: .10
    property real legend: 1
    property real calm: 0
    property real glow: 0           // strength of its light on the desk, 0 for none
    property real wide: 1           // for a device whose user has typed another size
    property real high: 1
    transform: Scale { origin.x: root.width / 2; origin.y: root.height / 2; xScale: root.wide; yScale: root.high }
    property bool body: true        // without it only that light
    property real clear: 0          // 1 leaves only what gives light, over what is below
    property bool raised: glow > 0  // whether it throws a shadow
    readonly property var shape: D.shapes[number] || null
    readonly property var set_: textures.sets[number] || null
    width: shape ? shape.width * mm : 0; height: shape ? Math.max(shape.height * mm, Math.min(thin, shape.width * mm)) : 0
    readonly property var area: shape ? shape.area : [0, 0, 1, 1]   // read by what may outlive its device for a moment
    readonly property real taller: shape ? height / (shape.height * mm) : 1
    Loader {
        active: root.glow > 0 && root.shape && root.set_
        sourceComponent: ShaderEffect {
            x: root.area[0] * root.mm; width: root.area[2] * root.mm
            height: root.area[3] * root.mm * Math.min(root.taller, 5); y: (root.height - height) / 2
            property real strength: root.glow
            property variant glow: root.set_.glow
            fragmentShader: Qt.resolvedUrl("../shaders/glow.frag.qsb")
        }
    }
    RectangularShadow { visible: root.raised && root.body; anchors.fill: parent; radius: root.shape ? root.shape.radius * root.mm : 0; blur: 26 * root.mm; offset.y: 5 * root.mm; color: "#d0000000" }
    ShaderEffect {
        visible: root.body && root.shape && root.set_
        anchors.fill: parent
        property real row: root.row
        property real rows: D.rowCount
        property real first: root.shape ? root.shape.first : 0
        property real count: D.lightCount
        property real fill: root.fill
        property real legend: root.legend
        property real calm: root.calm
        property real clear: root.clear
        property real unit: 1 / Math.max(.01, root.mm * Screen.devicePixelRatio)
        property real radius: root.shape ? root.shape.radius : 0
        property real cloth: root.shape && root.shape.kind === "mousepad" ? 1 : 0
        property vector2d size: root.shape ? Qt.vector2d(root.shape.width, root.shape.height) : Qt.vector2d(1, 1)
        property vector4d area: Qt.vector4d(root.area[0], root.area[1], root.area[2], root.area[3])
        property variant colors: textures.colors
        property variant glow: root.set_ ? root.set_.glow : textures.colors
        property variant mask: root.set_ ? root.set_.mask : textures.colors
        property variant shade: root.set_ ? root.set_.shade : textures.colors
        property variant lights: root.set_ ? root.set_.lights : textures.colors
        fragmentShader: Qt.resolvedUrl("../shaders/device.frag.qsb")
    }
}
