import QtQuick
// One setting in a row: what it is, a sentence about it where one is needed, and its control at the right.
Item {
    id: root
    property string label
    property string about
    property bool trouble: false   // the sentence says what is wrong
    default property alias control: holder.data
    width: parent ? parent.width : 0
    implicitHeight: Math.max(52, words.implicitHeight + 20, holder.height + 20)
    Rectangle { visible: root.y > 0; width: parent.width; height: 1; color: "#1affffff" }
    Column {
        id: words
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width - (holder.width ? holder.width + 20 : 0); spacing: 2
        Txt { width: parent.width; wrapMode: Text.WordWrap; text: root.label }
        Txt { visible: root.about !== ""; width: parent.width; wrapMode: Text.Wrap; size: 14; color: root.trouble ? T.warn : T.muted; text: root.about }
    }
    Item { id: holder; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
}
