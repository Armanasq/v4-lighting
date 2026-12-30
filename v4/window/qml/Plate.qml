import QtQuick
// A few words on a plate of their own, for places where light may be below them.
Rectangle {
    id: root
    property alias text: word.text
    property alias size: word.size
    width: word.implicitWidth + 24; height: 26; radius: 13; color: "#e60d0f13"; border.width: 1; border.color: "#33ffffff"
    Accessible.role: Accessible.StaticText; Accessible.name: text
    Txt { id: word; anchors.centerIn: parent; size: 13; color: T.muted }
}
