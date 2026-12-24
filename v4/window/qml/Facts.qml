import QtQuick
import QtQuick.Controls.Basic as C
// Everything known about one device, each group with where it comes from. O.tell(id) says which one.
C.Popup {
    id: root
    function show(id) { O.tell(id); open() }
    parent: C.Overlay.overlay; anchors.centerIn: parent
    width: Math.min(720, parent.width - 48); height: Math.min(parent.height - 96, 640); padding: 20; modal: true; focus: true
    closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutside
    onClosed: O.tell("")
    C.Overlay.modal: Rectangle { color: "#99000000" }
    background: Panel { Rectangle { z: -1; anchors.fill: parent; radius: 12; color: "#14161b" } }
    contentItem: Item {
        Txt { width: parent.width - 330; height: 36; size: 21; strong: true; text: O.name }
        Row { anchors.right: parent.right; spacing: 8
            Btn { sign: "copy"; size: 14; text: "Copy without serial number"; onClicked: O.copy() }
            Btn { flat: true; sign: "x"; hint: "Close"; onClicked: root.close() } }
        Scroll {
            y: 50; width: parent.width + 10; height: parent.height - y; contentHeight: groups.height
            Column {
                id: groups
                width: parent.width - 14; spacing: 16
                Repeater {
                    model: O.facts.length
                    Column {
                        id: group
                        required property int index
                        property var one: O.facts[index] || one
                        width: groups.width; spacing: 4
                        Txt { text: group.one.title; size: 15; strong: true; color: T.lamp; height: 24 }
                        Repeater {
                            model: group.one.rows.length
                            Item {
                                id: row
                                required property int index
                                property var pair: group.one.rows[index] || pair
                                width: group.width; height: value.height
                                Accessible.role: Accessible.StaticText; Accessible.name: pair[0] + ": " + pair[1]
                                Txt { width: 220; height: 22; size: 14; color: T.muted; text: row.pair[0] }
                                Txt { id: value; x: 230; height: Math.max(22, implicitHeight); width: parent.width - x; wrapMode: Text.Wrap; size: 14; text: row.pair[1] }
                            }
                        }
                    }
                }
                Txt { visible: !O.facts.length; size: 15; color: T.muted; text: "Nothing is known about it but its name." }
            }
        }
    }
}
