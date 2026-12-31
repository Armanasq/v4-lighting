import QtQuick
// The strip behind a screen, or at a ready-made place, as it is seen from the front: where it starts and which way it runs. A click on a corner starts it there.
Item {
    id: root
    property bool placing: true          // whether a click on a corner starts it there
    property bool caption: true
    property bool away: false            // see StripMap
    readonly property bool large: height > 260
    readonly property bool stands: large && way.way === "screen"
    readonly property var body: way.thing || {}      // what it is on or round
    property var way: Y.now
    readonly property var view: way.view || {runs: [], first: 0, seen: 1, tape: 10}
    readonly property real s: Math.max(.001, Math.min((width - 64) / (way.wide || 1), (height - (stands ? 60 : large ? 120 : 84)) / ((way.high || 1) + (stands ? 50 : 0))))
    readonly property real foot: stands ? 50 * s : 0     // the stand below it, so that it is seen to be a monitor
    readonly property point origin: Qt.point(width / 2, (large ? 0 : 24) + (height - (large ? 0 : 24) - foot) / 2)
    Accessible.role: Accessible.Graphic; Accessible.name: way.says || ""
    Item {
        id: mid
        x: root.origin.x; y: root.origin.y
        StripView { visible: !root.away; thing: root.view; mm: root.s; body: false }
        Rectangle { visible: root.stands; width: 110 * root.s; height: root.foot; x: -width / 2; y: (root.way.high || 0) / 2 * root.s; color: "#1a1d23" }
        Rectangle { visible: root.stands; width: 260 * root.s; height: 12 * root.s; radius: height / 2; x: -width / 2; y: (root.way.high || 0) / 2 * root.s + root.foot - height; color: "#30343d" }
        Rectangle {
            visible: root.body.wide > 0; width: (root.body.wide || 0) * root.s; height: (root.body.high || 0) * root.s; x: (root.body.x || 0) * root.s; y: (root.body.y || 0) * root.s; radius: 4; border.width: 2; border.color: "#5a606c"; color: "#f4101217"
            Txt { anchors.centerIn: parent; visible: parent.width > 130; size: 13; color: T.muted; text: root.body.name || "" }
        }
        Repeater {   // all of the way, also where the strip does not reach
            model: (root.way.lines || []).length
            Rectangle {
                required property int index
                readonly property var line: (root.way.lines || [])[index] || [[0, 0], [0, 0]]
                readonly property real dx: line[1][0] - line[0][0]
                readonly property real dy: line[1][1] - line[0][1]
                x: line[0][0] * root.s; y: line[0][1] * root.s - 1; width: Math.hypot(dx, dy) * root.s; height: 2; color: "#8a909c"; antialiasing: true
                transformOrigin: Item.Left; rotation: Math.atan2(dy, dx) * 180 / Math.PI
            }
        }
        StripView { thing: root.view; mm: root.s; row: root.away ? -1 : 0 }
        Repeater {   // which way it runs
            model: root.view.runs.length
            Rectangle {
                required property int index
                readonly property var run: root.view.runs[index] || {a: [0, 0], b: [0, 0]}
                visible: Math.hypot(run.b[0] - run.a[0], run.b[1] - run.a[1]) * root.s > 44
                x: (run.a[0] + run.b[0]) / 2 * root.s - 9; y: (run.a[1] + run.b[1]) / 2 * root.s - 9; width: 18; height: 18; radius: 9; color: "#101217"; border.width: 1; border.color: T.lamp
                rotation: Math.atan2(run.b[1] - run.a[1], run.b[0] - run.a[0]) * 180 / Math.PI
                Icon { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; name: "chevron-right"; size: 13; ink: T.lamp }
            }
        }
        Rectangle {
            readonly property var at: root.way.end || [0, 0]
            x: at[0] * root.s - 7; y: at[1] * root.s - 7; width: 14; height: 14; radius: 7; color: "#101217"; border.width: 3; border.color: T.lamp
            Rectangle {   // on the screen, as the name of the start is beside it
                visible: root.large; width: end.implicitWidth + 18; height: 24; radius: 12; color: "#f0101217"; border.width: 1; border.color: T.lamp
                x: parent.at[0] > 0 ? -width - 6 : 20; y: parent.at[1] > 0 ? -34 : 24
                Txt { id: end; anchors.centerIn: parent; size: 14; strong: true; color: T.lamp; text: "End" }
            }
        }
        Repeater {
            model: (root.way.corners || []).length
            Rectangle {
                id: dot
                required property int index
                readonly property var one: (root.way.corners || [])[index] || {x: 0, y: 0, corner: "", start: false}
                x: one.x * root.s - 9; y: one.y * root.s - 9; width: 18; height: 18; radius: 9
                color: one.start ? T.lamp : "transparent"; border.width: one.start ? 2 : 0; border.color: "#101217"   // no ring at the others: that would look like something to drag
                visible: one.start || root.placing && (over.containsMouse || !root.way.end || Math.hypot(one.x - root.way.end[0], one.y - root.way.end[1]) * root.s > 16)
                Rectangle {   // what a click there does, in words
                    id: here
                    visible: !dot.one.start && over.enabled; width: does.implicitWidth + 16; height: 24; radius: 6; color: over.containsMouse ? T.lamp : "#23262d"
                    x: dot.one.x > 0 ? 18 - width : 0; y: dot.one.y > 0 ? 20 : -26
                    Txt { id: does; anchors.centerIn: parent; size: 13; color: over.containsMouse ? T.lampInk : T.muted; text: "Start here" }
                }
                MouseArea {
                    id: over
                    enabled: root.placing && dot.one.corner !== ""; visible: enabled
                    anchors.fill: here.visible ? here : parent; anchors.margins: here.visible ? -4 : -8; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Y.setCorner(dot.one.corner)
                    Accessible.role: Accessible.Button; Accessible.name: "Start in the picture: " + dot.one.corner; Accessible.onPressAction: Y.setCorner(dot.one.corner)
                }
                Rectangle {
                    visible: dot.one.start && root.height > 120; width: word.implicitWidth + 18; height: 24; radius: 12; color: T.lamp
                    x: 9 - width / 2; y: dot.one.y > 0 ? 24 : -30
                    Txt { id: word; anchors.centerIn: parent; size: 14; strong: true; color: T.lampInk; text: "Start" }
                }
            }
        }
    }
    Plate { visible: root.caption; anchors.horizontalCenter: parent.horizontalCenter; y: root.large ? 8 : 0; text: root.way.caption || "Seen from the front" }
}
