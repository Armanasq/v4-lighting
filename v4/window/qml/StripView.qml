import QtQuick
// A light strip as it is lit now, straight part by straight part. (0, 0) is the middle of its box.
Item {
    id: root
    property var thing              // of K.things, or another one with "runs", "first", "seen" and "tape"
    property real mm: 1             // pixels per millimetre
    property bool body: true        // the strip itself, or else only its light on the desk
    property int row: 0             // of the colors, 0 the live one and -1 dark
    readonly property var runs: thing.runs
    // Where the part beside part i leads to from the point where both meet, in pixels as seen along part i.
    function beside(i, by) {
        const a = runs[i], b = runs[i + by]
        if (!a || !b || a.low !== b.low) return Qt.vector2d(0, 0)
        const from = by < 0 ? b.b : b.a, to = by < 0 ? b.a : b.b, angle = -Math.atan2(a.b[1] - a.a[1], a.b[0] - a.a[0]), x = (to[0] - from[0]) * mm, y = (to[1] - from[1]) * mm
        return Qt.vector2d(x * Math.cos(angle) - y * Math.sin(angle), x * Math.sin(angle) + y * Math.cos(angle))
    }
    Repeater {
        model: root.runs.length
        ShaderEffect {
            required property int index
            readonly property var run: root.runs[index] || {a: [0, 0], b: [0, 0], from: 0, to: 0, low: 0, high: 0}
            property real row: root.row
            property real rows: D.rowCount
            property real first: root.thing.first
            property real count: D.lightCount
            property real lights: root.thing.seen   // without what hangs off its end
            property real from: run.from
            property real to: run.to
            property real low: run.low
            property real high: run.high
            property real len: Math.hypot(run.b[0] - run.a[0], run.b[1] - run.a[1]) * root.mm
            property real around: root.body ? tape + 1 : Math.max(26, 260 * root.mm)
            property real tapes: root.body ? 1 : 0
            property real tape: Math.max(2.5, root.thing.tape / 2 * root.mm)
            property vector2d before: root.beside(index, -1)
            property vector2d after: root.beside(index, 1)
            property vector2d size: Qt.vector2d(width, height)
            property variant colors: textures.colors
            width: len + 2 * around; height: 2 * around
            x: run.a[0] * root.mm - around; y: run.a[1] * root.mm - around
            transform: Rotation { origin.x: around; origin.y: around; angle: Math.atan2(run.b[1] - run.a[1], run.b[0] - run.a[0]) * 180 / Math.PI }
            fragmentShader: Qt.resolvedUrl("../shaders/strip.frag.qsb")
        }
    }
}
