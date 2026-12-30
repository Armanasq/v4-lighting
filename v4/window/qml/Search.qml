import QtQuick
import QtQuick.Controls.Basic as C
// Words to look for in a list. Escape and the cross empty it.
Rectangle {
    id: root
    property string say
    property int size: 15
    property alias words: box.text
    function take() { box.forceActiveFocus(Qt.ShortcutFocusReason); box.selectAll() }
    width: 220; height: 36; radius: 8; color: T.well; border.width: box.activeFocus ? 2 : 1; border.color: box.activeFocus ? T.lamp : T.line
    Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: root.size + 1; ink: T.muted }
    C.TextField {
        id: box
        x: 30; width: parent.width - 32 - (clear.visible ? 28 : 0); height: parent.height; topPadding: 0; bottomPadding: 0; font.family: family; font.pixelSize: root.size; color: T.text; selectByMouse: true; background: null
        placeholderText: "Search"; placeholderTextColor: T.muted; Accessible.name: root.say
        Keys.onShortcutOverride: e => e.accepted = e.key === Qt.Key_Escape && text !== ""   // else the page takes it and leaves
        Keys.onEscapePressed: e => { e.accepted = text !== ""; text = "" }
    }
    Btn { id: clear; visible: box.text !== ""; anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter; width: 28; height: Math.min(28, parent.height - 4); flat: true; iconSize: 15; sign: "x"; hint: "Clear the search"; onClicked: { box.text = ""; box.forceActiveFocus() } }
}
