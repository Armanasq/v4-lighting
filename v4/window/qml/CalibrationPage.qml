import QtQuick
// What was measured on each device, what is due, and the test that measures it. One click on Start begins it.
Item {
    id: root
    Component.onCompleted: M.open(true)
    Component.onDestruction: M.open(false)
    readonly property real side: Math.max(380, (width - 64) / 3)
    Row {
        x: 24; y: 74; spacing: 14; height: 40
        Btn { anchors.verticalCenter: parent.verticalCenter; sign: "chevron-left"; hint: "All gear"; onClicked: window.go("gear") }
        Txt { height: parent.height; text: "Calibration"; size: 25; strong: true }
        Txt { height: parent.height; size: 15; color: T.muted; text: !M.groups.length ? "" : M.due ? "Something is due" : "Nothing is due" }
    }
    Row {
        y: 76; anchors.right: parent.right; anchors.rightMargin: 24; spacing: 8
        Btn { visible: M.undoText !== "" && !M.session.id; sign: "undo-2"; text: "Take it back"; hint: M.undoText; onClicked: M.undo() }
        Btn { visible: M.groups.length > 0; sign: "copy"; text: "Copy all as text"; hint: "The names and what was measured, without serial numbers"; onClicked: M.copy() }
    }
    Scroll {
        x: 24; y: 128; width: root.width - (test.visible ? 64 + root.side : 48); height: root.height - y - 24; contentHeight: list.height
        Column {
            id: list
            width: parent.width - 10; spacing: 16
            Txt { visible: !M.groups.length; width: parent.width; height: 120; wrapMode: Text.WordWrap; size: 17; color: T.muted; text: D.off ? "The lights are off. Turn them on, then what can be calibrated is listed here." : K.things.length ? "None of the lights that are on can be calibrated." : "No light is connected that could be calibrated. As soon as one is lit, it is listed here." }
            Repeater {
                model: M.groups.length
                Item {
                    id: block
                    required property int index
                    property var group: M.groups[index] || group
                    width: list.width; height: rows.height + 32
                    Panel { anchors.fill: parent }
                    Column {
                        id: rows
                        x: 18; y: 14; width: parent.width - 36; spacing: 14
                        Txt { text: block.group.name; size: 19; strong: true; height: 26 }
                        Repeater { model: block.group.items.length; CalibrationRow { required property int index; item: block.group.items[index] || item; width: rows.width } }
                    }
                }
            }
        }
    }
    CalibrationTest { id: test; visible: M.groups.length > 0 || !!M.session.id; x: root.width - 24 - root.side; y: 128; width: root.side; height: M.session.id ? root.height - y - 24 : Math.min(needs, root.height - y - 24) }
    Txt { x: 24; y: root.height - 24; height: 22; size: 14; color: D.messageIsTrouble ? T.warn : T.muted; text: D.message; Accessible.role: Accessible.StaticText; Accessible.name: text }
}
