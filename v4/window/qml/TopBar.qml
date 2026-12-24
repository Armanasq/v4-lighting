import QtQuick
import QtQuick.Controls.Basic as C
// Always in reach: the profile, undo, brightness, and all lights on or off.
Item {
    id: root
    height: 60; z: 10
    function pick(name) { list.close(); D.show(name) }      // not in the entry itself, which is gone once the list is closed
    Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: "#f01a1d23" } GradientStop { position: 1; color: "#e60d0f13" } } }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#2effffff" }
    Row {
        x: 24; height: parent.height; spacing: 10
        Segment { anchors.verticalCenter: parent.verticalCenter; height: 38; size: 15; value: D.page.id ? "" : window.place; options: [{name: "gear", label: "Gear"}, {name: "desk", label: "Desk"}].concat(R.able ? [{name: "room", label: "Room"}] : []); onPicked: n => window.go(n) }
        Rectangle { id: lamp; Accessible.role: Accessible.StaticText; Accessible.name: D.status.text; width: 9; height: 9; radius: 5; anchors.verticalCenter: parent.verticalCenter; color: D.status.good ? D.status.busy ? T.muted : T.lamp : T.warn }
        Txt { visible: lamp.x + 19 + implicitWidth + 24 + 14 < middle.x; height: parent.height; text: D.status.text; color: D.status.good ? T.muted : T.warn; size: 15 }
    }
    Row {
        id: middle
        x: Math.min((root.width - width) / 2, always.x - width - 14); height: parent.height; spacing: 6
        Btn { flat: true; sign: "chevron-left"; hint: "Previous profile"; anchors.verticalCenter: parent.verticalCenter; onClicked: D.step(-1) }
        C.AbstractButton {
            id: profile
            width: 300; height: 42; anchors.verticalCenter: parent.verticalCenter
            Accessible.name: "Profile " + D.current; Accessible.description: "Opens the list of profiles"
            onClicked: list.visible ? list.close() : list.open()
            HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
            background: Rectangle { radius: 10; color: T.well; border.width: profile.visualFocus ? 2 : 1; border.color: over.hovered || profile.visualFocus || list.visible ? T.lamp : "#3affffff" }
            contentItem: Item {
                Txt { y: 3; anchors.horizontalCenter: parent.horizontalCenter; width: Math.min(implicitWidth, 230); text: D.current; size: 17; strong: true; height: 22 }
                Strip { y: 28; x: 16; width: 268; height: 5; colors: D.currentColors }
                Icon { name: "chevron-down"; size: 16; ink: T.muted; x: parent.width - 28; y: 7 }
            }
            C.Popup {
                id: list
                y: 48; width: 300; height: Math.min(D.profiles.length * 46 + 16, 520); padding: 8
                closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutsideParent
                enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: T.quick } }
                background: Panel {}
                contentItem: ListView {
                    clip: true; model: list.visible ? D.profiles : []; boundsBehavior: Flickable.StopAtBounds
                    delegate: C.AbstractButton {
                        required property var modelData
                        width: ListView.view.width; height: 46
                        Accessible.name: modelData.name
                        onClicked: root.pick(modelData.name)
                        HoverHandler { id: hot; cursorShape: Qt.PointingHandCursor }
                        background: Rectangle { radius: 8; color: modelData.name === D.current ? "#26ffdf9e" : hot.hovered ? "#16ffffff" : "transparent"; border.width: visualFocus ? 2 : 0; border.color: T.lamp }
                        contentItem: Item {
                            Txt { x: 12; y: 6; width: parent.width - 48; height: 20; text: modelData.name; strong: modelData.name === D.current; color: modelData.name === D.current ? T.lamp : T.text }
                            Strip { x: 12; y: 31; width: parent.width - 24; height: 4; colors: modelData.colors }
                            Icon { visible: modelData.favorite; name: "star"; size: 14; ink: T.lamp; x: parent.width - 28; y: 9 }
                        }
                    }
                }
            }
        }
        Btn { flat: true; sign: "chevron-right"; hint: "Next profile"; anchors.verticalCenter: parent.verticalCenter; onClicked: D.step(1) }
    }
    Row {
        id: always
        anchors.right: parent.right; anchors.rightMargin: 24; anchors.verticalCenter: parent.verticalCenter; spacing: 6
        Btn { flat: true; sign: "undo-2"; hint: D.undoText ? "Undo: " + D.undoText : "Nothing to undo"; enabled: D.undoText !== ""; onClicked: D.undo() }
        Btn { flat: true; sign: "redo-2"; hint: D.redoText ? "Do again: " + D.redoText : "Nothing to do again"; enabled: D.redoText !== ""; onClicked: D.redo() }
        Item { width: 8; height: 1 }
        Icon { name: "sun"; ink: T.lamp; size: 19; anchors.verticalCenter: parent.verticalCenter }
        Fader { width: 150; from: 0; to: 100; stepSize: 1; value: D.brightness; say: "Brightness of all lights"; anchors.verticalCenter: parent.verticalCenter; onChanged: (v, drag) => D.setBrightness(v, drag) }
        Txt { text: D.brightness + " %"; width: 42; strong: true; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.verticalCenter }
        Item { width: 8; height: 1 }
        Btn { sign: "power"; hint: D.off ? "Turn the lights on" : "Turn the lights off"; checked: !D.off; onClicked: D.togglePower() }
    }
}
