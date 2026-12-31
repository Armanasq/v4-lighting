import QtQuick
// The segments of the chosen strip in the picture: their corners, and a number on each to move all of it.
// `origin` is the middle of the desk in pixels, `s` the pixels per millimetre.
Item {
    id: root
    property point origin
    property real s: 1
    property rect bounds                     // where the name must stay
    property bool pulling: false
    Component.onDestruction: if (pulling) K.drop()   // another page came by a key while the mouse held something
    readonly property var list: Y.now.list || []
    readonly property var spots: {           // the segments themselves, spot -1, and their corners
        const found = []
        list.forEach((part, row) => {
            const p = part.points
            found.push({row: row, spot: -1, x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2, chosen: part.chosen && Y.now.point < 0, says: part.says})
            p.forEach((at, i) => found.push({row: row, spot: i, x: at.x, y: at.y, chosen: at.chosen, says: "Corner " + (i + 1) + " of segment " + part.number + ", " + K.typed(at.x) + ", " + K.typed(at.y) + " " + K.unit + " from the middle of the desk"}))
        })
        return found
    }
    Repeater {
        model: root.spots.length             // a number, as a new list would end a drag
        Item {
            id: mark
            required property int index
            readonly property var one: root.spots[index] || {row: 0, spot: 0, x: 0, y: 0, chosen: false, says: ""}
            readonly property bool whole: one.spot < 0
            readonly property bool first: one.spot === 0 && one.row === 0
            x: root.origin.x + one.x * root.s - 12; y: root.origin.y + one.y * root.s - 12; width: 24; height: 24; z: one.chosen ? 2 : whole ? 0 : 1
            activeFocusOnTab: true
            Accessible.role: Accessible.Slider; Accessible.name: one.says; Accessible.description: "Arrow keys move it by 10 mm, with Shift by 100"; Accessible.focusable: true
            onActiveFocusChanged: if (activeFocus && !hold.pressed) Y.choose(one.row, one.spot)
            Keys.onPressed: e => {
                const by = e.modifiers & Qt.ShiftModifier ? 100 : 10, x = (e.key === Qt.Key_Right) - (e.key === Qt.Key_Left), y = (e.key === Qt.Key_Down) - (e.key === Qt.Key_Up)
                if (x || y) Y.nudge(one.row, one.spot, x * by, y * by)
                else if (e.key === Qt.Key_Delete && !whole) Y.removePoint()
                else return
                e.accepted = true
            }
            Rectangle {
                anchors.centerIn: parent; width: mark.whole ? 24 : mark.first ? 18 : 14; height: width; radius: mark.whole || mark.first ? width / 2 : 3
                color: mark.one.chosen || mark.first ? T.lamp : "#101217"; border.width: 2; border.color: mark.first && !mark.one.chosen ? "#101217" : T.lamp
                Txt { visible: mark.whole; anchors.centerIn: parent; size: 14; strong: true; color: mark.one.chosen ? T.lampInk : T.lamp; text: mark.one.row + 1 }
            }
            Rectangle { anchors.centerIn: parent; width: 28; height: 28; radius: 14; color: "transparent"; border.width: 2; border.color: "white"; visible: mark.activeFocus || hold.containsMouse || hold.pressed }
            MouseArea {
                id: hold
                property point from
                property bool moved: false
                anchors.fill: parent; anchors.margins: -3; hoverEnabled: true; preventStealing: true; cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                onPressedChanged: root.pulling = pressed
                onPressed: e => { from = mapToItem(root, e.x, e.y); moved = false; Y.grab(mark.one.row, mark.one.spot); mark.forceActiveFocus(Qt.MouseFocusReason) }
                onPositionChanged: e => {
                    if (!pressed) return
                    const p = mapToItem(root, e.x, e.y)
                    if (!moved && Math.hypot(p.x - from.x, p.y - from.y) < 4) return
                    moved = true
                    if (mark.whole) Y.drag((p.x - from.x) / root.s, (p.y - from.y) / root.s, 7 / root.s)
                    else Y.drag((p.x - root.origin.x) / root.s, (p.y - root.origin.y) / root.s, 7 / root.s)
                }
                onReleased: K.drop()
                onCanceled: K.drop()
            }
        }
    }
}
