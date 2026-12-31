import QtQuick
// A device as large as its place allows, in the shape that it really has: a strip as it lies, round the monitor or the desk. `row` as in DeviceView.
Item {
    id: root
    property int number: 0          // in D.shapes
    property var lying: null        // of a strip, see Y.lying(), or null for a plain bar
    property int row: glow > 0 ? 0 : -1
    property real glow: .95
    property real most: 2.4         // pixels per millimetre, so that a small thing stays small
    property real aside: 46         // free on each side, for its light
    readonly property var shape: D.shapes[number] || null
    readonly property real mm: lying ? Math.min(most, (width - 2 * aside) / Math.max(1, lying.frame[0], 2 * (Math.abs(lying.x) + lying.across)), (height - 2 * aside) / Math.max(1, (lying.frame[1] || 0) * (lying.stands ? 1.13 : 1), 2 * (Math.abs(lying.y) + lying.down)))
                               : shape ? Math.min(most, (width - 2 * aside) / shape.width, (height - 2 * aside) / shape.height, shape.count === 1 ? .5 * height / shape.height : most) : 1
    Loader {
        active: root.lying !== null; anchors.fill: parent
        sourceComponent: Item {
            id: laid
            readonly property var way: root.lying || {thing: {runs: [], first: 0, seen: 1, tape: 10}, frame: [0, 0], body: {}, x: 0, y: 0, angle: 0, stands: false}
            readonly property var body: way.body || {}
            readonly property real s: root.mm
            readonly property real foot: way.stands ? .13 * way.frame[1] * s : 0
            Item {
                x: parent.width / 2; y: (parent.height - laid.foot) / 2
                StripView { visible: root.glow > 0; x: laid.way.x * laid.s; y: laid.way.y * laid.s; rotation: laid.way.angle; thing: laid.way.thing; mm: laid.s; row: root.row; body: false }
                Rectangle { visible: laid.way.stands; width: 90 * laid.s; height: laid.foot; x: -width / 2; y: laid.way.frame[1] / 2 * laid.s; color: "#1a1d23" }
                Rectangle { visible: laid.way.stands; width: 230 * laid.s; height: Math.max(3, 10 * laid.s); radius: height / 2; x: -width / 2; y: laid.way.frame[1] / 2 * laid.s + laid.foot - height; color: "#30343d" }
                Rectangle { visible: laid.body.wide > 0; x: (laid.body.x || 0) * laid.s; y: (laid.body.y || 0) * laid.s; width: (laid.body.wide || 0) * laid.s; height: (laid.body.high || 0) * laid.s; radius: 5; border.width: 1; border.color: "#4a4f5a"
                    gradient: Gradient { GradientStop { position: 0; color: laid.way.stands ? "#0c0e12" : "#1f2229" } GradientStop { position: 1; color: laid.way.stands ? "#07080a" : "#15171c" } } }
                StripView { x: laid.way.x * laid.s; y: laid.way.y * laid.s; rotation: laid.way.angle; thing: laid.way.thing; mm: laid.s; row: root.row }
            }
        }
    }
    DeviceView { visible: root.lying === null; anchors.centerIn: parent; number: root.number; row: root.row; glow: root.lying === null ? root.glow : 0; fill: .12; mm: root.mm }
}
