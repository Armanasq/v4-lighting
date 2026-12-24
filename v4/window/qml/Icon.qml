import QtQuick
Image {
    property string name
    property color ink: T.text
    property int size: 18
    width: size; height: size; sourceSize: Qt.size(size * Screen.devicePixelRatio, size * Screen.devicePixelRatio)
    source: name ? "image://v4/icon/" + name + "/" + ink.toString().slice(-6) : ""
}
