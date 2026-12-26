import QtQuick
import QtQuick.Effects
import QtQuick.Templates as Q
Q.Switch {
    id: root
    property string say
    implicitWidth: 44; implicitHeight: 24
    Accessible.name: say
    function turn(e) { if (!e.isAutoRepeat) { toggle(); toggled() } }
    Keys.onReturnPressed: e => turn(e)
    Keys.onEnterPressed: e => turn(e)
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    indicator: Item {
        anchors.fill: parent
        RectangularShadow { visible: root.checked; anchors.fill: parent; radius: 12; blur: 14; color: "#4dffcf7a" }
        Rectangle {
            anchors.fill: parent; radius: 12; border.width: 1; border.color: root.checked ? "#fff3d6" : T.line
            gradient: Gradient {
                GradientStop { position: 0; color: root.checked ? "#f3c877" : "#08090b" }
                GradientStop { position: 1; color: root.checked ? "#ffe9bf" : "#15171c" }
            }
        }
        Rectangle {
            width: 18; height: 18; radius: 9; y: 3; x: root.checked ? parent.width - 21 : 3
            color: root.checked ? T.lampInk : "#c9ccd4"; Behavior on x { NumberAnimation { duration: T.quick; easing.type: Easing.OutCubic } }
        }
        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 15; color: "transparent"; border.width: 2; border.color: T.lamp; visible: root.visualFocus }
    }
}
