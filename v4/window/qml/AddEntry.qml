import QtQuick
import QtQuick.Templates as Q
// One line of the list at the left of the page that adds lights.
Q.AbstractButton {
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()
    id: root
    property string name
    property string line
    property string sign
    property bool warn
    property bool on
    implicitHeight: Math.max(58, title.height + 36)
    focusPolicy: Qt.StrongFocus
    Accessible.name: name; Accessible.description: line
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    background: Rectangle { radius: 8; color: root.on ? "#1fffdf9e" : over.hovered ? "#16ffffff" : "transparent"; border.width: root.visualFocus ? 2 : root.on ? 1 : 0; border.color: T.lamp }
    contentItem: Item {
        Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: root.sign; size: 20; ink: root.on ? T.lamp : T.muted }
        Txt { id: title; x: 44; y: 8; width: parent.width - 54; height: Math.max(22, implicitHeight); wrapMode: Text.WordWrap; maximumLineCount: 2; text: root.name; strong: true }
        Txt { x: 44; y: 8 + title.height; width: parent.width - 54; height: 20; size: 13; color: root.warn ? T.warn : T.muted; text: root.line }
    }
}
