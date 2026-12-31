import QtQuick
// The segments of the chosen strip in the order of its data line, and the numbers of the one that is chosen here.
Column {
    id: root
    readonly property var way: Y.now
    readonly property var list: way.list || []
    readonly property var one: way.one || {number: 1, points: [], texts: {}, on: "", aim: ""}
    readonly property var texts: way.texts || {}
    readonly property bool spot: way.point >= 0
    readonly property real step: 46
    spacing: 8
    function follow(row) { Qt.callLater(() => { const item = rows.itemAt(row); if (item) item.forceActiveFocus(Qt.TabFocusReason) }) }
    Txt { text: "Segments"; size: 16; strong: true; height: 24 }
    Txt { width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.muted; text: "In the order of the data line. Drag their corners in the picture." }
    Item {
        width: parent.width; height: root.list.length * root.step - 4
        Repeater {
            id: rows
            model: root.list.length
            Rectangle {
                id: line
                required property int index
                readonly property var part: root.list[index] || {number: 0, on: "", long: "", lights: 0, gap: "", says: "", chosen: false}
                y: index * root.step; width: parent.width; height: root.step - 4; radius: 8
                color: part.chosen ? "#2cffdf9e" : "#14ffffff"; border.width: activeFocus ? 2 : 1; border.color: part.chosen || activeFocus ? T.lamp : "#1effffff"
                activeFocusOnTab: true
                Accessible.role: Accessible.ListItem; Accessible.name: part.says; Accessible.description: "Space chooses it, Up and Down move it"; Accessible.focusable: true; Accessible.selected: part.chosen
                Accessible.onPressAction: Y.choose(index, -1)
                Keys.onPressed: e => {
                    const by = e.key === Qt.Key_Down ? 1 : e.key === Qt.Key_Up ? -1 : 0
                    if (by) { Y.choose(index, -1); root.follow(Y.move(by)) }
                    else if (e.key === Qt.Key_Space || e.key === Qt.Key_Return || e.key === Qt.Key_Enter) Y.choose(index, -1)
                    else if (e.key === Qt.Key_Delete) { Y.choose(index, -1); Y.remove(); root.follow(Math.max(0, index - 1)) }
                    else return
                    e.accepted = true
                }
                TapHandler { onTapped: { line.forceActiveFocus(Qt.MouseFocusReason); Y.choose(line.index, -1) } }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                Rectangle {
                    x: 9; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; radius: 12; color: line.part.chosen ? T.lamp : "#101217"; border.width: 2; border.color: T.lamp
                    Txt { anchors.centerIn: parent; size: 14; strong: true; color: line.part.chosen ? T.lampInk : T.lamp; text: line.part.number }
                }
                Column {
                    x: 42; width: parent.width - 48; anchors.verticalCenter: parent.verticalCenter
                    Txt { width: parent.width; text: line.part.on; size: 14; strong: true; height: 18 }
                    Txt { width: parent.width; text: line.part.long + ", " + line.part.lights + (line.part.lights === 1 ? " light" : " lights") + (line.part.gap ? ", after a gap of " + line.part.gap : ""); size: 13; color: T.muted; height: 17 }
                }
            }
        }
    }
    Flow { width: parent.width; spacing: 6
        Btn { height: 32; size: 14; sign: "plus"; iconSize: 16; text: "Add"; hint: "A segment behind the end of the last one"; onClicked: Y.add() }
        Btn { height: 32; size: 14; text: "Split"; hint: root.spot ? "At the chosen corner" : "In its middle"; onClicked: Y.split() }
        Btn { width: 32; height: 32; sign: "arrow-up"; iconSize: 16; hint: "Earlier on the data line"; enabled: root.way.row > 0; onClicked: Y.move(-1) }
        Btn { width: 32; height: 32; sign: "arrow-down"; iconSize: 16; hint: "Later on the data line"; enabled: root.way.row < root.list.length - 1; onClicked: Y.move(1) }
        Btn { width: 32; height: 32; sign: "refresh-cw"; iconSize: 16; hint: "Turn its direction"; onClicked: Y.reverse() }
        Btn { width: 32; height: 32; sign: "eye"; iconSize: 16; hint: "Blink this segment white for 5 seconds"; enabled: root.one.lights > 0; onClicked: Y.show() }
        Btn { width: 32; height: 32; sign: "trash-2"; iconSize: 16; hint: "Remove this segment"; enabled: root.list.length > 1; onClicked: Y.remove() }
    }
    Txt { visible: !!root.way.trouble; width: parent.width; wrapMode: Text.WordWrap; size: 14; color: T.warn; text: root.way.trouble || ""; Accessible.role: Accessible.StaticText; Accessible.name: text }
    Btn { visible: !!root.way.wayText; height: 32; size: 14; text: "Use " + (root.way.wayText || ""); hint: "The strip is as long as its segments"; onClicked: Y.fitLength() }
    Txt { text: "Segment " + root.one.number; size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom; Accessible.role: Accessible.Heading; Accessible.name: text }
    Choice { width: parent.width; height: 34; say: "Surface of segment " + root.one.number; value: root.one.on; options: Y.surfaces; onPicked: n => Y.setOn(n) }
    Row { spacing: 8
        Txt { text: "It shines"; size: 14; color: T.muted; height: 34; width: 88 }
        Choice { width: root.width - 96; height: 34; say: "Segment " + root.one.number + " shines"; value: root.one.aim; options: Y.aims; onPicked: n => Y.setAim(n) }
    }
    Field { width: parent.width; label: "Length"; labelWidth: 112; say: "Length of segment " + root.one.number; value: root.one.texts.length || ""; unit: K.unit; onEntered: t => Y.setNumber("length", t) }
    Field { visible: root.way.able === true; width: parent.width; label: "Lights"; labelWidth: 112; say: "Lights on segment " + root.one.number; value: root.one.texts.lights || ""; onEntered: t => Y.setNumber("lights", t) }
    Field { visible: root.way.able === true; width: parent.width; label: "Lights per metre"; labelWidth: 112; say: "Lights per metre on segment " + root.one.number; value: root.one.texts.density || ""; onEntered: t => Y.setNumber("density", t) }
    Btn { visible: root.way.able === true && root.one.said === true; height: 32; size: 14; text: "Share the lights by length"; hint: "This segment has as many as its part of the length again"; onClicked: Y.setNumber("lights", "") }
    Field { width: parent.width; label: "Height"; labelWidth: 112; say: "Height of segment " + root.one.number + " above the desk"; value: root.texts.height || ""; unit: K.unit; onEntered: t => Y.setNumber("height", t) }
    Txt { visible: root.spot; text: "Corner " + (root.way.point + 1) + " of " + root.one.points.length; size: 14; color: T.muted; height: 24; verticalAlignment: Text.AlignBottom; Accessible.role: Accessible.Heading; Accessible.name: text }
    Field { visible: root.spot; width: parent.width; label: "To the right"; labelWidth: 112; say: "Corner, right of the middle of the desk"; value: root.texts.x || ""; unit: K.unit; onEntered: t => Y.setNumber("x", t) }
    Field { visible: root.spot; width: parent.width; label: "Toward you"; labelWidth: 112; say: "Corner, from the middle of the desk toward you"; value: root.texts.y || ""; unit: K.unit; onEntered: t => Y.setNumber("y", t) }
    Field { visible: root.spot; width: parent.width; label: "Height"; labelWidth: 112; say: "Corner, height above the desk"; value: root.texts.z || ""; unit: K.unit; onEntered: t => Y.setNumber("z", t) }
    Flow { width: parent.width; spacing: 6
        Btn { height: 32; size: 14; sign: "plus"; iconSize: 16; text: "Add a corner"; hint: "Then drag it in the picture"; onClicked: Y.addPoint() }
        Btn { visible: root.spot; enabled: root.one.points.length > 2; height: 32; size: 14; text: "Remove corner"; onClicked: Y.removePoint() }
        Btn { height: 32; size: 14; text: "One piece again"; hint: "All of it along the edge of the desk"; onClicked: Y.onePiece() }
    }
}
