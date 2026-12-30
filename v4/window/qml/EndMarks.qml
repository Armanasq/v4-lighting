import QtQuick
// Where a strip starts, which way it runs, and where it ends. Start and End can be dragged along the edge.
// `origin` is the middle of the desk in pixels, `s` the pixels per millimetre.
Item {
    id: root
    property var thing                       // of K.things, the chosen strip
    property point origin
    property real s: 1
    property rect bounds                     // where the names must stay
    property bool places: true               // whether its corners show too, where a click starts it. Not where a click chooses lights
    readonly property var ends: K.one.ends || null
    readonly property var turned: { const a = thing.angle * Math.PI / 180; return [Math.cos(a), Math.sin(a)] }
    readonly property var line: thing.line.map(p => Qt.point(origin.x + (thing.x + p[0] * turned[0] - p[1] * turned[1]) * s, origin.y + (thing.y + p[0] * turned[1] + p[1] * turned[0]) * s))
    Repeater {   // which way it runs
        model: Math.max(0, root.line.length - 1)
        Rectangle {
            required property int index
            readonly property point a: root.line[index] || Qt.point(0, 0)
            readonly property point b: root.line[index + 1] || a
            visible: Math.hypot(b.x - a.x, b.y - a.y) > 90
            x: (a.x + b.x) / 2 - 11; y: (a.y + b.y) / 2 - 11; width: 22; height: 22; radius: 11; color: "#101217"; border.width: 1; border.color: T.lamp
            rotation: Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI
            Icon { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; name: "chevron-right"; size: 16; ink: T.lamp }
        }
    }
    Repeater {   // its corners with their numbers in the list, and on an edge a click starts it there
        model: root.places ? (K.one.corners || []).length : 0
        Item {
            id: turn
            required property int index
            readonly property var corner: (K.one.corners || [])[index] || {x: 0, y: 0, rows: [], text: "", corner: ""}
            readonly property bool lit: corner.rows.indexOf(K.litRow) >= 0 || here.containsMouse
            x: root.origin.x + corner.x * root.s - 15; y: root.origin.y + corner.y * root.s - 15; width: 30; height: 30; z: here.containsMouse ? 2 : 0
            Rectangle {
                anchors.centerIn: parent; width: Math.max(24, number.implicitWidth + 12); height: 24; radius: 12; scale: turn.lit ? 1.2 : 1
                color: turn.lit ? T.lamp : "#101217"; border.width: 2; border.color: turn.corner.rows.length ? T.lamp : T.muted
                Txt { id: number; anchors.centerIn: parent; size: 14; strong: true; color: turn.lit ? T.lampInk : T.lamp; text: turn.corner.text }
            }
            Rectangle {
                visible: here.containsMouse; width: words.implicitWidth + 20; height: 26; radius: 13; color: T.lamp
                x: turn.corner.x < 0 ? 36 : -6 - width; y: turn.corner.y < 0 ? 14 : -10
                Txt { id: words; anchors.centerIn: parent; size: 14; strong: true; color: T.lampInk; text: "Start here" }
            }
            MouseArea {
                id: here
                enabled: turn.corner.corner !== ""; visible: enabled; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button; Accessible.name: "Start here in the picture: " + turn.corner.corner; Accessible.onPressAction: K.startCorner(turn.corner.corner)
                onContainsMouseChanged: if (turn.corner.rows.length) K.light(turn.corner.rows[0], containsMouse)
                onClicked: K.startCorner(turn.corner.corner)
            }
        }
    }
    component Grip: MouseArea {
        property var mark
        property point off                   // from the end itself to where it was taken
        property bool moved: false
        hoverEnabled: true; preventStealing: true; cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        onPressed: e => { const p = mapToItem(root, e.x, e.y); off = Qt.point(p.x - mark.at.x, p.y - mark.at.y); moved = false; mark.forceActiveFocus(Qt.MouseFocusReason); K.grabTip(mark.modelData) }
        onPositionChanged: e => {
            if (!pressed) return
            const p = mapToItem(root, e.x, e.y), x = p.x - off.x, y = p.y - off.y
            if (moved || Math.hypot(x - mark.at.x, y - mark.at.y) > 3) { moved = true; K.dragTip((x - root.origin.x) / root.s, (y - root.origin.y) / root.s) }
        }
        onReleased: K.drop()
        onCanceled: K.drop()
    }
    Repeater {
        model: ["end", "start"]              // the start is on top where both meet
        Item {
            id: mark
            required property string modelData
            readonly property bool first: modelData === "start"
            readonly property var tip: root.ends && root.ends[modelData] ? root.ends[modelData] : null
            readonly property point at: tip ? Qt.point(root.origin.x + tip.x * root.s, root.origin.y + tip.y * root.s) : Qt.point(0, 0)
            // The name of the start is beside the desk and that of the end on it, so that they never hide each other.
            readonly property real dx: at.x - root.origin.x
            readonly property real dy: at.y - root.origin.y
            readonly property bool upright: Math.abs(dx) / K.space.width < Math.abs(dy) / K.space.depth
            readonly property real out: first ? 1 : -1
            readonly property real nameX: at.x + (upright ? 0 : Math.sign(dx) * out * (16 + plate.width / 2)) - plate.width / 2
            readonly property real nameY: at.y + (upright ? Math.sign(dy) * out * 29 : 0) - plate.height / 2
            x: at.x - 18; y: at.y - 18; width: 36; height: 36; visible: tip !== null
            activeFocusOnTab: visible
            Accessible.role: Accessible.Slider; Accessible.name: (first ? "Start of the strip, " : "End of the strip, ") + (tip ? tip.says : ""); Accessible.focusable: true
            Keys.onPressed: e => {
                const by = e.modifiers & Qt.ShiftModifier ? 100 : 10, x = (e.key === Qt.Key_Right) - (e.key === Qt.Key_Left), y = (e.key === Qt.Key_Down) - (e.key === Qt.Key_Up)
                if (x || y) { K.slideTip(modelData, x * by, y * by); e.accepted = true }
            }
            Rectangle {
                anchors.centerIn: parent; width: 20; height: 20; radius: 10
                color: mark.first ? T.lamp : "#101217"; border.width: 3; border.color: mark.first ? "#101217" : T.lamp
                Rectangle { anchors.centerIn: parent; width: 28; height: 28; radius: 14; color: "transparent"; border.width: 2; border.color: "white"; visible: mark.activeFocus || dot.containsMouse || dot.pressed }
                Grip { id: dot; mark: mark; anchors.fill: parent; anchors.margins: -8 }
            }
            Rectangle {
                id: plate
                x: Math.max(root.bounds.x, Math.min(mark.nameX, root.bounds.x + root.bounds.width - width)) - mark.x; y: Math.max(root.bounds.y, Math.min(mark.nameY, root.bounds.y + root.bounds.height - height)) - mark.y
                width: word.implicitWidth + 20; height: 26; radius: 13
                color: mark.first ? T.lamp : "#f0101217"; border.width: 1; border.color: T.lamp
                Txt { id: word; anchors.centerIn: parent; size: 14; strong: true; color: mark.first ? T.lampInk : T.lamp; text: mark.first ? "Start" : "End" }
                Grip { mark: mark; anchors.fill: parent }
            }
        }
    }
}
