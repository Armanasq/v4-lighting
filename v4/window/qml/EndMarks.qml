import QtQuick
// Where a strip starts, which way it runs, and where it ends. Start and End can be dragged along the edge, and its corners anywhere.
// `origin` is the middle of the desk in pixels, `s` the pixels per millimetre.
Item {
    id: root
    property var thing                       // of K.things, the chosen strip
    property point origin
    property real s: 1
    property rect bounds                     // where the names must stay
    property bool places: true               // whether its corners show too, where a click starts it. Not where a click chooses lights
    property var shun: null                  // the middle of the handle that turns it, which a name must not lie on
    property bool pulling: false
    property int kept: 0                     // how many corners there were when one was taken: pulled off its edge it has fewer, and another number of them would end the drag
    property int telling: -1                 // the row, as in the list, whose straight parts say how long they are: of what is pulled or has the keyboard
    Component.onDestruction: if (pulling) K.drop()   // another page came by a key while the mouse held something
    readonly property var ends: K.one.ends || null
    readonly property var turned: { const a = thing.angle * Math.PI / 180; return [Math.cos(a), Math.sin(a)] }
    readonly property var line: thing.line.map(p => Qt.point(origin.x + (thing.x + p[0] * turned[0] - p[1] * turned[1]) * s, origin.y + (thing.y + p[0] * turned[1] + p[1] * turned[0]) * s))
    Repeater {   // which way it runs, or how long its parts are
        model: Math.max(0, root.line.length - 1)
        Rectangle {
            required property int index
            readonly property point a: root.line[index] || Qt.point(0, 0)
            readonly property point b: root.line[index + 1] || a
            readonly property real far: Math.hypot(b.x - a.x, b.y - a.y)
            readonly property bool says: root.telling >= 0 && (index === root.telling || index === root.telling - 1)
            readonly property real aside: says && (far < long.implicitWidth + 60 || root.line.length < 3) ? 26 : 0   // beside a short part, not over its corners, and not where the handle of a straight one is
            visible: says || far > 90; z: says ? 1 : 0
            x: (a.x + b.x) / 2 - width / 2 - (b.y - a.y) / (far || 1) * (aside && width / 2 + 12); y: (a.y + b.y) / 2 - height / 2 + (b.x - a.x) / (far || 1) * aside
            width: says ? long.implicitWidth + 18 : 22; height: says ? 24 : 22; radius: height / 2; color: "#101217"; border.width: 1; border.color: T.lamp
            Icon { visible: !parent.says; anchors.centerIn: parent; name: "chevron-right"; size: 16; ink: T.lamp; rotation: Math.atan2(parent.b.y - parent.a.y, parent.b.x - parent.a.x) * 180 / Math.PI }
            Txt { id: long; visible: parent.says; anchors.centerIn: parent; size: 14; strong: true; text: K.typed(Math.round(parent.far / root.s)) + " " + K.unit }
        }
    }
    Repeater {   // its corners with their numbers in the list. They can be pulled, and on an edge a click starts it there
        model: root.places ? Math.max(root.kept, (K.one.corners || []).length) : 0
        Item {
            id: turn
            required property int index
            visible: index < (K.one.corners || []).length
            readonly property var corner: (K.one.corners || [])[index] || {x: 0, y: 0, rows: [], text: "", corner: ""}
            readonly property int row: corner.rows.length ? corner.rows[0] : 0    // 0: the strip does not pass it
            readonly property bool edged: corner.corner !== ""
            readonly property bool lit: corner.rows.indexOf(K.litRow) >= 0 || here.containsMouse || here.moved
            x: root.origin.x + corner.x * root.s - 15; y: root.origin.y + corner.y * root.s - 15; width: 30; height: 30; z: here.containsMouse || activeFocus ? 2 : 0
            activeFocusOnTab: true
            onActiveFocusChanged: { if (row) K.light(row, activeFocus); if (activeFocus) root.telling = row || -1; else if (root.telling === row) root.telling = -1 }
            Accessible.role: Accessible.Button; Accessible.focusable: true; Accessible.onPressAction: if (edged) K.startCorner(corner.corner)
            Accessible.name: edged ? "Start here in the picture: " + corner.corner : "Corner " + corner.text + " in the picture, " + K.typed(corner.x) + ", " + K.typed(corner.y) + " " + K.unit + " from the middle of the desk"
            Accessible.description: (row ? "Arrow keys move it by 10 mm, with Shift by 100" : "") + (row && !edged ? ". Delete removes it" : "")
            Keys.onPressed: e => {
                const by = e.modifiers & Qt.ShiftModifier ? 100 : 10, x = (e.key === Qt.Key_Right) - (e.key === Qt.Key_Left), y = (e.key === Qt.Key_Down) - (e.key === Qt.Key_Up)
                if ((x || y) && row) K.nudgeCorner(row - 1, x * by, y * by)
                else if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter || e.key === Qt.Key_Space) && edged) K.startCorner(corner.corner)
                else if ((e.key === Qt.Key_Delete || e.key === Qt.Key_Backspace) && row && !edged) K.removeCorner(row - 1)
                else return
                e.accepted = true
            }
            Rectangle {
                readonly property real size: turn.row || turn.lit || turn.activeFocus ? 24 : 12   // small where the strip does not pass: it is only a place to start at
                anchors.centerIn: parent; width: Math.max(size, number.implicitWidth + 12); height: size; radius: size / 2; scale: turn.lit ? 1.2 : 1
                color: turn.lit ? T.lamp : "#101217"; border.width: 2; border.color: turn.row ? T.lamp : T.muted
                Txt { id: number; anchors.centerIn: parent; size: 14; strong: true; color: turn.lit ? T.lampInk : T.lamp; text: turn.corner.text }
            }
            Rectangle { visible: turn.activeFocus; anchors.centerIn: parent; width: 36; height: 36; radius: 18; color: "transparent"; border.width: 2; border.color: "white" }
            Rectangle {
                visible: here.containsMouse && !here.pressed && turn.edged; width: words.implicitWidth + 20; height: 26; radius: 13; color: T.lamp
                x: turn.corner.x < 0 ? 36 : -6 - width; y: turn.corner.y < 0 ? 14 : -10
                Txt { id: words; anchors.centerIn: parent; size: 14; strong: true; color: T.lampInk; text: turn.row ? "Click: start here. Drag: bend it" : "Start here" }
            }
            MouseArea {
                id: here
                property point from
                property point off               // from the corner itself to where it was taken, so that it does not jump
                property bool moved: false
                function let_go() { if (moved) K.drop(); moved = root.pulling = false; root.telling = -1; Qt.callLater(() => root.kept = 0) }
                anchors.fill: parent; hoverEnabled: true; preventStealing: true; cursorShape: moved ? Qt.ClosedHandCursor : turn.row ? Qt.OpenHandCursor : Qt.PointingHandCursor
                onContainsMouseChanged: if (turn.row) K.light(turn.row, containsMouse)
                onPressed: e => { from = mapToItem(root, e.x, e.y); off = Qt.point(from.x - turn.x - 15, from.y - turn.y - 15); moved = false }
                onPositionChanged: e => {
                    if (!pressed || !turn.row) return
                    const p = mapToItem(root, e.x, e.y)
                    if (!moved) { if (Math.hypot(p.x - from.x, p.y - from.y) < 4) return; moved = root.pulling = true; root.kept = K.one.corners.length; K.grabCorner(turn.row - 1); root.telling = turn.row }
                    K.dragCorner((p.x - off.x - root.origin.x) / root.s, (p.y - off.y - root.origin.y) / root.s, e.modifiers & Qt.AltModifier ? 0 : 7 / root.s)
                }
                onReleased: { const still = !moved; let_go(); if (still) { if (turn.edged && containsMouse) K.startCorner(turn.corner.corner); else turn.forceActiveFocus(Qt.MouseFocusReason) } }
                onCanceled: let_go()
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
        onPressedChanged: { root.pulling = pressed; root.telling = pressed || mark.activeFocus ? mark.row : -1 }
        onReleased: K.drop()
        onCanceled: K.drop()
    }
    Repeater { id: names
        model: ["end", "start"]              // the start is on top where both meet
        Item {
            id: mark
            required property string modelData
            readonly property bool first: modelData === "start"
            readonly property int row: first ? 0 : root.line.length - 1
            readonly property var tip: root.ends && root.ends[modelData] ? root.ends[modelData] : null
            readonly property point at: tip ? Qt.point(root.origin.x + tip.x * root.s, root.origin.y + tip.y * root.s) : Qt.point(0, 0)
            // The name of the start is beside the desk and that of the end on it, so that they never hide each other.
            readonly property real dx: at.x - root.origin.x
            readonly property real dy: at.y - root.origin.y
            readonly property bool upright: Math.abs(dx) / K.space.width < Math.abs(dy) / K.space.depth
            readonly property int way: Math.sign(upright ? dy : dx) * (first ? 1 : -1) || 1
            readonly property point name: {      // the middle of it: there, or where it has room and hides neither the handle nor the other end
                const wide = plate.width / 2, side = Math.sign(dx) || 1, on = root.bounds, far = root.ends && root.ends[first ? "end" : "start"], last = first && names.itemAt(0) ? names.itemAt(0).name : null
                const apart = (p, x, y, across, down) => Math.abs(p.x - x) >= wide + across || Math.abs(p.y - y) >= 13 + down
                const found = (upright ? [[0, way], [0, -way], [side, 0], [-side, 0]] : [[way, 0], [-way, 0], [0, -1], [0, 1]]).map(([x, y]) => Qt.point(at.x + x * (16 + wide), at.y + y * 29))
                return found.find(p => p.x - wide >= on.x && p.x + wide <= on.x + on.width && p.y - 13 >= on.y && p.y + 13 <= on.y + on.height && (!root.shun || apart(p, root.shun.x, root.shun.y, 16, 16))
                    && (!far || apart(p, root.origin.x + far.x * root.s, root.origin.y + far.y * root.s, 12, 12)) && (!last || apart(p, last.x, last.y, 30, 13))) || found[0]
            }
            x: at.x - 18; y: at.y - 18; width: 36; height: 36; visible: tip !== null
            activeFocusOnTab: visible
            onActiveFocusChanged: root.telling = activeFocus ? row : -1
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
                x: Math.max(root.bounds.x, Math.min(mark.name.x - width / 2, root.bounds.x + root.bounds.width - width)) - mark.x; y: Math.max(root.bounds.y, Math.min(mark.name.y - height / 2, root.bounds.y + root.bounds.height - height)) - mark.y
                width: word.implicitWidth + 20; height: 26; radius: 13
                color: mark.first ? T.lamp : "#f0101217"; border.width: 1; border.color: T.lamp
                Txt { id: word; anchors.centerIn: parent; size: 14; strong: true; color: mark.first ? T.lampInk : T.lamp; text: mark.first ? "Start" : "End" }
                Grip { mark: mark; anchors.fill: parent }
            }
        }
    }
}
