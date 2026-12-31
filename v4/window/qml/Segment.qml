import QtQuick
import QtQuick.Effects
// One choice out of a few, all of them visible.
Rectangle {
    id: root
    property var options: []         // [{name, label, icon, say}], say for screen readers if the label alone is not clear
    property string value
    property int size: 14
    property real pad: 14
    signal picked(string name)
    implicitWidth: row.implicitWidth + 6; implicitHeight: 34; radius: 9; color: T.well; border.width: 1; border.color: "#22ffffff"
    Row {
        id: row
        x: 3; y: 3
        Repeater {
            model: root.options
            Item {
                id: one
                required property var modelData
                readonly property bool on: root.value === modelData.name
                width: Math.max(inner.implicitWidth + 2 * root.pad, 24); height: root.height - 6
                Accessible.role: Accessible.RadioButton; Accessible.name: modelData.say || modelData.label; Accessible.checked: on; Accessible.focusable: true
                Accessible.onPressAction: root.picked(modelData.name)
                activeFocusOnTab: true
                Keys.onSpacePressed: root.picked(modelData.name); Keys.onReturnPressed: root.picked(modelData.name); Keys.onEnterPressed: root.picked(modelData.name)
                RectangularShadow { visible: parent.on; anchors.fill: parent; radius: 6; blur: 12; color: "#3dffcf7a" }
                Rectangle {
                    anchors.fill: parent; radius: 6; visible: parent.on || over.hovered
                    gradient: Gradient {
                        GradientStop { position: 0; color: one.on ? "#fff0cf" : "#2c303a" }
                        GradientStop { position: 1; color: one.on ? "#f3c877" : "#2c303a" }
                    }
                }
                Row {
                    id: inner
                    anchors.centerIn: parent; spacing: 7
                    Icon { visible: !!modelData.icon; name: modelData.icon || ""; size: 16; ink: one.on ? T.lampInk : T.muted; anchors.verticalCenter: parent.verticalCenter }
                    Txt { visible: !!modelData.label && !modelData.quiet; text: modelData.label; size: root.size; strong: one.on; color: one.on ? T.lampInk : T.muted; anchors.verticalCenter: parent.verticalCenter }
                }
                Rectangle { anchors.fill: parent; anchors.margins: one.on ? -3 : 0; radius: one.on ? 9 : 6; color: "transparent"; border.width: 2; border.color: T.lamp; visible: parent.activeFocus }   // on the chosen one it would not be seen
                HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
                TapHandler { id: tap; onTapped: root.picked(modelData.name) }
                Tip { text: modelData.quiet ? modelData.label : ""; hovered: over.hovered; focused: one.activeFocus; pressed: tap.pressed }
            }
        }
    }
}
