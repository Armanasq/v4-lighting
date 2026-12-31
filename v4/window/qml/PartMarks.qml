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
    property int telling: -1                 // which of these is pulled or has the keyboard: the lengths beside it and its angle are said
    readonly property var told: {            // [{x, y, text}]
        const one = spots[telling], points = one && list[one.row] ? list[one.row].points : [], found = [], at = one ? one.spot : -1
        if (at < 0) return points.length ? [{x: one.x, y: one.y, text: list[one.row].long, whole: true}] : []
        for (const [a, b] of [[points[at - 1], points[at]], [points[at], points[at + 1]]]) if (a && b)
            found.push({x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, text: K.typed(Math.round(Math.hypot(b.x - a.x, b.y - a.y))) + " " + K.unit})
        if (points[at - 1] && points[at + 1]) {
            const [a, b, c] = [points[at - 1], points[at], points[at + 1]], turn = Math.abs(Math.atan2(c.y - b.y, c.x - b.x) - Math.atan2(a.y - b.y, a.x - b.x)) * 180 / Math.PI
            found.push({x: b.x, y: b.y, text: Math.round(Math.min(turn, 360 - turn)) + "°", own: true})
        }
        return found
    }
    Repeater {
        model: root.told.length
        Rectangle {
            required property int index
            readonly property var one: root.told[index] || {x: 0, y: 0, text: ""}
            x: root.origin.x + one.x * root.s - width / 2; y: root.origin.y + one.y * root.s - height / 2 + (one.own ? -32 : one.whole ? 30 : 0); z: 3   // that of a whole segment not where the handle is that turns the strip
            width: long.implicitWidth + 18; height: 24; radius: 12; color: "#101217"; border.width: 1; border.color: T.lamp
            Txt { id: long; anchors.centerIn: parent; size: 14; strong: true; text: parent.one.text }
        }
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
            onActiveFocusChanged: { if (activeFocus ? root.pulling && !hold.pressed : hold.pressed) return; if (activeFocus) root.telling = index; else if (root.telling === index) root.telling = -1; if (activeFocus && !hold.pressed) Y.choose(one.row, one.spot) }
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
            Rectangle {                      // on the side that the first part does not run to, or the next one where it lies on no other corner or number and is not cut off
                readonly property point spot: {
                    const next = mark.first && root.list.length ? root.list[0].points[1] : null, far = 16 + width / 2
                    if (!next) return Qt.point(0, 0)
                    const dx = next.x - mark.one.x, dy = next.y - mark.one.y, side = dx > 0 ? -far : far, cx = mark.x + 12, cy = mark.y + 12
                    const places = Math.abs(dy) > Math.abs(dx) ? [[0, dy > 0 ? -31 : 31], [side, 0], [-side, 0], [0, dy > 0 ? 31 : -31]] : [[side, 0], [0, 31], [0, -31], [-side, 0]]
                    const inside = places.filter(([x, y]) => cx + x - width / 2 >= root.bounds.x && cx + x + width / 2 <= root.bounds.x + root.bounds.width && cy + y - 13 >= root.bounds.y && cy + y + 13 <= root.bounds.y + root.bounds.height)
                    const free = inside.find(([x, y]) => !root.spots.some((one, i) => i !== mark.index && Math.abs(root.origin.x + one.x * root.s - cx - x) < width / 2 + 12 && Math.abs(root.origin.y + one.y * root.s - cy - y) < 25))
                    return Qt.point(...(free || inside[0] || places[0]))
                }
                visible: mark.first; width: word.implicitWidth + 20; height: 26; radius: 13; color: T.lamp
                x: 12 + spot.x - width / 2; y: 12 + spot.y - 13
                Txt { id: word; anchors.centerIn: parent; size: 14; strong: true; color: T.lampInk; text: "Start" }
            }
            Rectangle { anchors.centerIn: parent; width: 28; height: 28; radius: 14; color: "transparent"; border.width: 2; border.color: "white"; visible: mark.activeFocus || hold.containsMouse || hold.pressed }
            MouseArea {
                id: hold
                property point from
                property point off               // from the corner itself to where it was taken, so that it does not jump
                property bool moved: false
                anchors.fill: parent; anchors.margins: -3; hoverEnabled: true; preventStealing: true; cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                onPressedChanged: { root.pulling = pressed; if (!pressed && !mark.activeFocus && root.telling === mark.index) root.telling = -1 }
                onPressed: e => { from = mapToItem(root, e.x, e.y); off = Qt.point(from.x - mark.x - 12, from.y - mark.y - 12); moved = false; Y.grab(mark.one.row, mark.one.spot); mark.forceActiveFocus(Qt.MouseFocusReason) }
                onPositionChanged: e => {
                    if (!pressed) return
                    const p = mapToItem(root, e.x, e.y)
                    if (!moved && Math.hypot(p.x - from.x, p.y - from.y) < 4) return
                    moved = true
                    const near = e.modifiers & Qt.AltModifier ? 0 : 7 / root.s
                    if (mark.whole) Y.drag((p.x - from.x) / root.s, (p.y - from.y) / root.s, near)
                    else Y.drag((p.x - off.x - root.origin.x) / root.s, (p.y - off.y - root.origin.y) / root.s, near)
                }
                onReleased: K.drop()
                onCanceled: K.drop()
            }
        }
    }
}
