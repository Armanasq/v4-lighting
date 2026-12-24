import QtQuick
import QtQuick.Effects
import QtQuick.Templates as Q
Q.AbstractButton {
    id: root
    property string sign
    property bool primary: false
    property bool flat: false
    property int size: 15
    property string hint
    property real iconSize: 18
    implicitHeight: 36; implicitWidth: text ? row.implicitWidth + 28 : 36
    opacity: enabled ? 1 : .42
    focusPolicy: Qt.StrongFocus
    Accessible.name: text || hint; Accessible.description: text ? hint : ""
    readonly property bool on: checked || primary
    readonly property color ink: on ? T.lampInk : T.text
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    background: Item {
        RectangularShadow { visible: root.on && root.enabled; anchors.fill: plate; radius: 8; blur: 18; color: "#59ffcf7a" }
        Rectangle {
            id: plate
            anchors.fill: parent; radius: 8
            visible: !root.flat || root.on || over.hovered || root.down
            border.width: 1; border.color: root.on ? "#fff3d6" : "#2bffffff"
            gradient: Gradient {
                GradientStop { position: 0; color: root.on ? "#fff0cf" : over.hovered ? "#474d5a" : T.raisedTop }
                GradientStop { position: 1; color: root.on ? "#f3c877" : over.hovered ? "#363b46" : T.raised }
            }
            scale: root.down ? .97 : 1
            Behavior on scale { NumberAnimation { duration: 80 } }
        }
        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 11; color: "transparent"; border.width: 2; border.color: T.lamp; visible: root.visualFocus }
    }
    contentItem: Item {
        Row {
            id: row
            anchors.centerIn: parent; spacing: 8
            Icon { visible: root.sign; name: root.sign; ink: root.ink; size: root.iconSize; anchors.verticalCenter: parent.verticalCenter }
            Txt { visible: root.text; text: root.text; color: root.ink; size: root.size; strong: true; anchors.verticalCenter: parent.verticalCenter }
        }
    }
}
