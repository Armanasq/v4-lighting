import QtQuick

// The control of the 3D trial: a window with nearly nothing in it, which all of the screen has to keep up with
Rectangle {
    color: "#301010"
    Rectangle { width: 20; height: 20; NumberAnimation on x { from: 0; to: 200; duration: 1000; loops: -1 } }
}
