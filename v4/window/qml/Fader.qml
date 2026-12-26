import QtQuick
import QtQuick.Effects
import QtQuick.Templates as Q
// A slider that jumps to where it is clicked. The groove fills with light.
Q.Slider {
    id: root
    property bool whole: false
    property string say
    property string tip        // for a slider with no words beside it
    property string keys
    property color from_: "#7a5a1e"
    property color to_: T.lamp
    signal changed(real v, string token)
    property int grip_: 0
    Component.onCompleted: grip_ = T.grip()
    implicitHeight: 28; implicitWidth: 180
    focusPolicy: Qt.StrongFocus
    onPressedChanged: if (pressed) grip_ = T.grip()
    onActiveFocusChanged: if (activeFocus) grip_ = T.grip()
    onMoved: root.changed(value, say + grip_)
    Accessible.name: say
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    Tip { text: root.tip; keys: root.keys; pressed: root.pressed }
    background: Item {
        Rectangle {
            id: groove
            anchors.verticalCenter: parent.verticalCenter; x: 9; width: parent.width - 18; height: 6; radius: 3; color: "#050607"
            border.width: 1; border.color: "#3a3f4a"
            Rectangle {
                x: 1; y: 1; height: 4; radius: 2; width: Math.max(4, root.visualPosition * (groove.width - 2))
                gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: root.from_ } GradientStop { position: 1; color: root.to_ } }
            }
        }
        Rectangle { anchors.fill: parent; radius: 8; color: "transparent"; border.width: 2; border.color: T.lamp; visible: root.visualFocus }
    }
    handle: Item {
        x: root.visualPosition * (root.width - width); y: (root.height - height) / 2; width: 18; height: 18
        RectangularShadow { anchors.fill: parent; radius: 9; blur: 8; offset.y: 2; color: "#c0000000" }
        Rectangle {
            anchors.fill: parent; radius: 9; border.width: 1; border.color: "#fff8e8"
            gradient: Gradient { GradientStop { position: 0; color: "#ffffff" } GradientStop { position: 1; color: "#b9b6ae" } }
            scale: root.pressed ? 1.15 : 1; Behavior on scale { NumberAnimation { duration: 90 } }
        }
    }
}
