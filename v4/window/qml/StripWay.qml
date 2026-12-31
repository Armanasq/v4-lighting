import QtQuick
// The way of the chosen strip as a list: its start, its corners in the order it passes them, its end. Rows can be dragged.
Column {
    id: root
    readonly property var way: K.one.way || []
    readonly property var ends: K.one.ends || {}
    readonly property bool edged: !!ends.edge
    readonly property real step: 46
    spacing: 8
    function title(row) { return row === 0 ? "Start" : row > way.length ? "End" : edged ? way[row - 1].name : "Corner " + row }
    function where(row) { return row === 0 ? (ends.start || {}).short || "" : "After " + (row > way.length ? ends.laidText || "" : way[row - 1].at + " " + K.unit) }
    component Badge: Rectangle {
        property int row
        property bool lit: false
        width: 24; height: 24; radius: 12; border.width: row === 0 || lit ? 0 : 2; border.color: T.lamp
        color: row === 0 || lit ? T.lamp : "#101217"
        Txt { anchors.centerIn: parent; size: 14; strong: true; visible: parent.row > 0 && parent.row <= root.way.length; color: parent.lit ? T.lampInk : T.lamp; text: parent.row }
    }
    Txt { text: "The strip's way"; size: 16; strong: true; height: 24 }
    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: root.edged ? "Drag a row to start at another corner or run the other way round. In the picture, pull a corner to take it off the edge." : "Pull its corners in the picture, or type how far along each one is." }
    Item {
        width: parent.width; height: (root.way.length + 2) * root.step - 4
        MouseArea {                          // under the rows, because they are made anew while one is dragged
            id: drag
            property int row: -1
            property int to: -1
            property string taken
            property real first
            property int over: -1
            anchors.fill: parent; hoverEnabled: true; preventStealing: true; cursorShape: row >= 0 ? Qt.ClosedHandCursor : Qt.OpenHandCursor
            function at(y) { return Math.max(0, Math.min(root.way.length + 1, Math.floor(y / root.step))) }
            onPressed: e => first = e.y
            onPositionChanged: e => {
                if (pressed && row < 0 && Math.abs(e.y - first) > 5) { row = to = at(first); taken = root.title(row); K.light(over, false); K.grabRow(row) }
                if (row < 0) { over = at(e.y); K.light(over, true); return }
                const goal = at(e.y)
                if (goal !== to) { to = goal; K.moveRow(goal) }
            }
            function end() { if (row >= 0) K.dropRow(); row = to = -1 }
            onReleased: end()
            onCanceled: end()
            onExited: K.light(over, false)
        }
        Repeater {
            id: rows
            model: root.way.length + 2
            Rectangle {
                id: line
                required property int index
                readonly property bool corner: index > 0 && index <= root.way.length
                readonly property bool lit: K.litRow === index || activeFocus
                y: index * root.step; width: parent.width; height: root.step - 4; radius: 8
                color: lit ? "#2cffdf9e" : "#14ffffff"; border.width: activeFocus ? 2 : 1; border.color: lit ? T.lamp : "#1effffff"
                activeFocusOnTab: true
                Accessible.role: Accessible.ListItem; Accessible.name: root.title(index) + ", " + (index ? root.where(index).toLowerCase() : (root.ends.start || {}).says || ""); Accessible.description: "Up and Down move it"; Accessible.focusable: true
                onActiveFocusChanged: K.light(index, activeFocus)
                Keys.onPressed: e => {
                    const by = e.key === Qt.Key_Down ? 1 : e.key === Qt.Key_Up ? -1 : 0
                    if (!by) return
                    const now = K.shiftRow(index, by)
                    Qt.callLater(() => { const row = rows.itemAt(now); if (row) row.forceActiveFocus(Qt.TabFocusReason) })
                    e.accepted = true
                }
                Icon { x: 3; anchors.verticalCenter: parent.verticalCenter; name: "grip-vertical"; size: 18; ink: T.muted }
                Badge { x: 23; anchors.verticalCenter: parent.verticalCenter; row: line.index; lit: line.lit && line.corner }
                Column {
                    visible: root.edged || !line.corner; x: 55; anchors.verticalCenter: parent.verticalCenter
                    Txt { text: root.title(line.index); size: 14; strong: true; height: 18 }
                    Txt { text: root.where(line.index); size: 13; color: T.muted; height: 17 }
                }
                Btn { visible: root.edged && line.corner; x: parent.width - width - 5; anchors.verticalCenter: parent.verticalCenter; height: 30; size: 13; text: "Start here"; hint: "At the " + root.title(line.index).toLowerCase(); onClicked: K.startHere(line.index) }
                Loader {
                    active: !root.edged && line.corner; x: 53; anchors.verticalCenter: parent.verticalCenter
                    sourceComponent: Row {
                        spacing: 3
                        readonly property var bend: root.way[line.index - 1] || {at: "", right: true}
                        Field { width: 84; labelWidth: 0; say: "Corner " + line.index + " at"; value: parent.bend.at; unit: K.unit; onEntered: t => K.setCorner(line.index - 1, t) }
                        Btn { width: 32; height: 32; sign: parent.bend.right ? "rotate-cw" : "rotate-ccw"; iconSize: 16; hint: "Corner " + line.index + " turns " + (parent.bend.right ? "right" : "left"); onClicked: K.flipCorner(line.index - 1) }
                        Btn { width: 32; height: 32; sign: "map-pin"; iconSize: 16; hint: "Start here, at corner " + line.index; onClicked: K.startHere(line.index) }
                        Btn { width: 32; height: 32; flat: true; sign: "trash-2"; iconSize: 16; hint: "Remove corner " + line.index; onClicked: K.removeCorner(line.index - 1) }
                    }
                }
            }
        }
        Rectangle {                          // the row in the hand
            visible: drag.row >= 0; y: Math.max(-6, Math.min(drag.mouseY - 21, parent.height - 36)); width: parent.width; height: 42; radius: 8; color: "#f0302a1e"; border.width: 2; border.color: T.lamp
            Icon { x: 3; anchors.verticalCenter: parent.verticalCenter; name: "grip-vertical"; size: 18; ink: T.lamp }
            Txt { x: 30; anchors.verticalCenter: parent.verticalCenter; size: 14; strong: true; text: drag.taken }
        }
    }
    Btn { height: 32; size: 14; text: "Divide into segments"; hint: "Straight parts one by one, each on its own surface, with cables between them"; onClicked: Y.toSegments() }
    Btn { visible: !root.edged; height: 32; size: 14; sign: "plus"; iconSize: 16; text: "Add a corner"; hint: "Then drag it in the picture"; onClicked: K.addCorner() }
}
