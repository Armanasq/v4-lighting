import QtQuick
import QtQuick.Effects
// A plate above the desk: a shadow, a lit upper edge, and a little of the light behind it.
Item {
    id: root
    property real radius: 12
    property bool lit: false
    RectangularShadow { anchors.fill: parent; radius: root.radius; blur: 34; offset.y: 12; color: "#b0000000" }
    Rectangle {
        anchors.fill: parent; radius: root.radius
        border.width: 1; border.color: root.lit ? T.lamp : "#1effffff"
        gradient: Gradient { GradientStop { position: 0; color: T.panelTop } GradientStop { position: 1; color: T.panelBottom } }
    }
    Rectangle { x: root.radius; y: 1; width: parent.width - 2 * root.radius; height: 1; color: "#2effffff" }
}
