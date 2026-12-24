import QtQuick
// Colors as one band, for small places.
Rectangle {
    id: root
    property var colors: []
    radius: 3; color: "transparent"; clip: true; height: 6
    Row {
        anchors.fill: parent
        Repeater { model: root.colors; Rectangle { required property string modelData; width: root.width / root.colors.length; height: root.height; color: modelData } }
    }
}
