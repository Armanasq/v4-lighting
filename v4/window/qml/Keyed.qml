import QtQuick
// A keyboard shortcut in a list of them: what it does, and its keys at the right.
Item {
    id: root
    property string what
    property string keys
    width: parent ? parent.width : 0; height: 36
    Accessible.role: Accessible.StaticText; Accessible.name: what + ": " + keys
    Rectangle { visible: root.y > 0; width: parent.width; height: 1; color: "#1affffff" }
    Txt { width: parent.width - cap.width - 16; height: parent.height; text: root.what }
    Rectangle {
        id: cap
        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: said.implicitWidth + 18; height: 24; radius: 6; color: T.well; border.width: 1; border.color: "#22ffffff"
        Txt { id: said; anchors.centerIn: parent; size: 13; color: T.muted; text: root.keys }
    }
}
