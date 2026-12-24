import QtQuick
// A light strip as it is lit now, part by part around its corners. (0, 0) is the middle of its box.
Item {
    id: root
    property var thing              // of R.things
    property real mm: 1             // pixels per millimetre
    property bool body: true        // the strip itself, or else only its light on the desk
    readonly property var line: thing.line
    readonly property var ends: { let at = 0; return [0].concat(line.slice(1).map((p, i) => at += Math.abs(p[0] - line[i][0]) + Math.abs(p[1] - line[i][1]))) }
    // How far part i leads to the other side of the part `from`, as seen along that one: its length, negative for up.
    function beside(i, from) {
        if (i < 0 || i >= line.length - 1) return 0
        const a = line[from], b = line[from + 1], c = line[i], d = line[i + 1], away = i < from ? -1 : 1
        const side = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
        return away * Math.sign(side) * (ends[i + 1] - ends[i]) * mm
    }
    Repeater {
        model: root.line.length - 1
        ShaderEffect {
            required property int index
            readonly property var a: root.line[index] || [0, 0]
            readonly property var b: root.line[index + 1] || a
            property real rows: D.rowCount
            property real first: root.thing.first
            property real count: D.lightCount
            property real lights: root.thing.seen   // without what hangs off its end
            property real from: root.ends[index] / root.thing.length
            property real to: (root.ends[index + 1] || 0) / root.thing.length
            property real len: ((root.ends[index + 1] || 0) - root.ends[index]) * root.mm
            property real around: root.body ? tape + 1 : Math.max(26, 260 * root.mm)
            property real tapes: root.body ? 1 : 0
            property real tape: Math.max(2.5, root.thing.tape / 2 * root.mm)
            property real before: root.beside(index - 1, index)
            property real after: root.beside(index + 1, index)
            property vector2d size: Qt.vector2d(width, height)
            property variant colors: textures.colors
            width: len + 2 * around; height: 2 * around
            x: a[0] * root.mm - around; y: a[1] * root.mm - around
            transform: Rotation { origin.x: around; origin.y: around; angle: Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI }
            fragmentShader: Qt.resolvedUrl("../shaders/strip.frag.qsb")
        }
    }
}
